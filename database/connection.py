"""Conexão com o PostgreSQL (Aiven) usando pool thread-safe (psycopg2.pool), transações e ENUMs."""

from __future__ import annotations

from contextlib import contextmanager
import os
import threading
from typing import Any, Dict, Iterator, List, Optional
from urllib.parse import parse_qs, unquote, urlparse

import psycopg2
from psycopg2.extras import RealDictCursor
from psycopg2.pool import ThreadedConnectionPool


ENUM_FALLBACK: Dict[str, List[str]] = {
    "tipo_doacao_enum": ["Dinheiro", "Produto"],
    "tipo_produto_enum": ["Alimento", "Vestuario", "Brinquedo", "Limpeza", "Outro"],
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


def formatar_erro_pg(exc: Exception) -> str:
    """Traduz erros do PostgreSQL (psycopg2) para mensagens claras em português."""
    if not isinstance(exc, psycopg2.Error):
        return str(exc)

    pgcode = getattr(exc, "pgcode", None)
    diag = getattr(exc, "diag", None)
    detail = getattr(diag, "message_detail", None) if diag else None
    msg = getattr(diag, "message_primary", None) if diag else str(exc)

    mapa = {
        "23505": "Já existe um registro cadastrado com esta chave única (ex: CPF ou nome duplicado).",
        "23503": "Violação de chave estrangeira (registro referenciado não existe ou está em uso).",
        "23502": "Campo obrigatório não preenchido.",
        "22P02": "Formato de dado inválido.",
        "22001": "Texto maior do que o limite permitido pela coluna.",
        "28P01": "Usuário ou senha do banco inválidos.",
    }

    partes = []
    if pgcode in mapa:
        partes.append(mapa[pgcode])
    if msg:
        partes.append(f"Detalhe: {msg}")
    if detail:
        partes.append(detail)
    return "\n".join(partes) if partes else str(exc)


def _ler_database_url() -> str:
    """Lê a DATABASE_URL das variáveis de ambiente ou do arquivo .env na raiz do projeto."""
    url = os.environ.get("DATABASE_URL") or os.environ.get("AIVEN_DATABASE_URL")
    if url:
        return url.strip()

    raiz = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    env_path = os.path.join(raiz, ".env")
    if os.path.isfile(env_path):
        with open(env_path, "r", encoding="utf-8") as f:
            for linha in f:
                linha = linha.strip()
                if not linha or linha.startswith("#") or "=" not in linha:
                    continue
                chave, valor = linha.split("=", 1)
                if chave.strip() in ("DATABASE_URL", "AIVEN_DATABASE_URL"):
                    return valor.strip().strip('"').strip("'")
    return ""


class DatabaseConnection:
    """Gerencia um pool thread-safe de conexões psycopg2 com o PostgreSQL no Aiven."""

    def __init__(self) -> None:
        self._lock = threading.RLock()
        self._pool: Optional[ThreadedConnectionPool] = None
        self._conn_params: Dict[str, Any] = {}
        self.database_url: str = ""
        self.host: str = ""
        self.dbname: str = ""
        self._enums: Dict[str, List[str]] = {}
        self.ultimo_erro: str = ""

    @property
    def conectado(self) -> bool:
        return self._pool is not None and not self._pool.closed

    def conectar(self, database_url: Optional[str] = None, minconn: int = 1, maxconn: int = 10) -> None:
        """Inicializa o pool de conexões com o Aiven e carrega os ENUMs do banco."""
        with self._lock:
            self.desconectar()
            url = (database_url or _ler_database_url()).strip()
            if not url:
                self.ultimo_erro = (
                    "DATABASE_URL não encontrada. Verifique o arquivo '.env' na pasta do projeto."
                )
                raise RuntimeError(self.ultimo_erro)

            parsed = urlparse(url)
            query = parse_qs(parsed.query)
            self.database_url = url
            self.host = parsed.hostname or ""
            self.dbname = unquote(parsed.path.lstrip("/")) or "defaultdb"
            self._conn_params = {
                "host": self.host,
                "port": parsed.port or 5432,
                "dbname": self.dbname,
                "user": unquote(parsed.username or ""),
                "password": unquote(parsed.password or ""),
                "sslmode": query.get("sslmode", ["require"])[0],
                "connect_timeout": 10,
                "keepalives": 1,
                "keepalives_idle": 30,
                "keepalives_interval": 10,
                "keepalives_count": 5,
            }

            try:
                self._pool = ThreadedConnectionPool(minconn, maxconn, **self._conn_params)
                self.carregar_enums()
                self.ultimo_erro = ""
            except Exception as exc:
                self.ultimo_erro = formatar_erro_pg(exc)
                self.desconectar()
                raise

    def desconectar(self) -> None:
        with self._lock:
            if self._pool is not None and not self._pool.closed:
                try:
                    self._pool.closeall()
                except Exception:
                    pass
            self._pool = None

    def _garantir_pool(self) -> ThreadedConnectionPool:
        with self._lock:
            if self._pool is None or self._pool.closed:
                if self.database_url or _ler_database_url():
                    self.conectar(self.database_url or None)
                else:
                    raise RuntimeError("Não há conexão ativa com o banco de dados.")
            assert self._pool is not None
            return self._pool

    def _obter_conexao(self) -> psycopg2.extensions.connection:
        """Obtém uma conexão viva do pool, descartando conexões encerradas pelo servidor."""
        pool = self._garantir_pool()
        conn = pool.getconn()
        if conn.closed != 0:
            pool.putconn(conn, close=True)
            conn = pool.getconn()
        else:
            # Testa rapidamente se a conexão não foi derrubada por idle timeout
            try:
                conn.autocommit = True
                with conn.cursor() as cur:
                    cur.execute("SELECT 1;")
            except psycopg2.Error:
                pool.putconn(conn, close=True)
                conn = pool.getconn()
        return conn

    def _devolver_conexao(self, conn: psycopg2.extensions.connection, descartar: bool = False) -> None:
        pool = self._pool
        if pool is None or pool.closed:
            try:
                if conn.closed == 0:
                    conn.close()
            except Exception:
                pass
            return
        try:
            pool.putconn(conn, close=descartar or conn.closed != 0)
        except Exception:
            try:
                if conn.closed == 0:
                    conn.close()
            except Exception:
                pass

    @contextmanager
    def cursor(self, dict_rows: bool = True) -> Iterator[psycopg2.extensions.cursor]:
        """Cursor para leituras rápidas ou comandos únicos (1 viagem de rede)."""
        conn = self._obter_conexao()
        descartar = False
        try:
            conn.autocommit = True
            factory = RealDictCursor if dict_rows else None
            with conn.cursor(cursor_factory=factory) as cur:
                yield cur
        except (psycopg2.InterfaceError, psycopg2.OperationalError):
            descartar = True
            raise
        finally:
            self._devolver_conexao(conn, descartar=descartar)

    @contextmanager
    def transacao(self, dict_rows: bool = True) -> Iterator[psycopg2.extensions.cursor]:
        """Executa múltiplos comandos SQL em uma única transação atômica (COMMIT ou ROLLBACK)."""
        conn = self._obter_conexao()
        descartar = False
        try:
            conn.autocommit = False
            factory = RealDictCursor if dict_rows else None
            with conn.cursor(cursor_factory=factory) as cur:
                yield cur
            conn.commit()
        except Exception as exc:
            if isinstance(exc, (psycopg2.InterfaceError, psycopg2.OperationalError)):
                descartar = True
            if conn.closed == 0:
                try:
                    conn.rollback()
                except Exception:
                    descartar = True
            raise
        finally:
            if not descartar and conn.closed == 0:
                try:
                    conn.autocommit = True
                except Exception:
                    descartar = True
            self._devolver_conexao(conn, descartar=descartar)

    def carregar_enums(self) -> Dict[str, List[str]]:
        """Consulta o catálogo pg_enum para descobrir exatamente os valores de cada ENUM no banco."""
        sql = """
            SELECT t.typname, e.enumlabel
            FROM pg_type t
            JOIN pg_enum e ON t.oid = e.enumtypid
            JOIN pg_namespace n ON n.oid = t.typnamespace
            WHERE n.nspname = 'public'
            ORDER BY t.typname, e.enumsortorder;
        """
        enums: Dict[str, List[str]] = {}
        with self.cursor(dict_rows=False) as cur:
            cur.execute(sql)
            for typname, label in cur.fetchall():
                enums.setdefault(typname, []).append(label)
        self._enums = enums
        return enums

    def valores_enum(self, nome_enum: str) -> List[str]:
        """Retorna a lista de opções válidas de um ENUM do PostgreSQL."""
        if nome_enum in self._enums:
            return list(self._enums[nome_enum])
        return list(ENUM_FALLBACK.get(nome_enum, []))

    def valor_enum_outro_produto(self) -> str:
        """Detecta automaticamente se o ENUM no banco usa 'Outro' ou 'Outros'."""
        for v in self.valores_enum("tipo_produto_enum"):
            if v.lower() in ("outro", "outros"):
                return v
        return "Outro"


# Instância compartilhada usada pelos repositórios do sistema
db = DatabaseConnection()
