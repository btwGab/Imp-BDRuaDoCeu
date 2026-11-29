"""Fábrica de conexões com o PostgreSQL (Aiven).

É o equivalente, em Python, à classe ConexaoFactory.java do exemplo do professor
(github.com/victoriocarvalho/programaJavaBD, versão v2-persistenciaBD):

- o endereço do banco fica no arquivo .env, nunca escrito no código;
- cada operação abre uma conexão nova, usa e fecha logo em seguida.

A biblioteca usada para falar com o PostgreSQL é o psycopg2, a indicada no
material da disciplina (no Java o professor usa o driver JDBC).
"""

import os
from contextlib import contextmanager
from urllib.parse import urlparse

import psycopg2
from psycopg2.extras import RealDictCursor

# Pasta raiz do projeto (onde fica o arquivo .env)
PASTA_PROJETO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


class ConexaoFactory:
    def __init__(self):
        self.url = ""
        self.carregar_configuracao()

    def carregar_configuracao(self):
        """Lê (ou relê) a DATABASE_URL. Chamado ao iniciar e ao clicar em "Reconectar"."""
        self.url = self._ler_database_url()

    def conectar(self):
        """Abre e devolve uma conexão NOVA com o banco. Quem chamou deve fechá-la."""
        if not self.url:
            raise RuntimeError(
                "DATABASE_URL não encontrada. Verifique o arquivo '.env' na pasta do projeto."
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

    def _ler_database_url(self):
        """Procura DATABASE_URL nas variáveis de ambiente e, se não achar, no arquivo .env.

        A leitura do .env é feita linha por linha, do mesmo jeito que o
        ConexaoFactory.java do professor: ignora linhas vazias e comentários (#),
        separa CHAVE=VALOR e remove aspas.
        """
        if os.environ.get("DATABASE_URL"):
            return os.environ["DATABASE_URL"].strip()

        caminho = os.path.join(PASTA_PROJETO, ".env")
        if not os.path.isfile(caminho):
            return ""

        with open(caminho, "r", encoding="utf-8") as arquivo:
            for linha in arquivo:
                linha = linha.strip()
                if linha == "" or linha.startswith("#") or "=" not in linha:
                    continue
                chave, valor = linha.split("=", 1)
                if chave.strip() == "DATABASE_URL":
                    return valor.strip().strip('"').strip("'")
        return ""


# Uma única fábrica, compartilhada por todos os arquivos da pasta database/.
# (No exemplo do professor, ela é criada no App.java e passada adiante.)
conexao_factory = ConexaoFactory()
