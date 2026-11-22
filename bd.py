"""
Ponto de entrada da interface PyQt5 para consulta e cadastro no banco PostgreSQL (psycopg2).
Mantém o mesmo acesso ao banco (SERVICE_URI) definido originalmente.
"""

from db import SERVICE_URI  # noqa: F401
from app import run_app


if __name__ == "__main__":
    run_app()
