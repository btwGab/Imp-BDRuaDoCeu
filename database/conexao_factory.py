"""Fábrica de conexões com o PostgreSQL (Aiven).

É o equivalente, em Python, à classe ConexaoFactory.java do exemplo do professor
(github.com/victoriocarvalho/programaJavaBD, versão v2-persistenciaBD):

- nenhuma credencial fica salva no código ou em arquivo no repositório;
- o usuário informa a URL completa do banco (Service URI do Aiven) na tela inicial
  e ela permanece apenas na memória enquanto o servidor estiver rodando;
- cada operação abre uma conexão nova, usa e fecha logo em seguida.

A biblioteca usada para falar com o PostgreSQL é o psycopg2, a indicada no
material da disciplina (no Java o professor usa o driver JDBC).
"""

import os
from contextlib import contextmanager
from urllib.parse import urlparse

import psycopg2
from psycopg2.extras import RealDictCursor

# Pasta raiz do projeto (resolvida dinamicamente a partir deste arquivo)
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

        # Testa antes de salvar em memória para garantir que a URL funciona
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
        # Equivale a DriverManager.getConnection(...) no Java.
        # A URL do Aiven já traz usuário, senha, servidor, porta, banco e sslmode=require.
        return psycopg2.connect(self.url, connect_timeout=10)

    @contextmanager
    def cursor(self):
        """Abre conexão + cursor, entrega o cursor para quem chamou e, no fim, fecha tudo.

        Uso nos arquivos de SQL (frentes.py, criancas.py...):
            with conexao_factory.cursor() as cursor:
                cursor.execute("SELECT ...", (parametro,))

        Tudo que for executado dentro do mesmo "with" é UMA transação:
        - se o bloco terminar sem erro, é feito COMMIT (as mudanças são gravadas);
        - se acontecer qualquer erro, é feito ROLLBACK (nada é gravado).

        É o mesmo papel do try-with-resources + commit/rollback do Java.
        """
        conexao = self.conectar()
        try:
            with conexao:  # no psycopg2, "with conexao" faz COMMIT ou ROLLBACK, mas NÃO fecha
                # RealDictCursor: cada linha do resultado vem como dicionário
                # (ex.: linha["nome"]) em vez de tupla (linha[0]).
                with conexao.cursor(cursor_factory=RealDictCursor) as cursor:
                    yield cursor
        finally:
            conexao.close()  # por isso o fechamento é feito aqui, sempre, mesmo com erro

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


# Uma única fábrica, compartilhada por todos os arquivos da pasta database/.
# (No exemplo do professor, ela é criada no App.java e passada adiante.)
conexao_factory = ConexaoFactory()
