"""Tradução dos erros do PostgreSQL para mensagens em português.

Quando o banco recusa um comando, o psycopg2 lança uma exceção com um código
de erro padrão do PostgreSQL (pgcode). Aqui transformamos os códigos mais
comuns em mensagens que o usuário da tela consiga entender.
"""

import psycopg2

MENSAGENS = {
    "23505": "Já existe um registro cadastrado com esta chave única (ex: CPF ou nome duplicado).",
    "23503": "Violação de chave estrangeira (registro referenciado não existe ou está em uso).",
    "23502": "Campo obrigatório não preenchido.",
    "22P02": "Formato de dado inválido.",
    "22001": "Texto maior do que o limite permitido pela coluna.",
    "25006": "O editor de relatórios só executa consultas (SELECT); ele não altera dados.",
    "28P01": "Usuário ou senha do banco inválidos.",
}


def formatar_erro_pg(exc):
    # Erros que não vieram do banco (ex.: validação "Informe o nome") passam direto
    if not isinstance(exc, psycopg2.Error):
        return str(exc)

    partes = []
    if exc.pgcode in MENSAGENS:
        partes.append(MENSAGENS[exc.pgcode])

    if exc.diag.message_primary:
        partes.append(f"Detalhe: {exc.diag.message_primary}")
    if exc.diag.message_detail:
        partes.append(exc.diag.message_detail)

    return "\n".join(partes) if partes else str(exc)
