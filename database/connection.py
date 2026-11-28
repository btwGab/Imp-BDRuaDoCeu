"""Conexão com o PostgreSQL (Aiven), gerenciamento de transações e leitura de ENUMs."""

from __future__ import annotations

from contextlib import contextmanager
import os
from typing import Dict, Iterator, List, Optional
from urllib.parse import parse_qs, unquote, urlparse

import psycopg2
from psycopg2.extras import RealDictCursor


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
    """Mantém uma conexão persistente e rápida com o PostgreSQL no Aiven."""

    def __init__(self) -> None:
        self.conn: Optional[psycopg2.extensions.connection] = None
        self.database_url: str = ""
        self.host: str = ""
        self.dbname: str = ""
        self._enums: Dict[str, List[str]] = {}

    @property
    def conectado(self) -> bool:
        return self.conn is not None and self.conn.closed == 0

    def conectar(self, database_url: Optional[str] = None) -> None:
        """Abre a conexão com o Aiven usando autocommit=True para leituras rápidas."""
        self.desconectar()
        url = (database_url or _ler_database_url()).strip()
        if not url:
            raise RuntimeError(
                "DATABASE_URL não encontrada. Verifique o arquivo '.env' na pasta do projeto."
            )

        parsed = urlparse(url)
        query = parse_qs(parsed.query)
        self.database_url = url
        self.host = parsed.hostname or ""
        self.dbname = unquote(parsed.path.lstrip("/")) or "defaultdb"

        self.conn = psycopg2.connect(
            host=self.host,
            port=parsed.port or 5432,
            dbname=self.dbname,
            user=unquote(parsed.username or ""),
            password=unquote(parsed.password or ""),
            sslmode=query.get("sslmode", ["require"])[0],
            connect_timeout=10,
            keepalives=1,
            keepalives_idle=30,
            keepalives_interval=10,
            keepalives_count=5,
        )
        self.conn.autocommit = True
        self.carregar_enums()

    def desconectar(self) -> None:
        if self.conn is not None and self.conn.closed == 0:
            try:
                self.conn.close()
            except Exception:
                pass
        self.conn = None

    def _garantir_conexao(self) -> psycopg2.extensions.connection:
        if self.conn is None or self.conn.closed != 0:
            if self.database_url:
                self.conectar(self.database_url)
            else:
                raise RuntimeError("Não há conexão ativa com o banco de dados.")
        assert self.conn is not None
        return self.conn

    @contextmanager
    def cursor(self, dict_rows: bool = True) -> Iterator[psycopg2.extensions.cursor]:
        """Cursor para leituras rápidas ou comandos únicos (1 viagem de rede)."""
        conn = self._garantir_conexao()
        factory = RealDictCursor if dict_rows else None
        with conn.cursor(cursor_factory=factory) as cur:
            yield cur

    @contextmanager
    def transacao(self, dict_rows: bool = True) -> Iterator[psycopg2.extensions.cursor]:
        """Executa múltiplos comandos SQL em uma única transação atômica (COMMIT ou ROLLBACK)."""
        conn = self._garantir_conexao()
        prev_autocommit = conn.autocommit
        conn.autocommit = False
        factory = RealDictCursor if dict_rows else None
        try:
            with conn.cursor(cursor_factory=factory) as cur:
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
