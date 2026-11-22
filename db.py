"""
Camada de acesso ao banco PostgreSQL usando psycopg2.
Mantém exatamente a mesma URI de conexão configurada em bd.py.
"""

from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import psycopg2
from psycopg2 import sql

from schema import TableSpec

# Mesmo acesso ao banco mantido conforme especificado em bd.py
SERVICE_URI = (
    "postgres://avnadmin:AVNS_MrED0iYcZYsWfeH2Nxy@"
    "ruadoceu-gabrielpma404-8a21.c.aivencloud.com:13104/defaultdb?sslmode=require"
)


class DatabaseManager:
    def __init__(self, uri: str = SERVICE_URI):
        self.uri = uri
        self._conn = None

    def connect(self):
        if self._conn is not None and self._conn.closed == 0:
            try:
                with self._conn.cursor() as cur:
                    cur.execute("SELECT 1")
                return self._conn
            except psycopg2.Error:
                self.close()

        self._conn = psycopg2.connect(self.uri, connect_timeout=10)
        self._conn.autocommit = False
        return self._conn

    def close(self):
        if self._conn is not None:
            try:
                self._conn.close()
            except Exception:
                pass
            self._conn = None

    def is_connected(self) -> bool:
        if self._conn is None or self._conn.closed != 0:
            return False
        try:
            with self._conn.cursor() as cur:
                cur.execute("SELECT 1")
            return True
        except psycopg2.Error:
            self.close()
            return False

    def _safe_rollback(self):
        if self._conn is not None and self._conn.closed == 0:
            try:
                self._conn.rollback()
            except Exception:
                pass

    def apply_schema_file(self, specs_path: Path) -> None:
        """Executa o SQL de specs.txt (CREATE TABLE IF NOT EXISTS ...)."""
        sql_text = specs_path.read_text(encoding="utf-8")
        conn = self.connect()
        try:
            with conn.cursor() as cur:
                cur.execute(sql_text)
            conn.commit()
        except Exception:
            self._safe_rollback()
            raise

    def fetch_rows(
        self,
        table: TableSpec,
        search_text: str = "",
        search_column: Optional[str] = None,
        limit: Optional[int] = 200,
    ) -> Tuple[List[str], List[Tuple[Any, ...]]]:
        """
        Consulta registros de uma tabela.
        Para colunas BYTEA, retorna apenas o tamanho em bytes na listagem para manter a consulta rápida.
        """
        conn = self.connect()

        select_parts = []
        searchable_cols = []
        for col in table.columns:
            if col.sql_type == "bytea":
                select_parts.append(
                    sql.SQL("octet_length({col}) AS {alias}").format(
                        col=sql.Identifier(col.name),
                        alias=sql.Identifier(col.name),
                    )
                )
            else:
                select_parts.append(sql.Identifier(col.name))
                searchable_cols.append(col.name)

        query = sql.SQL("SELECT {fields} FROM {table}").format(
            fields=sql.SQL(", ").join(select_parts),
            table=sql.Identifier(table.name),
        )

        params: List[Any] = []
        clean_search = search_text.strip()
        if clean_search:
            pattern = f"%{clean_search}%"
            if search_column and search_column in searchable_cols:
                query += sql.SQL(" WHERE CAST({col} AS TEXT) ILIKE %s").format(
                    col=sql.Identifier(search_column)
                )
                params.append(pattern)
            elif searchable_cols:
                conditions = [
                    sql.SQL("CAST({col} AS TEXT) ILIKE %s").format(col=sql.Identifier(c))
                    for c in searchable_cols
                ]
                query += sql.SQL(" WHERE ") + sql.SQL(" OR ").join(conditions)
                params.extend([pattern] * len(searchable_cols))

        if table.pk_columns:
            order_cols = [sql.Identifier(pk.name) for pk in table.pk_columns]
            query += sql.SQL(" ORDER BY ") + sql.SQL(", ").join(order_cols)

        if limit is not None and limit > 0:
            query += sql.SQL(" LIMIT %s")
            params.append(limit)

        try:
            with conn.cursor() as cur:
                cur.execute(query, params)
                rows = cur.fetchall()
                col_names = [desc[0] for desc in cur.description]
            conn.commit()
            return col_names, rows
        except Exception:
            self._safe_rollback()
            raise

    def fetch_single_row(
        self, table: TableSpec, pk_values: Dict[str, Any]
    ) -> Optional[Dict[str, Any]]:
        """Busca uma linha completa (incluindo conteúdo BYTEA) pela chave primária."""
        conn = self.connect()
        where_parts = [
            sql.SQL("{col} = %s").format(col=sql.Identifier(pk_name))
            for pk_name in pk_values
        ]
        query = sql.SQL("SELECT {fields} FROM {table} WHERE {where}").format(
            fields=sql.SQL(", ").join(sql.Identifier(c.name) for c in table.columns),
            table=sql.Identifier(table.name),
            where=sql.SQL(" AND ").join(where_parts),
        )
        try:
            with conn.cursor() as cur:
                cur.execute(query, list(pk_values.values()))
                row = cur.fetchone()
                if row is None:
                    conn.commit()
                    return None
                result = {
                    col.name: (bytes(val) if isinstance(val, memoryview) else val)
                    for col, val in zip(table.columns, row)
                }
            conn.commit()
            return result
        except Exception:
            self._safe_rollback()
            raise

    def fetch_fk_options(self, lookup_sql: str) -> List[Tuple[Any, str]]:
        """Carrega pares (valor, rotulo) para preencher combobox de chave estrangeira."""
        conn = self.connect()
        try:
            with conn.cursor() as cur:
                cur.execute(lookup_sql)
                rows = cur.fetchall()
            conn.commit()
            return [(row[0], str(row[1])) for row in rows]
        except Exception:
            self._safe_rollback()
            raise

    def insert_row(self, table: TableSpec, data: Dict[str, Any]) -> Optional[Tuple[Any, ...]]:
        """Insere um novo registro na tabela e retorna a chave primária inserida."""
        conn = self.connect()

        cols = []
        vals = []
        for col_spec in table.insertable_columns:
            if col_spec.name not in data:
                continue
            val = data[col_spec.name]
            if val is None:
                continue
            cols.append(sql.Identifier(col_spec.name))
            if col_spec.sql_type == "bytea" and isinstance(val, (bytes, bytearray)):
                vals.append(psycopg2.Binary(val))
            else:
                vals.append(val)

        returning_cols = [sql.Identifier(pk.name) for pk in table.pk_columns]

        if cols:
            query = sql.SQL("INSERT INTO {table} ({cols}) VALUES ({placeholders})").format(
                table=sql.Identifier(table.name),
                cols=sql.SQL(", ").join(cols),
                placeholders=sql.SQL(", ").join(sql.Placeholder() for _ in cols),
            )
        else:
            query = sql.SQL("INSERT INTO {table} DEFAULT VALUES").format(
                table=sql.Identifier(table.name)
            )

        if returning_cols:
            query += sql.SQL(" RETURNING ") + sql.SQL(", ").join(returning_cols)

        try:
            with conn.cursor() as cur:
                cur.execute(query, vals)
                inserted_pk = cur.fetchone() if returning_cols else None
            conn.commit()
            return inserted_pk
        except Exception:
            self._safe_rollback()
            raise

    def delete_row(self, table: TableSpec, pk_values: Dict[str, Any]) -> int:
        """Exclui um registro pela chave primária."""
        conn = self.connect()
        where_parts = [
            sql.SQL("{col} = %s").format(col=sql.Identifier(pk_name))
            for pk_name in pk_values
        ]
        query = sql.SQL("DELETE FROM {table} WHERE {where}").format(
            table=sql.Identifier(table.name),
            where=sql.SQL(" AND ").join(where_parts),
        )
        try:
            with conn.cursor() as cur:
                cur.execute(query, list(pk_values.values()))
                deleted = cur.rowcount
            conn.commit()
            return deleted
        except Exception:
            self._safe_rollback()
            raise

    def run_select_query(self, raw_sql: str) -> Tuple[List[str], List[Tuple[Any, ...]]]:
        """Executa uma consulta SELECT personalizada (somente leitura)."""
        stripped = raw_sql.strip().lstrip("(").upper()
        if not (stripped.startswith("SELECT") or stripped.startswith("WITH")):
            raise ValueError("A consulta personalizada aceita apenas comandos SELECT ou WITH.")

        conn = self.connect()
        try:
            with conn.cursor() as cur:
                cur.execute(raw_sql)
                rows = cur.fetchall()
                headers = [desc[0] for desc in cur.description] if cur.description else []
            conn.commit()
            return headers, rows
        except Exception:
            self._safe_rollback()
            raise


