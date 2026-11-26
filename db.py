"""Camada de acesso ao banco de dados PostgreSQL (Aiven) otimizada para baixa latência."""

from __future__ import annotations

from contextlib import contextmanager
import os
from dataclasses import dataclass, field
from typing import Any, Dict, Iterator, List, Optional, Tuple
from urllib.parse import parse_qs, unquote, urlparse

import psycopg2
from psycopg2 import sql

from domain_rules import (
    PrerequisiteSpec,
    get_table_prerequisites,
    is_column_mandatory,
)


# Fallback dos ENUMs documentados em specs.txt (usado caso a introspecção não encontre algum tipo)
SPECS_ENUM_FALLBACK: Dict[str, List[str]] = {
    "tipo_doacao_enum": ["Dinheiro", "Produto"],
    "tipo_produto_enum": ["Alimento", "Vestuario", "Brinquedo", "Limpeza", "Outros"],
    "tipo_pessoa_enum": ["Voluntário", "Criança", "Membro Familiar"],
    "status_aprovacao_enum": [
        "Aprovado",
        "Aguardando aprovação",
        "Aguardando comprovante criminal",
        "Rejeitado",
    ],
    "dia_semana_enum": [
        "Domingo",
        "Segunda",
        "Terça",
        "Quarta",
        "Quinta",
        "Sexta",
        "Sábado",
    ],
    "tam_cima_enum": ["GG", "G", "M", "P", "PP"],
    "comportamento_enum": ["Bom", "Ruim", "Péssimo"],
}

# Mapeamento auxiliar por nome de coluna caso um banco use VARCHAR em vez de TYPE ENUM
COLUMN_ENUM_FALLBACK: Dict[Tuple[str, str], List[str]] = {
    ("doacao", "tipo_doacao"): SPECS_ENUM_FALLBACK["tipo_doacao_enum"],
    ("produto", "tipo_produto"): SPECS_ENUM_FALLBACK["tipo_produto_enum"],
    ("pessoa", "tipo_pessoa"): SPECS_ENUM_FALLBACK["tipo_pessoa_enum"],
    ("voluntario", "status_aprovacao"): SPECS_ENUM_FALLBACK["status_aprovacao_enum"],
    ("disponibilidade", "dia_semana"): SPECS_ENUM_FALLBACK["dia_semana_enum"],
    ("crianca", "tam_cima"): SPECS_ENUM_FALLBACK["tam_cima_enum"],
    ("pauta", "comportamento"): SPECS_ENUM_FALLBACK["comportamento_enum"],
}


def _convert_row(row: Optional[Tuple[Any, ...]]) -> Optional[Tuple[Any, ...]]:
    if row is None:
        return None
    return tuple(bytes(v) if isinstance(v, memoryview) else v for v in row)


@dataclass
class ConnectionConfig:
    host: str = ""
    port: int = 5432
    dbname: str = "defaultdb"
    user: str = "avnadmin"
    password: str = ""
    sslmode: str = "require"
    sslrootcert: str = ""

    @classmethod
    def from_uri(cls, uri: str) -> "ConnectionConfig":
        """Faz parse de uma Service URI do Aiven (postgres:// ou postgresql://)."""
        cleaned = uri.strip()
        if not cleaned:
            return cls()
        parsed = urlparse(cleaned)
        if parsed.scheme not in ("postgres", "postgresql"):
            raise ValueError("A URI deve começar com 'postgres://' ou 'postgresql://'.")

        query = parse_qs(parsed.query)
        sslmode = query.get("sslmode", ["require"])[0]
        sslrootcert = query.get("sslrootcert", [""])[0]

        return cls(
            host=parsed.hostname or "",
            port=parsed.port or 5432,
            dbname=unquote(parsed.path.lstrip("/")) or "defaultdb",
            user=unquote(parsed.username or ""),
            password=unquote(parsed.password or ""),
            sslmode=sslmode,
            sslrootcert=sslrootcert,
        )

    @classmethod
    def from_env(cls, env_path: Optional[str] = None) -> "ConnectionConfig":
        """Carrega configurações de variáveis de ambiente ou de um arquivo .env opcional."""
        env_values: Dict[str, str] = {}
        if env_path and os.path.isfile(env_path):
            try:
                with open(env_path, "r", encoding="utf-8") as f:
                    for raw_line in f:
                        line = raw_line.strip()
                        if not line or line.startswith("#") or "=" not in line:
                            continue
                        key, value = line.split("=", 1)
                        key = key.strip()
                        value = value.strip().strip('"').strip("'")
                        env_values[key] = value
            except OSError:
                pass

        def get_var(name: str, default: str = "") -> str:
            return os.environ.get(name, env_values.get(name, default))

        uri = get_var("DATABASE_URL") or get_var("AIVEN_DATABASE_URL")
        if uri:
            try:
                return cls.from_uri(uri)
            except ValueError:
                pass

        port_str = get_var("PGPORT", "5432")
        try:
            port = int(port_str)
        except ValueError:
            port = 5432

        return cls(
            host=get_var("PGHOST", ""),
            port=port,
            dbname=get_var("PGDATABASE", "defaultdb"),
            user=get_var("PGUSER", "avnadmin"),
            password=get_var("PGPASSWORD", ""),
            sslmode=get_var("PGSSLMODE", "require"),
            sslrootcert=get_var("PGSSLROOTCERT", ""),
        )

    def to_psycopg2_kwargs(self) -> Dict[str, Any]:
        kwargs: Dict[str, Any] = {
            "host": self.host.strip(),
            "port": int(self.port),
            "dbname": self.dbname.strip(),
            "user": self.user.strip(),
            "password": self.password,
            "sslmode": self.sslmode or "require",
            "connect_timeout": 10,
            "keepalives": 1,
            "keepalives_idle": 30,
            "keepalives_interval": 10,
            "keepalives_count": 5,
        }
        if self.sslrootcert.strip():
            kwargs["sslrootcert"] = self.sslrootcert.strip()
        return kwargs


@dataclass
class ColumnInfo:
    name: str
    data_type: str
    udt_name: str
    is_nullable: bool
    default: Optional[str]
    max_length: Optional[int]
    numeric_precision: Optional[int]
    numeric_scale: Optional[int]
    is_pk: bool = False
    is_serial: bool = False
    domain_required: bool = False
    enum_values: List[str] = field(default_factory=list)
    fk_table: Optional[str] = None
    fk_column: Optional[str] = None

    @property
    def is_enum(self) -> bool:
        return bool(self.enum_values)

    @property
    def friendly_type(self) -> str:
        if self.is_enum:
            return f"ENUM ({self.udt_name})"
        if self.is_serial:
            return "SERIAL"
        if self.udt_name == "bpchar" and self.max_length:
            return f"CHAR({self.max_length})"
        if self.udt_name == "numeric" and self.numeric_precision is not None:
            scale = self.numeric_scale or 0
            return f"NUMERIC({self.numeric_precision},{scale})"
        return self.udt_name.upper()


@dataclass
class TableSchema:
    name: str
    schema: str
    columns: List[ColumnInfo]
    pk_columns: List[str]


@dataclass
class PrerequisiteStatus:
    spec: PrerequisiteSpec
    count: int
    table_exists: bool = True

    @property
    def satisfied(self) -> bool:
        return self.table_exists and self.count > 0


def format_pg_error(exc: Exception) -> str:
    """Converte exceções do psycopg2 em mensagens claras em português."""
    if not isinstance(exc, psycopg2.Error):
        return str(exc)

    pgcode = getattr(exc, "pgcode", None)
    diag = getattr(exc, "diag", None)
    detail = getattr(diag, "message_detail", None) if diag else None
    constraint = getattr(diag, "constraint_name", None) if diag else None
    msg = getattr(diag, "message_primary", None) if diag else str(exc)

    prefix_map = {
        "23505": "Violação de chave única (registro já existe)",
        "23503": "Violação de chave estrangeira (referência inválida ou registro em uso)",
        "23502": "Campo obrigatório não preenchido (NOT NULL)",
        "23514": "Violação de restrição (CHECK)",
        "22P02": "Formato de dado inválido para o tipo da coluna",
        "22001": "Texto excede o tamanho máximo permitido pela coluna",
        "22003": "Valor numérico fora do intervalo permitido",
        "22007": "Formato de data ou hora inválido",
        "28P01": "Falha de autenticação (usuário ou senha incorretos)",
        "3D000": "Banco de dados não encontrado",
    }

    lines = []
    if pgcode in prefix_map:
        lines.append(f"{prefix_map[pgcode]}.")
    if msg:
        lines.append(f"Mensagem: {msg}")
    if constraint:
        lines.append(f"Restrição: {constraint}")
    if detail:
        lines.append(f"Detalhe: {detail}")
    return "\n".join(lines) if lines else str(exc)


