import os
from contextlib import contextmanager
from urllib.parse import urlparse

import psycopg2
from psycopg2.extras import RealDictCursor

PASTA_PROJETO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


class ConexaoFactory:
    def __init__(self):
        self.url = ""

    @property
    def configurada(self):
        """Indica se o usuário já informou uma URL de conexão nesta sessão."""
        return bool(self.url)

    def definir_url(self, nova_url):
        """Valida a URL informada pelo usuário, testa a conexão e guarda apenas em memória."""
        url_limpa = (nova_url or "").strip().strip('"').strip("'")
        if not url_limpa:
            raise ValueError("Informe a URL completa de conexão do PostgreSQL (Aiven).")

        parsed = urlparse(url_limpa)
        if parsed.scheme not in ("postgres", "postgresql") or not parsed.hostname:
            raise ValueError(
                "URL inválida. Use o formato completo do Aiven, por exemplo:\n"
                "postgres://usuario:senha@host.aivencloud.com:porta/defaultdb?sslmode=require"
            )

        conexao = psycopg2.connect(url_limpa, connect_timeout=10)
        conexao.close()
        self.url = url_limpa

    def limpar_url(self):
        """Remove a URL da memória (desconecta a sessão atual)."""
        self.url = ""

    def conectar(self):
        """Abre e devolve uma conexão NOVA com o banco. Quem chamou deve fechá-la."""
        if not self.url:
            raise RuntimeError(
                "Nenhuma URL de banco configurada. Informe a Service URI do Aiven para conectar."
            )

        return psycopg2.connect(self.url, connect_timeout=10)

    @contextmanager
    def cursor(self):
        """Abre conexão + cursor, entrega o cursor para quem chamou e, no fim, fecha.

        Uso nos arquivos de SQL:
            with conexao_factory.cursor() as cursor:
                cursor.execute("SELECT ...", (parametro,))"""
        conexao = self.conectar()
        try:
            with conexao: 
                with conexao.cursor(cursor_factory=RealDictCursor) as cursor:
                    yield cursor
        finally:
            conexao.close()  

    def testar_conexao(self):
        """Tenta abrir uma conexão. Se não conseguir, a exceção sobe para quem chamou."""
        conexao = self.conectar()
        conexao.close()

    @property
    def host(self):
        return urlparse(self.url).hostname or ""

    @property
    def dbname(self):
        return urlparse(self.url).path.lstrip("/")


conexao_factory = ConexaoFactory()