def format_pg_error(exc: Exception) -> str:
    """Converte exceções do psycopg2 em mensagens amigáveis em português."""
    if isinstance(exc, psycopg2.OperationalError):
        return (
            "Não foi possível conectar ao banco de dados.\n\n"
            f"Detalhes: {exc}"
        )

    pgcode = getattr(exc, "pgcode", None)
    diag = getattr(exc, "diag", None)
    detail = getattr(diag, "message_detail", None) if diag else None

    if pgcode == "23505":
        return (
            "Registro duplicado: já existe um registro com essa chave primária.\n\n"
            f"Detalhes: {detail or exc}"
        )
    if pgcode == "23503":
        return (
            "Violação de chave estrangeira: verifique se o registro referenciado existe "
            "ou se este registro está sendo usado em outra tabela.\n\n"
            f"Detalhes: {detail or exc}"
        )
    if pgcode == "23502":
        return (
            "Campo obrigatório não preenchido.\n\n"
            f"Detalhes: {detail or exc}"
        )
    if pgcode == "22001":
        return (
            "Um dos textos informados excede o tamanho máximo permitido pela coluna.\n\n"
            f"Detalhes: {detail or exc}"
        )
    if pgcode == "42P01":
        return (
            "A tabela ainda não existe no banco de dados.\n"
            "Use o botão 'Criar/Validar Tabelas (specs.txt)' na barra superior para criá-las.\n\n"
            f"Detalhes: {exc}"
        )
    return str(exc)
