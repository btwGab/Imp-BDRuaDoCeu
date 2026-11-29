"""Camada de persistência: a conexão com o banco (ConexaoFactory) e um arquivo de SQL por assunto.

Só os arquivos desta pasta escrevem SQL. O resto do sistema (web/routes.py)
apenas chama as funções daqui, por exemplo frentes.listar_frentes().
"""