class DatabaseManager:
    """Gerencia conexão, cache de metadados/contagens e operações CRUD otimizadas."""

    def __init__(self) -> None:
        self.conn: Optional[psycopg2.extensions.connection] = None
        self.config: Optional[ConnectionConfig] = None
        self.schema_name: str = "public"
        self._enums_cache: Dict[str, List[str]] = {}
        self._table_schema_cache: Dict[str, TableSchema] = {}
        self._table_name_map: Dict[str, str] = {}
        self._table_counts: Dict[str, int] = {}
        self._fk_options_cache: Dict[Tuple[str, str, Optional[str], Optional[str]], List[Tuple[Any, str]]] = {}

    @property
    def is_connected(self) -> bool:
        return self.conn is not None and self.conn.closed == 0

    def connect(self, config: ConnectionConfig) -> None:
        self.disconnect()
        self.conn = psycopg2.connect(**config.to_psycopg2_kwargs())
        # autocommit=True evita round-trips extras de BEGIN/COMMIT em leituras e escritas simples
        self.conn.autocommit = True
        self.config = config
        self.refresh_metadata()

    def disconnect(self) -> None:
        if self.conn is not None:
            try:
                if self.conn.closed == 0:
                    self.conn.close()
            except Exception:
                pass
        self.conn = None
        self._enums_cache.clear()
        self._table_schema_cache.clear()
        self._table_name_map.clear()
        self._table_counts.clear()
        self._fk_options_cache.clear()

    def _ensure_connected(self) -> psycopg2.extensions.connection:
        if self.conn is None or self.conn.closed != 0:
            if self.config is not None:
                self.conn = psycopg2.connect(**self.config.to_psycopg2_kwargs())
                self.conn.autocommit = True
            else:
                raise RuntimeError("Não há conexão ativa com o banco de dados.")
        return self.conn

    @contextmanager
    def _transaction(self) -> Iterator[psycopg2.extensions.cursor]:
        """Executa múltiplas operações SQL em uma única transação atômica com rollback automático."""
        conn = self._ensure_connected()
        prev_autocommit = conn.autocommit
        conn.autocommit = False
        try:
            with conn.cursor() as cur:
                yield cur
            conn.commit()
        except Exception:
            if conn.closed == 0:
                try:
                    conn.rollback()
                except Exception:
                    pass
            raise
        finally:
            if conn.closed == 0:
                conn.autocommit = prev_autocommit

    def resolve_table_name(self, logical_name: str) -> Optional[str]:
        return self._table_name_map.get(logical_name.lower())

    def get_cached_table_count(self, table_name: str) -> Optional[int]:
        return self._table_counts.get(table_name.lower())

    def set_cached_table_count(self, table_name: str, count: int) -> None:
        self._table_counts[table_name.lower()] = max(0, int(count))

    def adjust_cached_table_count(self, table_name: str, delta: int) -> None:
        key = table_name.lower()
        if key in self._table_counts:
            self._table_counts[key] = max(0, self._table_counts[key] + delta)

    def get_enum_values(self, enum_name: str) -> List[str]:
        if enum_name in self._enums_cache:
            return list(self._enums_cache[enum_name])
        return list(SPECS_ENUM_FALLBACK.get(enum_name, []))

    def invalidate_fk_cache(self, table_name: Optional[str] = None) -> None:
        """Limpa cache de dropdowns FK de uma tabela específica ou de todas."""
        if table_name is None:
            self._fk_options_cache.clear()
            return
        tkey = table_name.lower()
        # Pessoa altera rótulos de voluntario/crianca/membrofamiliar via JOIN
        if tkey == "pessoa":
            self._fk_options_cache.clear()
            return
        keys_to_drop = [k for k in self._fk_options_cache if k[0] == tkey]
        for k in keys_to_drop:
            self._fk_options_cache.pop(k, None)

    def refresh_metadata(self) -> None:
        """Pré-carrega ENUMs e esquemas de TODAS as tabelas em lote (evita consultas futuras)."""
        self._table_schema_cache.clear()
        self._fk_options_cache.clear()
        self._enums_cache = self._load_enums()
        self._preload_all_schemas()

    def _load_enums(self) -> Dict[str, List[str]]:
        conn = self._ensure_connected()
        enums: Dict[str, List[str]] = {}
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT t.typname, e.enumlabel
                FROM pg_type t
                JOIN pg_enum e ON t.oid = e.enumtypid
                JOIN pg_namespace n ON n.oid = t.typnamespace
                WHERE n.nspname = %s
                ORDER BY t.typname, e.enumsortorder;
                """,
                (self.schema_name,),
            )
            for typname, label in cur.fetchall():
                enums.setdefault(typname, []).append(label)
        return enums

    def _preload_all_schemas(self) -> None:
        """Carrega colunas, PKs e FKs de todas as tabelas do schema em apenas 3 consultas."""
        conn = self._ensure_connected()
        with conn.cursor() as cur:
            # 1. Todas as colunas de todas as tabelas base do schema
            cur.execute(
                """
                SELECT
                    c.table_name,
                    c.column_name,
                    c.data_type,
                    c.udt_name,
                    c.is_nullable,
                    c.column_default,
                    c.character_maximum_length,
                    c.numeric_precision,
                    c.numeric_scale,
                    c.is_identity
                FROM information_schema.columns c
                JOIN information_schema.tables t
                  ON t.table_schema = c.table_schema
                 AND t.table_name = c.table_name
                WHERE c.table_schema = %s
                  AND t.table_type = 'BASE TABLE'
                ORDER BY c.table_name, c.ordinal_position;
                """,
                (self.schema_name,),
            )
            cols_by_table: Dict[str, List[Tuple[Any, ...]]] = {}
            for row in cur.fetchall():
                cols_by_table.setdefault(row[0], []).append(row[1:])

            # 2. Todas as PKs
            cur.execute(
                """
                SELECT c.relname, a.attname
                FROM pg_index i
                JOIN pg_class c ON c.oid = i.indrelid
                JOIN pg_namespace n ON n.oid = c.relnamespace
                JOIN LATERAL unnest(i.indkey) WITH ORDINALITY AS k(attnum, ord) ON TRUE
                JOIN pg_attribute a ON a.attrelid = i.indrelid AND a.attnum = k.attnum
                WHERE i.indisprimary
                  AND n.nspname = %s
                ORDER BY c.relname, k.ord;
                """,
                (self.schema_name,),
            )
            pks_by_table: Dict[str, List[str]] = {}
            for tname, col_name in cur.fetchall():
                pks_by_table.setdefault(tname, []).append(col_name)

            # 3. Todas as FKs
            cur.execute(
                """
                SELECT
                    cl.relname AS table_name,
                    a.attname AS column_name,
                    clf.relname AS foreign_table,
                    af.attname AS foreign_column
                FROM pg_constraint con
                JOIN pg_class cl ON cl.oid = con.conrelid
                JOIN pg_namespace ns ON ns.oid = cl.relnamespace
                JOIN pg_class clf ON clf.oid = con.confrelid
                JOIN LATERAL unnest(con.conkey, con.confkey) AS cols(attnum, fattnum) ON TRUE
                JOIN pg_attribute a ON a.attrelid = con.conrelid AND a.attnum = cols.attnum
                JOIN pg_attribute af ON af.attrelid = con.confrelid AND af.attnum = cols.fattnum
                WHERE con.contype = 'f'
                  AND ns.nspname = %s;
                """,
                (self.schema_name,),
            )
            fks_by_table: Dict[str, Dict[str, Tuple[str, str]]] = {}
            for tname, col_name, ft, fc in cur.fetchall():
                fks_by_table.setdefault(tname, {})[col_name] = (ft, fc)

        self._table_name_map = {t.lower(): t for t in cols_by_table.keys()}
        for tname, col_rows in cols_by_table.items():
            self._table_schema_cache[tname] = self._build_table_schema(
                tname,
                col_rows,
                pks_by_table.get(tname, []),
                fks_by_table.get(tname, {}),
            )

    def _build_table_schema(
        self,
        table_name: str,
        col_rows: List[Tuple[Any, ...]],
        pk_columns: List[str],
        fk_map: Dict[str, Tuple[str, str]],
    ) -> TableSchema:
        pk_set = set(pk_columns)
        columns: List[ColumnInfo] = []
        for (
            col_name,
            data_type,
            udt_name,
            is_nullable_str,
            col_default,
            max_length,
            num_precision,
            num_scale,
            is_identity,
        ) in col_rows:
            is_serial = (
                (col_default is not None and "nextval(" in col_default)
                or is_identity == "YES"
            )
            sql_nullable = is_nullable_str == "YES"
            mandatory = is_column_mandatory(table_name, col_name, sql_nullable)
            domain_required = sql_nullable and mandatory

            enum_values: List[str] = []
            if udt_name in self._enums_cache:
                enum_values = list(self._enums_cache[udt_name])
            elif udt_name in SPECS_ENUM_FALLBACK:
                enum_values = list(SPECS_ENUM_FALLBACK[udt_name])
            elif (table_name.lower(), col_name.lower()) in COLUMN_ENUM_FALLBACK:
                enum_values = list(COLUMN_ENUM_FALLBACK[(table_name.lower(), col_name.lower())])

            fk_table, fk_column = fk_map.get(col_name, (None, None))

            columns.append(
                ColumnInfo(
                    name=col_name,
                    data_type=data_type,
                    udt_name=udt_name,
                    is_nullable=(not mandatory),
                    default=col_default,
                    max_length=max_length,
                    numeric_precision=num_precision,
                    numeric_scale=num_scale,
                    is_pk=(col_name in pk_set),
                    is_serial=is_serial,
                    domain_required=domain_required,
                    enum_values=enum_values,
                    fk_table=fk_table,
                    fk_column=fk_column,
                )
            )

        return TableSchema(
            name=table_name,
            schema=self.schema_name,
            columns=columns,
            pk_columns=pk_columns,
        )

    def list_tables(self) -> List[Tuple[str, int]]:
        """Retorna todas as tabelas e suas contagens exatas em UMA ÚNICA consulta SQL."""
        conn = self._ensure_connected()
        with conn.cursor() as cur:
            try:
                cur.execute(
                    """
                    SELECT
                        t.table_name,
                        COALESCE(
                            (xpath(
                                '/row/cnt/text()',
                                query_to_xml(
                                    format('SELECT count(*) AS cnt FROM %%I.%%I', t.table_schema, t.table_name),
                                    false, true, ''
                                )
                            ))[1]::text::int,
                            0
                        ) AS row_count
                    FROM information_schema.tables t
                    WHERE t.table_schema = %s
                      AND t.table_type = 'BASE TABLE'
                    ORDER BY t.table_name;
                    """,
                    (self.schema_name,),
                )
                result = [(r[0], int(r[1])) for r in cur.fetchall()]
            except psycopg2.Error:
                # Fallback em 1 consulta usando estatísticas caso XML não esteja habilitado
                cur.execute(
                    """
                    SELECT t.table_name, COALESCE(s.n_live_tup, 0)::int
                    FROM information_schema.tables t
                    LEFT JOIN pg_stat_user_tables s
                      ON s.schemaname = t.table_schema AND s.relname = t.table_name
                    WHERE t.table_schema = %s
                      AND t.table_type = 'BASE TABLE'
                    ORDER BY t.table_name;
                    """,
                    (self.schema_name,),
                )
                result = [(r[0], int(r[1])) for r in cur.fetchall()]

        self._table_name_map = {t.lower(): t for t, _ in result}
        self._table_counts = {t.lower(): cnt for t, cnt in result}
        return result

    def get_table_schema(self, table_name: str, use_cache: bool = True) -> TableSchema:
        """Retorna o esquema da tabela instantaneamente do cache (ou carrega se não estiver em cache)."""
        if use_cache and table_name in self._table_schema_cache:
            return self._table_schema_cache[table_name]
        real_name = self.resolve_table_name(table_name)
        if use_cache and real_name and real_name in self._table_schema_cache:
            return self._table_schema_cache[real_name]

        # Caso raro (tabela criada depois da conexão): recarrega metadados em lote
        self._preload_all_schemas()
        target = self.resolve_table_name(table_name) or table_name
        if target in self._table_schema_cache:
            return self._table_schema_cache[target]
        raise KeyError(f"Tabela '{table_name}' não encontrada no schema '{self.schema_name}'.")

    def check_prerequisites(
        self, table_name: str, use_cached_counts: bool = True
    ) -> List[PrerequisiteStatus]:
        """Verifica pré-requisitos usando contagens em cache (0 round-trips na maioria das tabelas)."""
        from domain_rules import TABLE_PREREQUISITES

        tkey_in = table_name.lower()
        if tkey_in in TABLE_PREREQUISITES:
            specs = list(TABLE_PREREQUISITES[tkey_in])
        else:
            specs = []
            schema = self.get_table_schema(table_name)
            seen_tables = set()
            for col in schema.columns:
                if col.fk_table and col.fk_table.lower() not in seen_tables:
                    seen_tables.add(col.fk_table.lower())
                    specs.append(
                        PrerequisiteSpec(
                            table=col.fk_table,
                            label=col.fk_table,
                            required=not col.is_nullable,
                            reason=f"Referenciado pela coluna '{col.name}'.",
                        )
                    )

        if not specs:
            return []

        statuses: List[Optional[PrerequisiteStatus]] = [None] * len(specs)
        filtered_indices: List[int] = []

        for idx, spec in enumerate(specs):
            tkey = spec.table.lower()
            real_table = self.resolve_table_name(spec.table)
            table_exists = real_table is not None or (not self._table_name_map)
            cached = self._table_counts.get(tkey) if use_cached_counts else None

            if not table_exists:
                statuses[idx] = PrerequisiteStatus(spec=spec, count=0, table_exists=False)
            elif spec.filter_col is None and cached is not None:
                # 0 round-trips! Usa contagem já em memória
                statuses[idx] = PrerequisiteStatus(spec=spec, count=cached, table_exists=True)
            elif spec.filter_col is not None and cached == 0:
                # Se a tabela inteira tem 0 linhas, qualquer filtro também tem 0 (0 round-trips!)
                statuses[idx] = PrerequisiteStatus(spec=spec, count=0, table_exists=True)
            else:
                filtered_indices.append(idx)

        # Se restou algum pré-requisito filtrado, consulta TODOS em 1 única query SQL
        if filtered_indices:
            conn = self._ensure_connected()
            subqueries: List[sql.Composable] = []
            params: List[Any] = []
            for idx in filtered_indices:
                spec = specs[idx]
                real_table = self.resolve_table_name(spec.table) or spec.table
                if spec.filter_col and spec.filter_val is not None:
                    subqueries.append(
                        sql.SQL("(SELECT COUNT(*) FROM {}.{} WHERE {} = %s)").format(
                            sql.Identifier(self.schema_name),
                            sql.Identifier(real_table),
                            sql.Identifier(spec.filter_col),
                        )
                    )
                    params.append(spec.filter_val)
                else:
                    subqueries.append(
                        sql.SQL("(SELECT COUNT(*) FROM {}.{})").format(
                            sql.Identifier(self.schema_name),
                            sql.Identifier(real_table),
                        )
                    )
            try:
                with conn.cursor() as cur:
                    cur.execute(sql.SQL("SELECT ") + sql.SQL(", ").join(subqueries), params)
                    counts = cur.fetchone() or ()
                for pos, idx in enumerate(filtered_indices):
                    cnt = int(counts[pos]) if pos < len(counts) else 0
                    statuses[idx] = PrerequisiteStatus(spec=specs[idx], count=cnt, table_exists=True)
            except psycopg2.Error:
                for idx in filtered_indices:
                    statuses[idx] = PrerequisiteStatus(spec=specs[idx], count=0, table_exists=False)

        return [s for s in statuses if s is not None]

    def fetch_rows(
        self, table_name: str, limit: int = 2000
    ) -> Tuple[TableSchema, List[Tuple[Any, ...]]]:
        """Busca registros da tabela em 1 única consulta (autocommit=True)."""
        schema = self.get_table_schema(table_name)
        conn = self._ensure_connected()
        col_idents = [sql.Identifier(c.name) for c in schema.columns]
        query = sql.SQL("SELECT {} FROM {}.{}").format(
            sql.SQL(", ").join(col_idents),
            sql.Identifier(self.schema_name),
            sql.Identifier(table_name),
        )
        if schema.pk_columns:
            order_idents = [sql.Identifier(pk) for pk in schema.pk_columns]
            query += sql.SQL(" ORDER BY {}").format(sql.SQL(", ").join(order_idents))
        query += sql.SQL(" LIMIT %s")

        with conn.cursor() as cur:
            cur.execute(query, (limit,))
            raw_rows = cur.fetchall()

        rows = [_convert_row(r) for r in raw_rows]
        if len(rows) < limit:
            self.set_cached_table_count(table_name, len(rows))
        return schema, [r for r in rows if r is not None]

    def fetch_fk_options(
        self,
        foreign_table: str,
        foreign_column: str,
        limit: int = 500,
        filter_col: Optional[str] = None,
        filter_val: Optional[str] = None,
    ) -> List[Tuple[Any, str]]:
        """Busca opções da tabela referenciada com cache em memória (0 consultas se vazia ou em cache)."""
        real_table = self.resolve_table_name(foreign_table) or foreign_table

        if self.get_cached_table_count(real_table) == 0:
            return []

        cache_key = (real_table.lower(), foreign_column.lower(), filter_col, filter_val)
        if cache_key in self._fk_options_cache:
            return list(self._fk_options_cache[cache_key])

        conn = self._ensure_connected()
        try:
            ref_schema = self.get_table_schema(real_table)
            ref_cols = [c.name for c in ref_schema.columns]

            preferred_labels = [
                "nome",
                "descricao",
                "categoria",
                "tipo_relacao",
                "e_mail",
                "tipo_doacao",
                "data",
            ]
            label_col = next(
                (c for c in preferred_labels if c in ref_cols and c != foreign_column),
                None,
            )

            where_clause = sql.SQL("")
            params: List[Any] = []
            if filter_col and filter_val is not None and filter_col in ref_cols:
                where_clause = sql.SQL(" WHERE {} = %s").format(sql.Identifier(filter_col))
                params.append(filter_val)
            params.append(limit)

            result: List[Tuple[Any, str]]
            with conn.cursor() as cur:
                if (
                    label_col is None
                    and foreign_column.lower() == "cpf_pessoa"
                    and real_table.lower() in ("voluntario", "crianca", "membrofamiliar")
                ):
                    pessoa_tbl = self.resolve_table_name("pessoa") or "pessoa"
                    cur.execute(
                        sql.SQL(
                            "SELECT t.{fk}, p.nome FROM {sch}.{ft} t "
                            "LEFT JOIN {sch}.{pt} p ON p.cpf = t.{fk} "
                            "ORDER BY t.{fk} LIMIT %s"
                        ).format(
                            fk=sql.Identifier(foreign_column),
                            sch=sql.Identifier(self.schema_name),
                            ft=sql.Identifier(real_table),
                            pt=sql.Identifier(pessoa_tbl),
                        ),
                        (limit,),
                    )
                    result = [
                        (val, f"{val} — {lbl}" if lbl else str(val))
                        for val, lbl in cur.fetchall()
                    ]
                elif label_col:
                    cur.execute(
                        sql.SQL(
                            "SELECT {fk}, {lbl} FROM {sch}.{ft}{where} ORDER BY {fk} LIMIT %s"
                        ).format(
                            fk=sql.Identifier(foreign_column),
                            lbl=sql.Identifier(label_col),
                            sch=sql.Identifier(self.schema_name),
                            ft=sql.Identifier(real_table),
                            where=where_clause,
                        ),
                        params,
                    )
                    result = [
                        (val, f"{val} — {lbl}" if lbl is not None else str(val))
                        for val, lbl in cur.fetchall()
                    ]
                else:
                    cur.execute(
                        sql.SQL("SELECT {fk} FROM {sch}.{ft}{where} ORDER BY {fk} LIMIT %s").format(
                            fk=sql.Identifier(foreign_column),
                            sch=sql.Identifier(self.schema_name),
                            ft=sql.Identifier(real_table),
                            where=where_clause,
                        ),
                        params,
                    )
                    result = [(val, str(val)) for (val,) in cur.fetchall()]

            self._fk_options_cache[cache_key] = result
            return list(result)
        except Exception:
            return []

    def _returning_cols(self, table_name: str) -> sql.Composable:
        schema = self.get_table_schema(table_name)
        return sql.SQL(", ").join(sql.Identifier(c.name) for c in schema.columns)

    # =========================================================================
    # CRUD Genérico (1 único round-trip usando RETURNING)
    # =========================================================================

    def insert_row(self, table_name: str, data: Dict[str, Any]) -> Optional[Tuple[Any, ...]]:
        """Insere um registro e retorna a linha completa inserida em 1 único round-trip."""
        conn = self._ensure_connected()
        ret_cols = self._returning_cols(table_name)
        with conn.cursor() as cur:
            if not data:
                query = sql.SQL("INSERT INTO {}.{} DEFAULT VALUES RETURNING {}").format(
                    sql.Identifier(self.schema_name),
                    sql.Identifier(table_name),
                    ret_cols,
                )
                cur.execute(query)
            else:
                cols = list(data.keys())
                vals = [
                    psycopg2.Binary(v) if isinstance(v, (bytes, bytearray)) else v
                    for v in data.values()
                ]
                query = sql.SQL("INSERT INTO {}.{} ({}) VALUES ({}) RETURNING {}").format(
                    sql.Identifier(self.schema_name),
                    sql.Identifier(table_name),
                    sql.SQL(", ").join(sql.Identifier(c) for c in cols),
                    sql.SQL(", ").join(sql.Placeholder() for _ in cols),
                    ret_cols,
                )
                cur.execute(query, vals)
            row = _convert_row(cur.fetchone())
        self.adjust_cached_table_count(table_name, +1)
        self.invalidate_fk_cache(table_name)
        return row

    def update_row(
        self,
        table_name: str,
        pk_values: Dict[str, Any],
        data: Dict[str, Any],
    ) -> Optional[Tuple[Any, ...]]:
        """Atualiza um registro e retorna a linha atualizada em 1 único round-trip."""
        if not pk_values:
            raise ValueError("A tabela não possui chave primária definida para edição.")
        if not data:
            return None

        conn = self._ensure_connected()
        ret_cols = self._returning_cols(table_name)
        set_clauses = [sql.SQL("{} = %s").format(sql.Identifier(col)) for col in data.keys()]
        where_clauses = [sql.SQL("{} = %s").format(sql.Identifier(pk)) for pk in pk_values.keys()]
        params = [
            psycopg2.Binary(v) if isinstance(v, (bytes, bytearray)) else v
            for v in data.values()
        ] + list(pk_values.values())

        query = sql.SQL("UPDATE {}.{} SET {} WHERE {} RETURNING {}").format(
            sql.Identifier(self.schema_name),
            sql.Identifier(table_name),
            sql.SQL(", ").join(set_clauses),
            sql.SQL(" AND ").join(where_clauses),
            ret_cols,
        )
        with conn.cursor() as cur:
            cur.execute(query, params)
            row = _convert_row(cur.fetchone())
        self.invalidate_fk_cache(table_name)
        return row

    def delete_rows(self, table_name: str, pk_rows: List[Dict[str, Any]]) -> int:
        """Exclui 1 ou mais registros (em lote único para PK simples, transacional para PK composta)."""
        if not pk_rows:
            return 0

        tkey = table_name.lower()
        pessoa_tbl = self.resolve_table_name("pessoa") or "pessoa"
        produto_tbl = self.resolve_table_name("produto") or "produto"

        # Especializações de Pessoa: deleta em Pessoa em 1 único comando ANY(%s)
        if tkey in ("voluntario", "crianca", "membrofamiliar"):
            cpfs = [pk.get("cpf_pessoa") for pk in pk_rows if pk.get("cpf_pessoa") is not None]
            if not cpfs:
                raise ValueError("Chave primária 'cpf_pessoa' ausente.")
            conn = self._ensure_connected()
            with conn.cursor() as cur:
                cur.execute(
                    sql.SQL("DELETE FROM {}.{} WHERE cpf = ANY(%s)").format(
                        sql.Identifier(self.schema_name),
                        sql.Identifier(pessoa_tbl),
                    ),
                    (cpfs,),
                )
                deleted = cur.rowcount
            self.invalidate_fk_cache()
            return deleted

        # Especializações de Produto: deleta em Produto (ON DELETE CASCADE) para não deixar órfãos
        if tkey in ("alimento", "vestuario", "brinquedo", "limpeza"):
            prod_ids = [pk.get("id_produto") for pk in pk_rows if pk.get("id_produto") is not None]
            if not prod_ids:
                raise ValueError("Chave primária 'id_produto' ausente.")
            conn = self._ensure_connected()
            with conn.cursor() as cur:
                cur.execute(
                    sql.SQL("DELETE FROM {}.{} WHERE id = ANY(%s)").format(
                        sql.Identifier(self.schema_name),
                        sql.Identifier(produto_tbl),
                    ),
                    (prod_ids,),
                )
                deleted = cur.rowcount
            self.invalidate_fk_cache()
            return deleted

        # PK simples: 1 único DELETE ... WHERE pk = ANY(%s)
        pk_keys = list(pk_rows[0].keys())
        if not pk_keys:
            raise ValueError("A tabela não possui chave primária definida para exclusão.")

        if len(pk_keys) == 1:
            pk_col = pk_keys[0]
            pk_vals = [row[pk_col] for row in pk_rows]
            conn = self._ensure_connected()
            with conn.cursor() as cur:
                cur.execute(
                    sql.SQL("DELETE FROM {}.{} WHERE {} = ANY(%s)").format(
                        sql.Identifier(self.schema_name),
                        sql.Identifier(table_name),
                        sql.Identifier(pk_col),
                    ),
                    (pk_vals,),
                )
                deleted = cur.rowcount
            self.adjust_cached_table_count(table_name, -deleted)
            self.invalidate_fk_cache()
            return deleted

        # PK composta: executa dentro de 1 transação atômica
        deleted = 0
        with self._transaction() as cur:
            for pk_values in pk_rows:
                where_clauses = [
                    sql.SQL("{} = %s").format(sql.Identifier(pk)) for pk in pk_values.keys()
                ]
                query = sql.SQL("DELETE FROM {}.{} WHERE {}").format(
                    sql.Identifier(self.schema_name),
                    sql.Identifier(table_name),
                    sql.SQL(" AND ").join(where_clauses),
                )
                cur.execute(query, list(pk_values.values()))
                deleted += cur.rowcount
        self.adjust_cached_table_count(table_name, -deleted)
        self.invalidate_fk_cache()
        return deleted

    # =========================================================================
    # Operações Transacionais Compostas: Especializações de Produto
    # =========================================================================

    def fetch_produto_by_id(self, prod_id: int) -> Dict[str, Any]:
        """Retorna os atributos da tabela Produto para o ID informado."""
        produto_tbl = self.resolve_table_name("produto") or "produto"
        schema = self.get_table_schema(produto_tbl)
        conn = self._ensure_connected()
        try:
            col_idents = [sql.Identifier(c.name) for c in schema.columns]
            with conn.cursor() as cur:
                cur.execute(
                    sql.SQL("SELECT {} FROM {}.{} WHERE id = %s").format(
                        sql.SQL(", ").join(col_idents),
                        sql.Identifier(self.schema_name),
                        sql.Identifier(produto_tbl),
                    ),
                    (prod_id,),
                )
                row = cur.fetchone()
            if not row:
                return {}
            return {col.name: row[idx] for idx, col in enumerate(schema.columns)}
        except Exception:
            return {}

    def save_produto_specialization(
        self,
        sub_table: str,
        tipo_produto: str,
        produto_data: Dict[str, Any],
        sub_data: Dict[str, Any],
        prod_id: Optional[int] = None,
    ) -> Optional[Tuple[Any, ...]]:
        """Salva Produto + especialização (Alimento/Vestuario/Brinquedo/Limpeza) em 1 transação."""
        produto_tbl = self.resolve_table_name("produto") or "produto"
        ret_cols = self._returning_cols(sub_table)
        is_edit = prod_id is not None
        saved_row: Optional[Tuple[Any, ...]] = None

        with self._transaction() as cur:
            prod_payload = dict(produto_data)
            prod_payload["tipo_produto"] = tipo_produto

            if not is_edit:
                p_cols = list(prod_payload.keys())
                cur.execute(
                    sql.SQL("INSERT INTO {}.{} ({}) VALUES ({}) RETURNING id").format(
                        sql.Identifier(self.schema_name),
                        sql.Identifier(produto_tbl),
                        sql.SQL(", ").join(sql.Identifier(c) for c in p_cols),
                        sql.SQL(", ").join(sql.Placeholder() for _ in p_cols),
                    ),
                    list(prod_payload.values()),
                )
                new_id = int(cur.fetchone()[0])

                sub_payload = dict(sub_data)
                sub_payload["id_produto"] = new_id
                s_cols = list(sub_payload.keys())
                cur.execute(
                    sql.SQL("INSERT INTO {}.{} ({}) VALUES ({}) RETURNING {}").format(
                        sql.Identifier(self.schema_name),
                        sql.Identifier(sub_table),
                        sql.SQL(", ").join(sql.Identifier(c) for c in s_cols),
                        sql.SQL(", ").join(sql.Placeholder() for _ in s_cols),
                        ret_cols,
                    ),
                    list(sub_payload.values()),
                )
                saved_row = _convert_row(cur.fetchone())
            else:
                update_prod = {k: v for k, v in prod_payload.items() if k != "id"}
                if update_prod:
                    p_sets = [
                        sql.SQL("{} = %s").format(sql.Identifier(c)) for c in update_prod.keys()
                    ]
                    cur.execute(
                        sql.SQL("UPDATE {}.{} SET {} WHERE id = %s").format(
                            sql.Identifier(self.schema_name),
                            sql.Identifier(produto_tbl),
                            sql.SQL(", ").join(p_sets),
                        ),
                        list(update_prod.values()) + [prod_id],
                    )

                update_sub = {k: v for k, v in sub_data.items() if k != "id_produto"}
                if update_sub:
                    s_sets = [
                        sql.SQL("{} = %s").format(sql.Identifier(c)) for c in update_sub.keys()
                    ]
                    cur.execute(
                        sql.SQL(
                            "UPDATE {}.{} SET {} WHERE id_produto = %s RETURNING {}"
                        ).format(
                            sql.Identifier(self.schema_name),
                            sql.Identifier(sub_table),
                            sql.SQL(", ").join(s_sets),
                            ret_cols,
                        ),
                        list(update_sub.values()) + [prod_id],
                    )
                    saved_row = _convert_row(cur.fetchone())

        if not is_edit:
            self.adjust_cached_table_count(produto_tbl, +1)
            self.adjust_cached_table_count(sub_table, +1)
        self.invalidate_fk_cache(produto_tbl)
        self.invalidate_fk_cache(sub_table)
        return saved_row

    # =========================================================================
    # Operações Transacionais Compostas: Especializações de Pessoa
    # =========================================================================

    def fetch_pessoa_by_cpf(self, cpf: str) -> Dict[str, Any]:
        pessoa_tbl = self.resolve_table_name("pessoa") or "pessoa"
        schema = self.get_table_schema(pessoa_tbl)
        conn = self._ensure_connected()
        try:
            col_idents = [sql.Identifier(c.name) for c in schema.columns]
            with conn.cursor() as cur:
                cur.execute(
                    sql.SQL("SELECT {} FROM {}.{} WHERE cpf = %s").format(
                        sql.SQL(", ").join(col_idents),
                        sql.Identifier(self.schema_name),
                        sql.Identifier(pessoa_tbl),
                    ),
                    (cpf,),
                )
                row = cur.fetchone()
            if not row:
                return {}
            return {col.name: row[idx] for idx, col in enumerate(schema.columns)}
        except Exception:
            return {}

    def _upsert_pessoa_in_cursor(
        self,
        cur: psycopg2.extensions.cursor,
        pessoa_data: Dict[str, Any],
        tipo_pessoa: str,
        is_edit: bool,
    ) -> str:
        pessoa_tbl = self.resolve_table_name("pessoa") or "pessoa"
        payload = dict(pessoa_data)
        payload["tipo_pessoa"] = tipo_pessoa
        cpf = payload["cpf"]

        if not is_edit:
            cols = list(payload.keys())
            cur.execute(
                sql.SQL("INSERT INTO {}.{} ({}) VALUES ({})").format(
                    sql.Identifier(self.schema_name),
                    sql.Identifier(pessoa_tbl),
                    sql.SQL(", ").join(sql.Identifier(c) for c in cols),
                    sql.SQL(", ").join(sql.Placeholder() for _ in cols),
                ),
                list(payload.values()),
            )
        else:
            update_cols = {k: v for k, v in payload.items() if k != "cpf"}
            if update_cols:
                set_clauses = [
                    sql.SQL("{} = %s").format(sql.Identifier(c)) for c in update_cols.keys()
                ]
                cur.execute(
                    sql.SQL("UPDATE {}.{} SET {} WHERE cpf = %s").format(
                        sql.Identifier(self.schema_name),
                        sql.Identifier(pessoa_tbl),
                        sql.SQL(", ").join(set_clauses),
                    ),
                    list(update_cols.values()) + [cpf],
                )
        return cpf

    def save_voluntario_with_pessoa(
        self,
        voluntario_table: str,
        pessoa_data: Dict[str, Any],
        voluntario_data: Dict[str, Any],
        is_edit: bool = False,
    ) -> Optional[Tuple[Any, ...]]:
        """Salva Pessoa ('Voluntário') + Voluntario em 1 transação e retorna a linha salva."""
        ret_cols = self._returning_cols(voluntario_table)
        saved_row: Optional[Tuple[Any, ...]] = None
        with self._transaction() as cur:
            cpf = self._upsert_pessoa_in_cursor(cur, pessoa_data, "Voluntário", is_edit)
            vol_payload = dict(voluntario_data)
            vol_payload["cpf_pessoa"] = cpf

            if not is_edit:
                cols = list(vol_payload.keys())
                vals = [
                    psycopg2.Binary(v) if isinstance(v, (bytes, bytearray)) else v
                    for v in vol_payload.values()
                ]
                cur.execute(
                    sql.SQL("INSERT INTO {}.{} ({}) VALUES ({}) RETURNING {}").format(
                        sql.Identifier(self.schema_name),
                        sql.Identifier(voluntario_table),
                        sql.SQL(", ").join(sql.Identifier(c) for c in cols),
                        sql.SQL(", ").join(sql.Placeholder() for _ in cols),
                        ret_cols,
                    ),
                    vals,
                )
                saved_row = _convert_row(cur.fetchone())
            else:
                update_cols = {k: v for k, v in vol_payload.items() if k != "cpf_pessoa"}
                if update_cols:
                    set_clauses = [
                        sql.SQL("{} = %s").format(sql.Identifier(c)) for c in update_cols.keys()
                    ]
                    vals = [
                        psycopg2.Binary(v) if isinstance(v, (bytes, bytearray)) else v
                        for v in update_cols.values()
                    ] + [cpf]
                    cur.execute(
                        sql.SQL("UPDATE {}.{} SET {} WHERE cpf_pessoa = %s RETURNING {}").format(
                            sql.Identifier(self.schema_name),
                            sql.Identifier(voluntario_table),
                            sql.SQL(", ").join(set_clauses),
                            ret_cols,
                        ),
                        vals,
                    )
                    saved_row = _convert_row(cur.fetchone())

        if not is_edit:
            self.adjust_cached_table_count("pessoa", +1)
            self.adjust_cached_table_count(voluntario_table, +1)
        self.invalidate_fk_cache("pessoa")
        return saved_row

    def fetch_crianca_familia(self, cpf_crianca: str) -> List[Dict[str, Any]]:
        familia_tbl = self.resolve_table_name("familia") or "familia"
        conn = self._ensure_connected()
        try:
            with conn.cursor() as cur:
                cur.execute(
                    sql.SQL(
                        "SELECT cpf_membrofamiliar, relacao, responsavel "
                        "FROM {}.{} WHERE cpf_crianca = %s ORDER BY cpf_membrofamiliar"
                    ).format(
                        sql.Identifier(self.schema_name),
                        sql.Identifier(familia_tbl),
                    ),
                    (cpf_crianca,),
                )
                rows = cur.fetchall()
            return [
                {
                    "mode": "existing",
                    "cpf_membrofamiliar": r[0],
                    "relacao": r[1],
                    "responsavel": bool(r[2]) if r[2] is not None else False,
                }
                for r in rows
            ]
        except Exception:
            return []

    def save_crianca_with_familia(
        self,
        crianca_table: str,
        pessoa_data: Dict[str, Any],
        crianca_data: Dict[str, Any],
        familia_entries: List[Dict[str, Any]],
        is_edit: bool = False,
    ) -> Optional[Tuple[Any, ...]]:
        """Salva Pessoa ('Criança') + Crianca + Membros Familiares + Familia em 1 transação."""
        if not familia_entries:
            raise ValueError(
                "É obrigatório informar pelo menos 1 Membro Familiar para a criança."
            )

        familia_tbl = self.resolve_table_name("familia") or "familia"
        membro_tbl = self.resolve_table_name("membrofamiliar") or "membrofamiliar"
        ret_cols = self._returning_cols(crianca_table)
        saved_row: Optional[Tuple[Any, ...]] = None
        new_membros_count = 0

        with self._transaction() as cur:
            cpf_crianca = self._upsert_pessoa_in_cursor(cur, pessoa_data, "Criança", is_edit)
            cri_payload = dict(crianca_data)
            cri_payload["cpf_pessoa"] = cpf_crianca

            if not is_edit:
                cols = list(cri_payload.keys())
                cur.execute(
                    sql.SQL("INSERT INTO {}.{} ({}) VALUES ({}) RETURNING {}").format(
                        sql.Identifier(self.schema_name),
                        sql.Identifier(crianca_table),
                        sql.SQL(", ").join(sql.Identifier(c) for c in cols),
                        sql.SQL(", ").join(sql.Placeholder() for _ in cols),
                        ret_cols,
                    ),
                    list(cri_payload.values()),
                )
                saved_row = _convert_row(cur.fetchone())
            else:
                update_cols = {k: v for k, v in cri_payload.items() if k != "cpf_pessoa"}
                if update_cols:
                    set_clauses = [
                        sql.SQL("{} = %s").format(sql.Identifier(c)) for c in update_cols.keys()
                    ]
                    cur.execute(
                        sql.SQL("UPDATE {}.{} SET {} WHERE cpf_pessoa = %s RETURNING {}").format(
                            sql.Identifier(self.schema_name),
                            sql.Identifier(crianca_table),
                            sql.SQL(", ").join(set_clauses),
                            ret_cols,
                        ),
                        list(update_cols.values()) + [cpf_crianca],
                    )
                    saved_row = _convert_row(cur.fetchone())
                cur.execute(
                    sql.SQL("DELETE FROM {}.{} WHERE cpf_crianca = %s").format(
                        sql.Identifier(self.schema_name),
                        sql.Identifier(familia_tbl),
                    ),
                    (cpf_crianca,),
                )

            for entry in familia_entries:
                if entry.get("mode") == "new":
                    new_membros_count += 1
                    mf_pessoa = dict(entry["pessoa_data"])
                    cpf_membro = self._upsert_pessoa_in_cursor(
                        cur, mf_pessoa, "Membro Familiar", is_edit=False
                    )
                    mf_data = dict(entry.get("membro_data", {}))
                    mf_data["cpf_pessoa"] = cpf_membro
                    m_cols = list(mf_data.keys())
                    cur.execute(
                        sql.SQL("INSERT INTO {}.{} ({}) VALUES ({})").format(
                            sql.Identifier(self.schema_name),
                            sql.Identifier(membro_tbl),
                            sql.SQL(", ").join(sql.Identifier(c) for c in m_cols),
                            sql.SQL(", ").join(sql.Placeholder() for _ in m_cols),
                        ),
                        list(mf_data.values()),
                    )
                else:
                    cpf_membro = entry["cpf_membrofamiliar"]

                cur.execute(
                    sql.SQL(
                        "INSERT INTO {}.{} (cpf_membrofamiliar, cpf_crianca, relacao, responsavel) "
                        "VALUES (%s, %s, %s, %s)"
                    ).format(
                        sql.Identifier(self.schema_name),
                        sql.Identifier(familia_tbl),
                    ),
                    (
                        cpf_membro,
                        cpf_crianca,
                        entry["relacao"],
                        bool(entry.get("responsavel", False)),
                    ),
                )

        if not is_edit:
            self.adjust_cached_table_count("pessoa", 1 + new_membros_count)
            self.adjust_cached_table_count(crianca_table, +1)
            self.adjust_cached_table_count("membrofamiliar", new_membros_count)
            self.adjust_cached_table_count("familia", len(familia_entries))
        self.invalidate_fk_cache("pessoa")
        return saved_row

    def fetch_membro_criancas(self, cpf_membro: str) -> List[Dict[str, Any]]:
        familia_tbl = self.resolve_table_name("familia") or "familia"
        conn = self._ensure_connected()
        try:
            with conn.cursor() as cur:
                cur.execute(
                    sql.SQL(
                        "SELECT cpf_crianca, relacao, responsavel "
                        "FROM {}.{} WHERE cpf_membrofamiliar = %s ORDER BY cpf_crianca"
                    ).format(
                        sql.Identifier(self.schema_name),
                        sql.Identifier(familia_tbl),
                    ),
                    (cpf_membro,),
                )
                rows = cur.fetchall()
            return [
                {
                    "cpf_crianca": r[0],
                    "relacao": r[1],
                    "responsavel": bool(r[2]) if r[2] is not None else False,
                }
                for r in rows
            ]
        except Exception:
            return []

    def save_membrofamiliar_with_criancas(
        self,
        membro_table: str,
        pessoa_data: Dict[str, Any],
        membro_data: Dict[str, Any],
        crianca_links: List[Dict[str, Any]],
        is_edit: bool = False,
    ) -> Optional[Tuple[Any, ...]]:
        """Salva Pessoa ('Membro Familiar') + MembroFamiliar + vínculos com >=1 Criança."""
        if not crianca_links:
            raise ValueError(
                "Não é possível cadastrar um Membro Familiar sem vincular pelo menos 1 Criança."
            )

        familia_tbl = self.resolve_table_name("familia") or "familia"
        ret_cols = self._returning_cols(membro_table)
        saved_row: Optional[Tuple[Any, ...]] = None

        with self._transaction() as cur:
            cpf_membro = self._upsert_pessoa_in_cursor(
                cur, pessoa_data, "Membro Familiar", is_edit
            )
            mf_payload = dict(membro_data)
            mf_payload["cpf_pessoa"] = cpf_membro

            if not is_edit:
                cols = list(mf_payload.keys())
                cur.execute(
                    sql.SQL("INSERT INTO {}.{} ({}) VALUES ({}) RETURNING {}").format(
                        sql.Identifier(self.schema_name),
                        sql.Identifier(membro_table),
                        sql.SQL(", ").join(sql.Identifier(c) for c in cols),
                        sql.SQL(", ").join(sql.Placeholder() for _ in cols),
                        ret_cols,
                    ),
                    list(mf_payload.values()),
                )
                saved_row = _convert_row(cur.fetchone())
            else:
                update_cols = {k: v for k, v in mf_payload.items() if k != "cpf_pessoa"}
                if update_cols:
                    set_clauses = [
                        sql.SQL("{} = %s").format(sql.Identifier(c)) for c in update_cols.keys()
                    ]
                    cur.execute(
                        sql.SQL("UPDATE {}.{} SET {} WHERE cpf_pessoa = %s RETURNING {}").format(
                            sql.Identifier(self.schema_name),
                            sql.Identifier(membro_table),
                            sql.SQL(", ").join(set_clauses),
                            ret_cols,
                        ),
                        list(update_cols.values()) + [cpf_membro],
                    )
                    saved_row = _convert_row(cur.fetchone())
                cur.execute(
                    sql.SQL("DELETE FROM {}.{} WHERE cpf_membrofamiliar = %s").format(
                        sql.Identifier(self.schema_name),
                        sql.Identifier(familia_tbl),
                    ),
                    (cpf_membro,),
                )

            for link in crianca_links:
                cur.execute(
                    sql.SQL(
                        "INSERT INTO {}.{} (cpf_membrofamiliar, cpf_crianca, relacao, responsavel) "
                        "VALUES (%s, %s, %s, %s)"
                    ).format(
                        sql.Identifier(self.schema_name),
                        sql.Identifier(familia_tbl),
                    ),
                    (
                        cpf_membro,
                        link["cpf_crianca"],
                        link["relacao"],
                        bool(link.get("responsavel", False)),
                    ),
                )

        if not is_edit:
            self.adjust_cached_table_count("pessoa", +1)
            self.adjust_cached_table_count(membro_table, +1)
            self.adjust_cached_table_count("familia", len(crianca_links))
        self.invalidate_fk_cache("pessoa")
        return saved_row

    # =========================================================================
    # Operações Transacionais Compostas: Evento + Voluntários + Pauta + Despesas
    # =========================================================================

    def fetch_evento_relations(self, evento_id: int) -> Dict[str, List[Dict[str, Any]]]:
        esc_tbl = self.resolve_table_name("escalacaoevento") or "escalacaoevento"
        pauta_tbl = self.resolve_table_name("pauta") or "pauta"
        desp_tbl = self.resolve_table_name("despesa") or "despesa"

        conn = self._ensure_connected()
        result: Dict[str, List[Dict[str, Any]]] = {
            "voluntarios": [],
            "pauta": [],
            "despesas": [],
        }
        try:
            with conn.cursor() as cur:
                if self.get_cached_table_count(esc_tbl) != 0:
                    cur.execute(
                        sql.SQL(
                            "SELECT cpf_pessoa FROM {}.{} WHERE id_evento = %s ORDER BY cpf_pessoa"
                        ).format(sql.Identifier(self.schema_name), sql.Identifier(esc_tbl)),
                        (evento_id,),
                    )
                    result["voluntarios"] = [{"cpf_pessoa": r[0]} for r in cur.fetchall()]

                if self.get_cached_table_count(pauta_tbl) != 0:
                    cur.execute(
                        sql.SQL(
                            "SELECT cpf_pessoa, comportamento FROM {}.{} "
                            "WHERE id_evento = %s ORDER BY cpf_pessoa"
                        ).format(sql.Identifier(self.schema_name), sql.Identifier(pauta_tbl)),
                        (evento_id,),
                    )
                    result["pauta"] = [
                        {"cpf_pessoa": r[0], "comportamento": r[1]} for r in cur.fetchall()
                    ]

                if self.get_cached_table_count(desp_tbl) != 0:
                    cur.execute(
                        sql.SQL(
                            "SELECT id, data, valor, descricao, id_categoriadespesa "
                            "FROM {}.{} WHERE id_evento = %s ORDER BY id"
                        ).format(sql.Identifier(self.schema_name), sql.Identifier(desp_tbl)),
                        (evento_id,),
                    )
                    result["despesas"] = [
                        {
                            "id": r[0],
                            "data": r[1],
                            "valor": r[2],
                            "descricao": r[3],
                            "id_categoriadespesa": r[4],
                        }
                        for r in cur.fetchall()
                    ]
        except Exception:
            pass
        return result

    def save_evento_with_relations(
        self,
        evento_table: str,
        evento_data: Dict[str, Any],
        voluntarios: List[str],
        pauta_rows: List[Dict[str, Any]],
        despesas: List[Dict[str, Any]],
        original_pk: Optional[Dict[str, Any]] = None,
    ) -> Tuple[int, Optional[Tuple[Any, ...]]]:
        """Salva Evento + EscalacaoEvento + Pauta + Despesas em 1 transação e retorna (id, linha)."""
        esc_tbl = self.resolve_table_name("escalacaoevento") or "escalacaoevento"
        pauta_tbl = self.resolve_table_name("pauta") or "pauta"
        desp_tbl = self.resolve_table_name("despesa") or "despesa"
        ret_cols = self._returning_cols(evento_table)
        saved_row: Optional[Tuple[Any, ...]] = None

        with self._transaction() as cur:
            if original_pk is None:
                cols = list(evento_data.keys())
                vals = [
                    psycopg2.Binary(v) if isinstance(v, (bytes, bytearray)) else v
                    for v in evento_data.values()
                ]
                cur.execute(
                    sql.SQL("INSERT INTO {}.{} ({}) VALUES ({}) RETURNING {}").format(
                        sql.Identifier(self.schema_name),
                        sql.Identifier(evento_table),
                        sql.SQL(", ").join(sql.Identifier(c) for c in cols),
                        sql.SQL(", ").join(sql.Placeholder() for _ in cols),
                        ret_cols,
                    ),
                    vals,
                )
                saved_row = _convert_row(cur.fetchone())
                schema = self.get_table_schema(evento_table)
                id_idx = next(i for i, c in enumerate(schema.columns) if c.name == "id")
                evento_id = int(saved_row[id_idx])
            else:
                set_clauses = [
                    sql.SQL("{} = %s").format(sql.Identifier(c)) for c in evento_data.keys()
                ]
                where_clauses = [
                    sql.SQL("{} = %s").format(sql.Identifier(pk)) for pk in original_pk.keys()
                ]
                params = [
                    psycopg2.Binary(v) if isinstance(v, (bytes, bytearray)) else v
                    for v in evento_data.values()
                ] + list(original_pk.values())
                cur.execute(
                    sql.SQL("UPDATE {}.{} SET {} WHERE {} RETURNING {}").format(
                        sql.Identifier(self.schema_name),
                        sql.Identifier(evento_table),
                        sql.SQL(", ").join(set_clauses),
                        sql.SQL(" AND ").join(where_clauses),
                        ret_cols,
                    ),
                    params,
                )
                saved_row = _convert_row(cur.fetchone())
                evento_id = int(original_pk["id"])

            # 1. Voluntários Escalados
            if original_pk is not None:
                cur.execute(
                    sql.SQL("DELETE FROM {}.{} WHERE id_evento = %s").format(
                        sql.Identifier(self.schema_name), sql.Identifier(esc_tbl)
                    ),
                    (evento_id,),
                )
            for cpf_vol in voluntarios:
                cur.execute(
                    sql.SQL(
                        "INSERT INTO {}.{} (id_evento, cpf_pessoa) VALUES (%s, %s)"
                    ).format(sql.Identifier(self.schema_name), sql.Identifier(esc_tbl)),
                    (evento_id, cpf_vol),
                )

            # 2. Crianças na Pauta
            if original_pk is not None:
                cur.execute(
                    sql.SQL("DELETE FROM {}.{} WHERE id_evento = %s").format(
                        sql.Identifier(self.schema_name), sql.Identifier(pauta_tbl)
                    ),
                    (evento_id,),
                )
            for p in pauta_rows:
                cur.execute(
                    sql.SQL(
                        "INSERT INTO {}.{} (id_evento, cpf_pessoa, comportamento) "
                        "VALUES (%s, %s, %s)"
                    ).format(sql.Identifier(self.schema_name), sql.Identifier(pauta_tbl)),
                    (evento_id, p["cpf_pessoa"], p.get("comportamento")),
                )

            # 3. Despesas do Evento
            id_frente = evento_data.get("id_frente")
            existing_desp_ids = set()
            if original_pk is not None:
                cur.execute(
                    sql.SQL("SELECT id FROM {}.{} WHERE id_evento = %s").format(
                        sql.Identifier(self.schema_name), sql.Identifier(desp_tbl)
                    ),
                    (evento_id,),
                )
                existing_desp_ids = {r[0] for r in cur.fetchall()}
                kept_desp_ids = {d["id"] for d in despesas if d.get("id") is not None}
                remove_ids = list(existing_desp_ids - kept_desp_ids)
                if remove_ids:
                    cur.execute(
                        sql.SQL(
                            "DELETE FROM {}.{} WHERE id = ANY(%s) AND id_evento = %s"
                        ).format(sql.Identifier(self.schema_name), sql.Identifier(desp_tbl)),
                        (remove_ids, evento_id),
                    )

            for desp in despesas:
                if desp.get("id") is not None and desp["id"] in existing_desp_ids:
                    cur.execute(
                        sql.SQL(
                            "UPDATE {}.{} SET data = %s, valor = %s, descricao = %s, "
                            "id_categoriadespesa = %s, id_frente = %s WHERE id = %s"
                        ).format(sql.Identifier(self.schema_name), sql.Identifier(desp_tbl)),
                        (
                            desp["data"],
                            desp["valor"],
                            desp.get("descricao"),
                            desp["id_categoriadespesa"],
                            id_frente,
                            desp["id"],
                        ),
                    )
                else:
                    cur.execute(
                        sql.SQL(
                            "INSERT INTO {}.{} "
                            "(data, valor, descricao, id_categoriadespesa, id_evento, id_frente) "
                            "VALUES (%s, %s, %s, %s, %s, %s)"
                        ).format(sql.Identifier(self.schema_name), sql.Identifier(desp_tbl)),
                        (
                            desp["data"],
                            desp["valor"],
                            desp.get("descricao"),
                            desp["id_categoriadespesa"],
                            evento_id,
                            id_frente,
                        ),
                    )

        if original_pk is None:
            self.adjust_cached_table_count(evento_table, +1)
            self.adjust_cached_table_count("escalacaoevento", len(voluntarios))
            self.adjust_cached_table_count("pauta", len(pauta_rows))
            self.adjust_cached_table_count("despesa", len(despesas))
        self.invalidate_fk_cache(evento_table)
        return evento_id, saved_row

    # =========================================================================
    # Operações Transacionais Compostas: Doação (Dinheiro ou Produto + Composição)
    # =========================================================================

    def fetch_doacao_details(self, doacao_id: int) -> Dict[str, Any]:
        """Carrega os detalhes de DoacaoDinheiro ou ComposicaoDoacaoProduto para uma Doação."""
        din_tbl = self.resolve_table_name("doacaodinheiro") or "doacaodinheiro"
        comp_tbl = self.resolve_table_name("composicaodoacaoproduto") or "composicaodoacaoproduto"

        conn = self._ensure_connected()
        details: Dict[str, Any] = {"valor": None, "produtos": []}
        try:
            with conn.cursor() as cur:
                if self.get_cached_table_count(din_tbl) != 0:
                    cur.execute(
                        sql.SQL("SELECT valor FROM {}.{} WHERE id_doacao = %s").format(
                            sql.Identifier(self.schema_name),
                            sql.Identifier(din_tbl),
                        ),
                        (doacao_id,),
                    )
                    row = cur.fetchone()
                    if row is not None:
                        details["valor"] = row[0]

                if self.get_cached_table_count(comp_tbl) != 0:
                    cur.execute(
                        sql.SQL(
                            "SELECT id_produto, qtd FROM {}.{} WHERE id_doacao = %s ORDER BY id_produto"
                        ).format(
                            sql.Identifier(self.schema_name),
                            sql.Identifier(comp_tbl),
                        ),
                        (doacao_id,),
                    )
                    details["produtos"] = [
                        {"id_produto": r[0], "qtd": int(r[1])} for r in cur.fetchall()
                    ]
        except Exception:
            pass
        return details

    def save_doacao_with_details(
        self,
        doacao_table: str,
        doacao_data: Dict[str, Any],
        valor_dinheiro: Any = None,
        produtos: Optional[List[Dict[str, Any]]] = None,
        original_pk: Optional[Dict[str, Any]] = None,
    ) -> Tuple[int, Optional[Tuple[Any, ...]]]:
        """Salva Doacao + (DoacaoDinheiro OU DoacaoProduto + ComposicaoDoacaoProduto) em 1 transação."""
        din_tbl = self.resolve_table_name("doacaodinheiro") or "doacaodinheiro"
        prod_doacao_tbl = self.resolve_table_name("doacaoproduto") or "doacaoproduto"
        comp_tbl = self.resolve_table_name("composicaodoacaoproduto") or "composicaodoacaoproduto"
        ret_cols = self._returning_cols(doacao_table)

        tipo = str(doacao_data.get("tipo_doacao", "")).strip()
        produtos_list = produtos or []
        if tipo.lower() == "dinheiro" and valor_dinheiro is None:
            raise ValueError("Informe o valor da doação em dinheiro.")
        if tipo.lower() == "produto" and not produtos_list:
            raise ValueError("Adicione pelo menos 1 produto para a doação de produtos.")

        saved_row: Optional[Tuple[Any, ...]] = None
        with self._transaction() as cur:
            if original_pk is None:
                cols = list(doacao_data.keys())
                cur.execute(
                    sql.SQL("INSERT INTO {}.{} ({}) VALUES ({}) RETURNING {}").format(
                        sql.Identifier(self.schema_name),
                        sql.Identifier(doacao_table),
                        sql.SQL(", ").join(sql.Identifier(c) for c in cols),
                        sql.SQL(", ").join(sql.Placeholder() for _ in cols),
                        ret_cols,
                    ),
                    list(doacao_data.values()),
                )
                saved_row = _convert_row(cur.fetchone())
                schema = self.get_table_schema(doacao_table)
                id_idx = next(i for i, c in enumerate(schema.columns) if c.name == "id")
                doacao_id = int(saved_row[id_idx])
            else:
                set_clauses = [
                    sql.SQL("{} = %s").format(sql.Identifier(c)) for c in doacao_data.keys()
                ]
                where_clauses = [
                    sql.SQL("{} = %s").format(sql.Identifier(pk)) for pk in original_pk.keys()
                ]
                cur.execute(
                    sql.SQL("UPDATE {}.{} SET {} WHERE {} RETURNING {}").format(
                        sql.Identifier(self.schema_name),
                        sql.Identifier(doacao_table),
                        sql.SQL(", ").join(set_clauses),
                        sql.SQL(" AND ").join(where_clauses),
                        ret_cols,
                    ),
                    list(doacao_data.values()) + list(original_pk.values()),
                )
                saved_row = _convert_row(cur.fetchone())
                doacao_id = int(original_pk["id"])

            if tipo.lower() == "dinheiro":
                # Caso tenha sido alterada de Produto -> Dinheiro, limpa DoacaoProduto (cascateia composição)
                if original_pk is not None:
                    cur.execute(
                        sql.SQL("DELETE FROM {}.{} WHERE id_doacao = %s").format(
                            sql.Identifier(self.schema_name),
                            sql.Identifier(prod_doacao_tbl),
                        ),
                        (doacao_id,),
                    )
                cur.execute(
                    sql.SQL(
                        "INSERT INTO {}.{} (id_doacao, valor) VALUES (%s, %s) "
                        "ON CONFLICT (id_doacao) DO UPDATE SET valor = EXCLUDED.valor"
                    ).format(
                        sql.Identifier(self.schema_name),
                        sql.Identifier(din_tbl),
                    ),
                    (doacao_id, valor_dinheiro),
                )
            else:
                # Tipo Produto: cria/garante registro em DoacaoProduto (FK obrigatória) e preenche ComposicaoDoacaoProduto
                if original_pk is not None:
                    cur.execute(
                        sql.SQL("DELETE FROM {}.{} WHERE id_doacao = %s").format(
                            sql.Identifier(self.schema_name),
                            sql.Identifier(din_tbl),
                        ),
                        (doacao_id,),
                    )
                cur.execute(
                    sql.SQL(
                        "INSERT INTO {}.{} (id_doacao) VALUES (%s) ON CONFLICT (id_doacao) DO NOTHING"
                    ).format(
                        sql.Identifier(self.schema_name),
                        sql.Identifier(prod_doacao_tbl),
                    ),
                    (doacao_id,),
                )
                if original_pk is not None:
                    cur.execute(
                        sql.SQL("DELETE FROM {}.{} WHERE id_doacao = %s").format(
                            sql.Identifier(self.schema_name),
                            sql.Identifier(comp_tbl),
                        ),
                        (doacao_id,),
                    )
                for item in produtos_list:
                    cur.execute(
                        sql.SQL(
                            "INSERT INTO {}.{} (id_produto, id_doacao, qtd) VALUES (%s, %s, %s)"
                        ).format(
                            sql.Identifier(self.schema_name),
                            sql.Identifier(comp_tbl),
                        ),
                        (item["id_produto"], doacao_id, int(item["qtd"])),
                    )

        if original_pk is None:
            self.adjust_cached_table_count(doacao_table, +1)
            if tipo.lower() == "dinheiro":
                self.adjust_cached_table_count(din_tbl, +1)
            else:
                self.adjust_cached_table_count(prod_doacao_tbl, +1)
                self.adjust_cached_table_count(comp_tbl, len(produtos_list))
        self.invalidate_fk_cache(doacao_table)
        self.invalidate_fk_cache(prod_doacao_tbl)
        return doacao_id, saved_row

    # =========================================================================
    # Operações Transacionais Compostas: Repasse + ComposicaoRepasse + Saldo
    # =========================================================================

    def fetch_produtos_com_saldo(
        self, exclude_repasse_id: Optional[int] = None
    ) -> List[Dict[str, Any]]:
        """Retorna todos os produtos com saldo disponível:
        saldo = COALESCE(produto.qtd_estoque, 0)
              + SUM(composicaodoacaoproduto.qtd)
              - SUM(composicaorepasse.qtd) [excluindo exclude_repasse_id se em edição].
        """
        prod_tbl = self.resolve_table_name("produto") or "produto"
        comp_doacao_tbl = (
            self.resolve_table_name("composicaodoacaoproduto") or "composicaodoacaoproduto"
        )
        comp_rep_tbl = self.resolve_table_name("composicaorepasse") or "composicaorepasse"

        if self.get_cached_table_count(prod_tbl) == 0:
            return []

        conn = self._ensure_connected()
        with conn.cursor() as cur:
            cur.execute(
                sql.SQL(
                    """
                    SELECT
                        p.id,
                        p.descricao,
                        COALESCE(p.qtd_estoque, 0)::int AS qtd_base,
                        COALESCE(d.total_doado, 0)::int AS total_doado,
                        COALESCE(r.total_repassado, 0)::int AS total_repassado,
                        (
                            COALESCE(p.qtd_estoque, 0)
                            + COALESCE(d.total_doado, 0)
                            - COALESCE(r.total_repassado, 0)
                        )::int AS saldo_disponivel
                    FROM {sch}.{prod} p
                    LEFT JOIN (
                        SELECT id_produto, SUM(qtd) AS total_doado
                        FROM {sch}.{comp_d}
                        GROUP BY id_produto
                    ) d ON d.id_produto = p.id
                    LEFT JOIN (
                        SELECT id_produto, SUM(qtd) AS total_repassado
                        FROM {sch}.{comp_r}
                        WHERE (%s::int IS NULL OR id_repasse <> %s::int)
                        GROUP BY id_produto
                    ) r ON r.id_produto = p.id
                    ORDER BY p.id;
                    """
                ).format(
                    sch=sql.Identifier(self.schema_name),
                    prod=sql.Identifier(prod_tbl),
                    comp_d=sql.Identifier(comp_doacao_tbl),
                    comp_r=sql.Identifier(comp_rep_tbl),
                ),
                (exclude_repasse_id, exclude_repasse_id),
            )
            return [
                {
                    "id": row[0],
                    "descricao": row[1],
                    "qtd_base": int(row[2]),
                    "total_doado": int(row[3]),
                    "total_repassado": int(row[4]),
                    "saldo_disponivel": int(row[5]),
                }
                for row in cur.fetchall()
            ]

    def fetch_repasse_produtos(self, repasse_id: int) -> List[Dict[str, Any]]:
        """Busca todos os produtos e quantidades vinculados a um Repasse."""
        comp_rep_tbl = self.resolve_table_name("composicaorepasse") or "composicaorepasse"
        if self.get_cached_table_count(comp_rep_tbl) == 0:
            return []
        conn = self._ensure_connected()
        try:
            with conn.cursor() as cur:
                cur.execute(
                    sql.SQL(
                        "SELECT id_produto, qtd FROM {}.{} WHERE id_repasse = %s ORDER BY id_produto"
                    ).format(
                        sql.Identifier(self.schema_name),
                        sql.Identifier(comp_rep_tbl),
                    ),
                    (repasse_id,),
                )
                return [{"id_produto": r[0], "qtd": int(r[1])} for r in cur.fetchall()]
        except Exception:
            return []

    def save_repasse_with_produtos(
        self,
        repasse_table: str,
        repasse_data: Dict[str, Any],
        produtos: List[Dict[str, Any]],
        original_pk: Optional[Dict[str, Any]] = None,
    ) -> Tuple[int, Optional[Tuple[Any, ...]]]:
        """Salva Repasse + ComposicaoRepasse em 1 transação validando o saldo disponível no banco."""
        if not produtos:
            raise ValueError("Adicione pelo menos 1 produto para o repasse.")

        prod_tbl = self.resolve_table_name("produto") or "produto"
        comp_doacao_tbl = (
            self.resolve_table_name("composicaodoacaoproduto") or "composicaodoacaoproduto"
        )
        comp_rep_tbl = self.resolve_table_name("composicaorepasse") or "composicaorepasse"
        ret_cols = self._returning_cols(repasse_table)
        exclude_id = int(original_pk["id"]) if original_pk is not None else None
        prod_ids = [int(item["id_produto"]) for item in produtos]

        saved_row: Optional[Tuple[Any, ...]] = None
        with self._transaction() as cur:
            # 1. Revalida saldo disponível dentro da transação (garantia contra corrida/dados antigos)
            cur.execute(
                sql.SQL(
                    """
                    SELECT
                        p.id,
                        p.descricao,
                        COALESCE(p.qtd_estoque, 0)::int AS qtd_base,
                        COALESCE(d.total_doado, 0)::int AS total_doado,
                        COALESCE(r.total_repassado, 0)::int AS total_repassado,
                        (
                            COALESCE(p.qtd_estoque, 0)
                            + COALESCE(d.total_doado, 0)
                            - COALESCE(r.total_repassado, 0)
                        )::int AS saldo_disponivel
                    FROM {sch}.{prod} p
                    LEFT JOIN (
                        SELECT id_produto, SUM(qtd) AS total_doado
                        FROM {sch}.{comp_d}
                        WHERE id_produto = ANY(%s)
                        GROUP BY id_produto
                    ) d ON d.id_produto = p.id
                    LEFT JOIN (
                        SELECT id_produto, SUM(qtd) AS total_repassado
                        FROM {sch}.{comp_r}
                        WHERE id_produto = ANY(%s)
                          AND (%s::int IS NULL OR id_repasse <> %s::int)
                        GROUP BY id_produto
                    ) r ON r.id_produto = p.id
                    WHERE p.id = ANY(%s);
                    """
                ).format(
                    sch=sql.Identifier(self.schema_name),
                    prod=sql.Identifier(prod_tbl),
                    comp_d=sql.Identifier(comp_doacao_tbl),
                    comp_r=sql.Identifier(comp_rep_tbl),
                ),
                (prod_ids, prod_ids, exclude_id, exclude_id, prod_ids),
            )
            saldo_map = {
                int(r[0]): {
                    "descricao": r[1],
                    "qtd_base": int(r[2]),
                    "total_doado": int(r[3]),
                    "total_repassado": int(r[4]),
                    "saldo_disponivel": int(r[5]),
                }
                for r in cur.fetchall()
            }

            for item in produtos:
                pid = int(item["id_produto"])
                qtd = int(item["qtd"])
                if qtd <= 0:
                    raise ValueError("A quantidade repassada deve ser maior que zero.")
                info = saldo_map.get(pid)
                if info is None:
                    raise ValueError(f"Produto #{pid} não encontrado no banco.")
                disp = info["saldo_disponivel"]
                if qtd > disp:
                    raise ValueError(
                        f"Saldo insuficiente para '{info['descricao']}' (ID {pid}):\n"
                        f"Solicitado: {qtd} · Disponível: {max(0, disp)}\n"
                        f"(Base: {info['qtd_base']} + Doações: {info['total_doado']} "
                        f"- Repasses anteriores: {info['total_repassado']})"
                    )

            # 2. Insere ou atualiza Repasse
            if original_pk is None:
                cols = list(repasse_data.keys())
                cur.execute(
                    sql.SQL("INSERT INTO {}.{} ({}) VALUES ({}) RETURNING {}").format(
                        sql.Identifier(self.schema_name),
                        sql.Identifier(repasse_table),
                        sql.SQL(", ").join(sql.Identifier(c) for c in cols),
                        sql.SQL(", ").join(sql.Placeholder() for _ in cols),
                        ret_cols,
                    ),
                    list(repasse_data.values()),
                )
                saved_row = _convert_row(cur.fetchone())
                schema = self.get_table_schema(repasse_table)
                id_idx = next(i for i, c in enumerate(schema.columns) if c.name == "id")
                repasse_id = int(saved_row[id_idx])
            else:
                set_clauses = [
                    sql.SQL("{} = %s").format(sql.Identifier(c)) for c in repasse_data.keys()
                ]
                where_clauses = [
                    sql.SQL("{} = %s").format(sql.Identifier(pk)) for pk in original_pk.keys()
                ]
                cur.execute(
                    sql.SQL("UPDATE {}.{} SET {} WHERE {} RETURNING {}").format(
                        sql.Identifier(self.schema_name),
                        sql.Identifier(repasse_table),
                        sql.SQL(", ").join(set_clauses),
                        sql.SQL(" AND ").join(where_clauses),
                        ret_cols,
                    ),
                    list(repasse_data.values()) + list(original_pk.values()),
                )
                saved_row = _convert_row(cur.fetchone())
                repasse_id = int(original_pk["id"])
                cur.execute(
                    sql.SQL("DELETE FROM {}.{} WHERE id_repasse = %s").format(
                        sql.Identifier(self.schema_name),
                        sql.Identifier(comp_rep_tbl),
                    ),
                    (repasse_id,),
                )

            # 3. Insere ComposicaoRepasse
            for item in produtos:
                cur.execute(
                    sql.SQL(
                        "INSERT INTO {}.{} (id_produto, id_repasse, qtd) VALUES (%s, %s, %s)"
                    ).format(
                        sql.Identifier(self.schema_name),
                        sql.Identifier(comp_rep_tbl),
                    ),
                    (int(item["id_produto"]), repasse_id, int(item["qtd"])),
                )

        if original_pk is None:
            self.adjust_cached_table_count(repasse_table, +1)
            self.adjust_cached_table_count(comp_rep_tbl, len(produtos))
        self.invalidate_fk_cache(repasse_table)
        return repasse_id, saved_row
