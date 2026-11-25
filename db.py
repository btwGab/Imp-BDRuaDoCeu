"""Camada de acesso ao banco de dados PostgreSQL (Aiven) com introspecção dinâmica e transações."""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Tuple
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
    "tipo_produto_enum": ["Alimento", "Vestuario", "Brinquedo", "Limpeza"],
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
    """Gerencia conexão, introspecção de tabelas/ENUMs e operações CRUD no PostgreSQL."""

    def __init__(self) -> None:
        self.conn: Optional[psycopg2.extensions.connection] = None
        self.config: Optional[ConnectionConfig] = None
        self.schema_name: str = "public"
        self._enums_cache: Dict[str, List[str]] = {}
        self._table_schema_cache: Dict[str, TableSchema] = {}
        self._table_name_map: Dict[str, str] = {}

    @property
    def is_connected(self) -> bool:
        return self.conn is not None and self.conn.closed == 0

    def connect(self, config: ConnectionConfig) -> None:
        self.disconnect()
        self.conn = psycopg2.connect(**config.to_psycopg2_kwargs())
        self.conn.autocommit = False
        self.config = config
        self.refresh_metadata()

    def test_connection(self, config: ConnectionConfig) -> str:
        """Testa a conexão sem substituir a conexão ativa e retorna a versão do PostgreSQL."""
        test_conn = psycopg2.connect(**config.to_psycopg2_kwargs())
        try:
            with test_conn.cursor() as cur:
                cur.execute("SELECT version();")
                row = cur.fetchone()
                return row[0] if row else "Conectado com sucesso."
        finally:
            test_conn.close()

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

    def _ensure_connected(self) -> psycopg2.extensions.connection:
        if self.conn is None or self.conn.closed != 0:
            if self.config is not None:
                self.conn = psycopg2.connect(**self.config.to_psycopg2_kwargs())
                self.conn.autocommit = False
            else:
                raise RuntimeError("Não há conexão ativa com o banco de dados.")
        return self.conn

    def _safe_rollback(self) -> None:
        if self.conn is not None and self.conn.closed == 0:
            try:
                self.conn.rollback()
            except Exception:
                pass

    def resolve_table_name(self, logical_name: str) -> Optional[str]:
        """Resolve o nome real da tabela no banco (case-insensitive)."""
        return self._table_name_map.get(logical_name.lower())

    def get_enum_values(self, enum_name: str) -> List[str]:
        if enum_name in self._enums_cache:
            return list(self._enums_cache[enum_name])
        return list(SPECS_ENUM_FALLBACK.get(enum_name, []))

    def refresh_metadata(self) -> None:
        """Recarrega tipos ENUM do catálogo do PostgreSQL e limpa cache de tabelas."""
        self._table_schema_cache.clear()
        self._enums_cache = self._load_enums()

    def _load_enums(self) -> Dict[str, List[str]]:
        conn = self._ensure_connected()
        enums: Dict[str, List[str]] = {}
        try:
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
            conn.commit()
        except Exception:
            self._safe_rollback()
            raise
        return enums

    def list_tables(self) -> List[Tuple[str, int]]:
        """Retorna lista de (nome_tabela, contagem) do schema public."""
        conn = self._ensure_connected()
        try:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    SELECT table_name
                    FROM information_schema.tables
                    WHERE table_schema = %s
                      AND table_type = 'BASE TABLE'
                    ORDER BY table_name;
                    """,
                    (self.schema_name,),
                )
                table_names = [r[0] for r in cur.fetchall()]
                self._table_name_map = {t.lower(): t for t in table_names}

                result: List[Tuple[str, int]] = []
                for tname in table_names:
                    cur.execute(
                        sql.SQL("SELECT COUNT(*) FROM {}.{}").format(
                            sql.Identifier(self.schema_name),
                            sql.Identifier(tname),
                        )
                    )
                    count = cur.fetchone()[0]
                    result.append((tname, count))
            conn.commit()
            return result
        except Exception:
            self._safe_rollback()
            raise

    def get_table_schema(self, table_name: str, use_cache: bool = True) -> TableSchema:
        """Retorna metadados completos de colunas, PKs, FKs, ENUMs e regras de obrigatoriedade."""
        if use_cache and table_name in self._table_schema_cache:
            return self._table_schema_cache[table_name]

        conn = self._ensure_connected()
        try:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    SELECT
                        column_name,
                        data_type,
                        udt_name,
                        is_nullable,
                        column_default,
                        character_maximum_length,
                        numeric_precision,
                        numeric_scale,
                        is_identity
                    FROM information_schema.columns
                    WHERE table_schema = %s
                      AND table_name = %s
                    ORDER BY ordinal_position;
                    """,
                    (self.schema_name, table_name),
                )
                col_rows = cur.fetchall()

                cur.execute(
                    """
                    SELECT a.attname
                    FROM pg_index i
                    JOIN pg_class c ON c.oid = i.indrelid
                    JOIN pg_namespace n ON n.oid = c.relnamespace
                    JOIN LATERAL unnest(i.indkey) WITH ORDINALITY AS k(attnum, ord) ON TRUE
                    JOIN pg_attribute a ON a.attrelid = i.indrelid AND a.attnum = k.attnum
                    WHERE i.indisprimary
                      AND n.nspname = %s
                      AND c.relname = %s
                    ORDER BY k.ord;
                    """,
                    (self.schema_name, table_name),
                )
                pk_columns = [r[0] for r in cur.fetchall()]

                cur.execute(
                    """
                    SELECT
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
                      AND ns.nspname = %s
                      AND cl.relname = %s;
                    """,
                    (self.schema_name, table_name),
                )
                fk_map: Dict[str, Tuple[str, str]] = {}
                for col_name, ft, fc in cur.fetchall():
                    fk_map[col_name] = (ft, fc)

            conn.commit()
        except Exception:
            self._safe_rollback()
            raise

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

        table_schema = TableSchema(
            name=table_name,
            schema=self.schema_name,
            columns=columns,
            pk_columns=pk_columns,
        )
        self._table_schema_cache[table_name] = table_schema
        return table_schema

    def check_prerequisites(self, table_name: str) -> List[PrerequisiteStatus]:
        """Verifica todos os pré-requisitos (regras de domínio + FKs) da tabela e retorna contagens."""
        specs = get_table_prerequisites(table_name)

        # Se a tabela não estiver no mapa explícito, deduz pré-requisitos a partir das FKs reais
        if not specs:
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

        conn = self._ensure_connected()
        statuses: List[PrerequisiteStatus] = []
        try:
            with conn.cursor() as cur:
                for spec in specs:
                    real_table = self.resolve_table_name(spec.table) or spec.table
                    try:
                        if spec.filter_col and spec.filter_val is not None:
                            cur.execute(
                                sql.SQL("SELECT COUNT(*) FROM {}.{} WHERE {} = %s").format(
                                    sql.Identifier(self.schema_name),
                                    sql.Identifier(real_table),
                                    sql.Identifier(spec.filter_col),
                                ),
                                (spec.filter_val,),
                            )
                        else:
                            cur.execute(
                                sql.SQL("SELECT COUNT(*) FROM {}.{}").format(
                                    sql.Identifier(self.schema_name),
                                    sql.Identifier(real_table),
                                )
                            )
                        count = int(cur.fetchone()[0])
                        statuses.append(PrerequisiteStatus(spec=spec, count=count, table_exists=True))
                    except psycopg2.Error:
                        self._safe_rollback()
                        statuses.append(PrerequisiteStatus(spec=spec, count=0, table_exists=False))
            conn.commit()
        except Exception:
            self._safe_rollback()
            raise
        return statuses

    def fetch_rows(
        self, table_name: str, limit: int = 2000
    ) -> Tuple[TableSchema, List[Tuple[Any, ...]]]:
        """Busca os registros da tabela ordenados pela chave primária."""
        schema = self.get_table_schema(table_name)
        conn = self._ensure_connected()
        try:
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
            conn.commit()

            rows: List[Tuple[Any, ...]] = []
            for row in raw_rows:
                converted = tuple(
                    bytes(val) if isinstance(val, memoryview) else val for val in row
                )
                rows.append(converted)
            return schema, rows
        except Exception:
            self._safe_rollback()
            raise

    def fetch_fk_options(
        self,
        foreign_table: str,
        foreign_column: str,
        limit: int = 500,
        filter_col: Optional[str] = None,
        filter_val: Optional[str] = None,
    ) -> List[Tuple[Any, str]]:
        """Busca opções existentes na tabela referenciada para exibir nos dropdowns."""
        real_table = self.resolve_table_name(foreign_table) or foreign_table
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

            with conn.cursor() as cur:
                # Especializações de Pessoa: busca nome via JOIN em pessoa
                if (
                    label_col is None
                    and foreign_column.lower() == "cpf_pessoa"
                    and real_table.lower() in ("voluntario", "crianca", "membrofamiliar")
                ):
                    pessoa_tbl = self.resolve_table_name("pessoa") or "pessoa"
                    try:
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
                        rows = cur.fetchall()
                        conn.commit()
                        return [
                            (val, f"{val} — {lbl}" if lbl else str(val))
                            for val, lbl in rows
                        ]
                    except Exception:
                        self._safe_rollback()

                if label_col:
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
                    rows = cur.fetchall()
                    conn.commit()
                    return [
                        (val, f"{val} — {lbl}" if lbl is not None else str(val))
                        for val, lbl in rows
                    ]

                cur.execute(
                    sql.SQL("SELECT {fk} FROM {sch}.{ft}{where} ORDER BY {fk} LIMIT %s").format(
                        fk=sql.Identifier(foreign_column),
                        sch=sql.Identifier(self.schema_name),
                        ft=sql.Identifier(real_table),
                        where=where_clause,
                    ),
                    params,
                )
                rows = cur.fetchall()
                conn.commit()
                return [(val, str(val)) for (val,) in rows]
        except Exception:
            self._safe_rollback()
            return []

    # =========================================================================
    # CRUD Genérico
    # =========================================================================

    def insert_row(self, table_name: str, data: Dict[str, Any]) -> None:
        conn = self._ensure_connected()
        try:
            with conn.cursor() as cur:
                if not data:
                    query = sql.SQL("INSERT INTO {}.{} DEFAULT VALUES").format(
                        sql.Identifier(self.schema_name),
                        sql.Identifier(table_name),
                    )
                    cur.execute(query)
                else:
                    cols = list(data.keys())
                    vals = [
                        psycopg2.Binary(v) if isinstance(v, (bytes, bytearray)) else v
                        for v in data.values()
                    ]
                    query = sql.SQL("INSERT INTO {}.{} ({}) VALUES ({})").format(
                        sql.Identifier(self.schema_name),
                        sql.Identifier(table_name),
                        sql.SQL(", ").join(sql.Identifier(c) for c in cols),
                        sql.SQL(", ").join(sql.Placeholder() for _ in cols),
                    )
                    cur.execute(query, vals)
            conn.commit()
        except Exception:
            self._safe_rollback()
            raise

    def update_row(
        self,
        table_name: str,
        pk_values: Dict[str, Any],
        data: Dict[str, Any],
    ) -> int:
        if not pk_values:
            raise ValueError("A tabela não possui chave primária definida para edição.")
        if not data:
            return 0

        conn = self._ensure_connected()
        try:
            set_clauses = [
                sql.SQL("{} = %s").format(sql.Identifier(col)) for col in data.keys()
            ]
            where_clauses = [
                sql.SQL("{} = %s").format(sql.Identifier(pk)) for pk in pk_values.keys()
            ]
            params = [
                psycopg2.Binary(v) if isinstance(v, (bytes, bytearray)) else v
                for v in data.values()
            ] + list(pk_values.values())

            query = sql.SQL("UPDATE {}.{} SET {} WHERE {}").format(
                sql.Identifier(self.schema_name),
                sql.Identifier(table_name),
                sql.SQL(", ").join(set_clauses),
                sql.SQL(" AND ").join(where_clauses),
            )
            with conn.cursor() as cur:
                cur.execute(query, params)
                affected = cur.rowcount
            conn.commit()
            return affected
        except Exception:
            self._safe_rollback()
            raise

    def delete_rows(self, table_name: str, pk_rows: List[Dict[str, Any]]) -> int:
        if not pk_rows:
            return 0

        conn = self._ensure_connected()
        deleted = 0
        tkey = table_name.lower()
        pessoa_tbl = self.resolve_table_name("pessoa") or "pessoa"
        try:
            with conn.cursor() as cur:
                # Especializações de Pessoa: remove em Pessoa (ON DELETE CASCADE) para não deixar órfãos
                if tkey in ("voluntario", "crianca", "membrofamiliar"):
                    for pk_values in pk_rows:
                        cpf = pk_values.get("cpf_pessoa")
                        if cpf is None:
                            raise ValueError("Chave primária 'cpf_pessoa' ausente.")
                        cur.execute(
                            sql.SQL("DELETE FROM {}.{} WHERE cpf = %s").format(
                                sql.Identifier(self.schema_name),
                                sql.Identifier(pessoa_tbl),
                            ),
                            (cpf,),
                        )
                        deleted += cur.rowcount
                else:
                    for pk_values in pk_rows:
                        if not pk_values:
                            raise ValueError(
                                "A tabela não possui chave primária definida para exclusão."
                            )
                        where_clauses = [
                            sql.SQL("{} = %s").format(sql.Identifier(pk))
                            for pk in pk_values.keys()
                        ]
                        query = sql.SQL("DELETE FROM {}.{} WHERE {}").format(
                            sql.Identifier(self.schema_name),
                            sql.Identifier(table_name),
                            sql.SQL(" AND ").join(where_clauses),
                        )
                        cur.execute(query, list(pk_values.values()))
                        deleted += cur.rowcount
            conn.commit()
            return deleted
        except Exception:
            self._safe_rollback()
            raise

    # =========================================================================
    # Operações Transacionais Compostas: Especializações de Pessoa
    # =========================================================================

    def fetch_pessoa_by_cpf(self, cpf: str) -> Dict[str, Any]:
        """Retorna os atributos da tabela Pessoa para o CPF informado."""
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
            conn.commit()
            if not row:
                return {}
            return {col.name: row[idx] for idx, col in enumerate(schema.columns)}
        except Exception:
            self._safe_rollback()
            return {}

    def _upsert_pessoa_in_cursor(
        self,
        cur: psycopg2.extensions.cursor,
        pessoa_data: Dict[str, Any],
        tipo_pessoa: str,
        is_edit: bool,
    ) -> str:
        """Insere ou atualiza o registro em Pessoa dentro de uma transação já aberta."""
        pessoa_tbl = self.resolve_table_name("pessoa") or "pessoa"
        payload = dict(pessoa_data)
        payload["tipo_pessoa"] = tipo_pessoa
        cpf = payload["cpf"]

        if not is_edit:
            cols = list(payload.keys())
            vals = list(payload.values())
            cur.execute(
                sql.SQL("INSERT INTO {}.{} ({}) VALUES ({})").format(
                    sql.Identifier(self.schema_name),
                    sql.Identifier(pessoa_tbl),
                    sql.SQL(", ").join(sql.Identifier(c) for c in cols),
                    sql.SQL(", ").join(sql.Placeholder() for _ in cols),
                ),
                vals,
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
    ) -> None:
        """Salva Pessoa ('Voluntário') + Voluntario em uma única transação atômica."""
        conn = self._ensure_connected()
        try:
            with conn.cursor() as cur:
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
                        sql.SQL("INSERT INTO {}.{} ({}) VALUES ({})").format(
                            sql.Identifier(self.schema_name),
                            sql.Identifier(voluntario_table),
                            sql.SQL(", ").join(sql.Identifier(c) for c in cols),
                            sql.SQL(", ").join(sql.Placeholder() for _ in cols),
                        ),
                        vals,
                    )
                else:
                    update_cols = {k: v for k, v in vol_payload.items() if k != "cpf_pessoa"}
                    if update_cols:
                        set_clauses = [
                            sql.SQL("{} = %s").format(sql.Identifier(c))
                            for c in update_cols.keys()
                        ]
                        vals = [
                            psycopg2.Binary(v) if isinstance(v, (bytes, bytearray)) else v
                            for v in update_cols.values()
                        ] + [cpf]
                        cur.execute(
                            sql.SQL("UPDATE {}.{} SET {} WHERE cpf_pessoa = %s").format(
                                sql.Identifier(self.schema_name),
                                sql.Identifier(voluntario_table),
                                sql.SQL(", ").join(set_clauses),
                            ),
                            vals,
                        )
            conn.commit()
        except Exception:
            self._safe_rollback()
            raise

    def fetch_crianca_familia(self, cpf_crianca: str) -> List[Dict[str, Any]]:
        """Busca todos os membros familiares vinculados à criança na tabela Familia."""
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
            conn.commit()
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
            self._safe_rollback()
            return []

    def save_crianca_with_familia(
        self,
        crianca_table: str,
        pessoa_data: Dict[str, Any],
        crianca_data: Dict[str, Any],
        familia_entries: List[Dict[str, Any]],
        is_edit: bool = False,
    ) -> None:
        """Salva Pessoa ('Criança') + Crianca + novos/existentes Membros Familiares + Familia em 1 transação."""
        if not familia_entries:
            raise ValueError(
                "É obrigatório informar pelo menos 1 Membro Familiar para a criança."
            )

        familia_tbl = self.resolve_table_name("familia") or "familia"
        membro_tbl = self.resolve_table_name("membrofamiliar") or "membrofamiliar"
        conn = self._ensure_connected()
        try:
            with conn.cursor() as cur:
                cpf_crianca = self._upsert_pessoa_in_cursor(
                    cur, pessoa_data, "Criança", is_edit
                )
                cri_payload = dict(crianca_data)
                cri_payload["cpf_pessoa"] = cpf_crianca

                if not is_edit:
                    cols = list(cri_payload.keys())
                    vals = list(cri_payload.values())
                    cur.execute(
                        sql.SQL("INSERT INTO {}.{} ({}) VALUES ({})").format(
                            sql.Identifier(self.schema_name),
                            sql.Identifier(crianca_table),
                            sql.SQL(", ").join(sql.Identifier(c) for c in cols),
                            sql.SQL(", ").join(sql.Placeholder() for _ in cols),
                        ),
                        vals,
                    )
                else:
                    update_cols = {k: v for k, v in cri_payload.items() if k != "cpf_pessoa"}
                    if update_cols:
                        set_clauses = [
                            sql.SQL("{} = %s").format(sql.Identifier(c))
                            for c in update_cols.keys()
                        ]
                        cur.execute(
                            sql.SQL("UPDATE {}.{} SET {} WHERE cpf_pessoa = %s").format(
                                sql.Identifier(self.schema_name),
                                sql.Identifier(crianca_table),
                                sql.SQL(", ").join(set_clauses),
                            ),
                            list(update_cols.values()) + [cpf_crianca],
                        )
                    cur.execute(
                        sql.SQL("DELETE FROM {}.{} WHERE cpf_crianca = %s").format(
                            sql.Identifier(self.schema_name),
                            sql.Identifier(familia_tbl),
                        ),
                        (cpf_crianca,),
                    )

                # Cria novos Membros Familiares (se houver) e vincula todos na tabela Familia
                for entry in familia_entries:
                    if entry.get("mode") == "new":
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
            conn.commit()
        except Exception:
            self._safe_rollback()
            raise

    def fetch_membro_criancas(self, cpf_membro: str) -> List[Dict[str, Any]]:
        """Busca todas as crianças vinculadas ao Membro Familiar na tabela Familia."""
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
            conn.commit()
            return [
                {
                    "cpf_crianca": r[0],
                    "relacao": r[1],
                    "responsavel": bool(r[2]) if r[2] is not None else False,
                }
                for r in rows
            ]
        except Exception:
            self._safe_rollback()
            return []

    def save_membrofamiliar_with_criancas(
        self,
        membro_table: str,
        pessoa_data: Dict[str, Any],
        membro_data: Dict[str, Any],
        crianca_links: List[Dict[str, Any]],
        is_edit: bool = False,
    ) -> None:
        """Salva Pessoa ('Membro Familiar') + MembroFamiliar + vínculos com >=1 Criança em 1 transação."""
        if not crianca_links:
            raise ValueError(
                "Não é possível cadastrar um Membro Familiar sem vincular pelo menos 1 Criança."
            )

        familia_tbl = self.resolve_table_name("familia") or "familia"
        conn = self._ensure_connected()
        try:
            with conn.cursor() as cur:
                cpf_membro = self._upsert_pessoa_in_cursor(
                    cur, pessoa_data, "Membro Familiar", is_edit
                )
                mf_payload = dict(membro_data)
                mf_payload["cpf_pessoa"] = cpf_membro

                if not is_edit:
                    cols = list(mf_payload.keys())
                    cur.execute(
                        sql.SQL("INSERT INTO {}.{} ({}) VALUES ({})").format(
                            sql.Identifier(self.schema_name),
                            sql.Identifier(membro_table),
                            sql.SQL(", ").join(sql.Identifier(c) for c in cols),
                            sql.SQL(", ").join(sql.Placeholder() for _ in cols),
                        ),
                        list(mf_payload.values()),
                    )
                else:
                    update_cols = {k: v for k, v in mf_payload.items() if k != "cpf_pessoa"}
                    if update_cols:
                        set_clauses = [
                            sql.SQL("{} = %s").format(sql.Identifier(c))
                            for c in update_cols.keys()
                        ]
                        cur.execute(
                            sql.SQL("UPDATE {}.{} SET {} WHERE cpf_pessoa = %s").format(
                                sql.Identifier(self.schema_name),
                                sql.Identifier(membro_table),
                                sql.SQL(", ").join(set_clauses),
                            ),
                            list(update_cols.values()) + [cpf_membro],
                        )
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
            conn.commit()
        except Exception:
            self._safe_rollback()
            raise

    # =========================================================================
    # Operações Transacionais Compostas: Evento + Voluntários + Pauta + Despesas
    # =========================================================================

    def fetch_evento_relations(self, evento_id: int) -> Dict[str, List[Dict[str, Any]]]:
        """Carrega voluntários escalados, crianças na pauta e despesas associadas ao evento."""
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
                cur.execute(
                    sql.SQL("SELECT cpf_pessoa FROM {}.{} WHERE id_evento = %s ORDER BY cpf_pessoa").format(
                        sql.Identifier(self.schema_name),
                        sql.Identifier(esc_tbl),
                    ),
                    (evento_id,),
                )
                result["voluntarios"] = [{"cpf_pessoa": r[0]} for r in cur.fetchall()]

                cur.execute(
                    sql.SQL(
                        "SELECT cpf_pessoa, comportamento FROM {}.{} WHERE id_evento = %s ORDER BY cpf_pessoa"
                    ).format(
                        sql.Identifier(self.schema_name),
                        sql.Identifier(pauta_tbl),
                    ),
                    (evento_id,),
                )
                result["pauta"] = [
                    {"cpf_pessoa": r[0], "comportamento": r[1]} for r in cur.fetchall()
                ]

                cur.execute(
                    sql.SQL(
                        "SELECT id, data, valor, descricao, id_categoriadespesa "
                        "FROM {}.{} WHERE id_evento = %s ORDER BY id"
                    ).format(
                        sql.Identifier(self.schema_name),
                        sql.Identifier(desp_tbl),
                    ),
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
            conn.commit()
        except Exception:
            self._safe_rollback()
        return result

    def save_evento_with_relations(
        self,
        evento_table: str,
        evento_data: Dict[str, Any],
        voluntarios: List[str],
        pauta_rows: List[Dict[str, Any]],
        despesas: List[Dict[str, Any]],
        original_pk: Optional[Dict[str, Any]] = None,
    ) -> int:
        """Salva Evento + EscalacaoEvento + Pauta + Despesas em uma única transação atômica."""
        esc_tbl = self.resolve_table_name("escalacaoevento") or "escalacaoevento"
        pauta_tbl = self.resolve_table_name("pauta") or "pauta"
        desp_tbl = self.resolve_table_name("despesa") or "despesa"

        conn = self._ensure_connected()
        try:
            with conn.cursor() as cur:
                if original_pk is None:
                    cols = list(evento_data.keys())
                    vals = [
                        psycopg2.Binary(v) if isinstance(v, (bytes, bytearray)) else v
                        for v in evento_data.values()
                    ]
                    cur.execute(
                        sql.SQL("INSERT INTO {}.{} ({}) VALUES ({}) RETURNING id").format(
                            sql.Identifier(self.schema_name),
                            sql.Identifier(evento_table),
                            sql.SQL(", ").join(sql.Identifier(c) for c in cols),
                            sql.SQL(", ").join(sql.Placeholder() for _ in cols),
                        ),
                        vals,
                    )
                    evento_id = int(cur.fetchone()[0])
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
                        sql.SQL("UPDATE {}.{} SET {} WHERE {}").format(
                            sql.Identifier(self.schema_name),
                            sql.Identifier(evento_table),
                            sql.SQL(", ").join(set_clauses),
                            sql.SQL(" AND ").join(where_clauses),
                        ),
                        params,
                    )
                    evento_id = int(original_pk["id"])

                # 1. Sincroniza Voluntários Escalados
                cur.execute(
                    sql.SQL("DELETE FROM {}.{} WHERE id_evento = %s").format(
                        sql.Identifier(self.schema_name),
                        sql.Identifier(esc_tbl),
                    ),
                    (evento_id,),
                )
                for cpf_vol in voluntarios:
                    cur.execute(
                        sql.SQL(
                            "INSERT INTO {}.{} (id_evento, cpf_pessoa) VALUES (%s, %s)"
                        ).format(
                            sql.Identifier(self.schema_name),
                            sql.Identifier(esc_tbl),
                        ),
                        (evento_id, cpf_vol),
                    )

                # 2. Sincroniza Crianças na Pauta
                cur.execute(
                    sql.SQL("DELETE FROM {}.{} WHERE id_evento = %s").format(
                        sql.Identifier(self.schema_name),
                        sql.Identifier(pauta_tbl),
                    ),
                    (evento_id,),
                )
                for p in pauta_rows:
                    cur.execute(
                        sql.SQL(
                            "INSERT INTO {}.{} (id_evento, cpf_pessoa, comportamento) "
                            "VALUES (%s, %s, %s)"
                        ).format(
                            sql.Identifier(self.schema_name),
                            sql.Identifier(pauta_tbl),
                        ),
                        (evento_id, p["cpf_pessoa"], p.get("comportamento")),
                    )

                # 3. Sincroniza Despesas do Evento (preserva comprovantes de despesas existentes)
                id_frente = evento_data.get("id_frente")
                cur.execute(
                    sql.SQL("SELECT id FROM {}.{} WHERE id_evento = %s").format(
                        sql.Identifier(self.schema_name),
                        sql.Identifier(desp_tbl),
                    ),
                    (evento_id,),
                )
                existing_desp_ids = {r[0] for r in cur.fetchall()}
                kept_desp_ids = {d["id"] for d in despesas if d.get("id") is not None}

                for remove_id in existing_desp_ids - kept_desp_ids:
                    cur.execute(
                        sql.SQL("DELETE FROM {}.{} WHERE id = %s AND id_evento = %s").format(
                            sql.Identifier(self.schema_name),
                            sql.Identifier(desp_tbl),
                        ),
                        (remove_id, evento_id),
                    )

                for desp in despesas:
                    if desp.get("id") is not None and desp["id"] in existing_desp_ids:
                        cur.execute(
                            sql.SQL(
                                "UPDATE {}.{} SET data = %s, valor = %s, descricao = %s, "
                                "id_categoriadespesa = %s, id_frente = %s WHERE id = %s"
                            ).format(
                                sql.Identifier(self.schema_name),
                                sql.Identifier(desp_tbl),
                            ),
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
                            ).format(
                                sql.Identifier(self.schema_name),
                                sql.Identifier(desp_tbl),
                            ),
                            (
                                desp["data"],
                                desp["valor"],
                                desp.get("descricao"),
                                desp["id_categoriadespesa"],
                                evento_id,
                                id_frente,
                            ),
                        )

            conn.commit()
            return evento_id
        except Exception:
            self._safe_rollback()
            raise
