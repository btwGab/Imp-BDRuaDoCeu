"""Relatórios: editor SQL livre, contadores do menu e consultas salvas.

- executar_sql(): roda o SQL digitado na tela "Relatórios SQL".
- contar_registros(): números mostrados nos cartões do menu principal.
- carregar/salvar_consultas_salvas(): NÃO usam o banco; guardam as consultas
  favoritas num arquivo JSON (saved_queries.json) na pasta do projeto.
"""

import json
import os
import time

from database.conexao_factory import PASTA_PROJETO, conexao_factory

ARQUIVO_CONSULTAS = os.path.join(PASTA_PROJETO, "saved_queries.json")

# Consultas de exemplo gravadas no JSON na primeira vez que o sistema roda
CONSULTAS_INICIAIS = [
    {
        "nome": "Saldo atual de todos os produtos",
        "sql": (
            "SELECT p.id, p.descricao, p.tipo_produto,\n"
            "       COALESCE(p.qtd_estoque, 0) AS base,\n"
            "       COALESCE(d.total_doado, 0) AS doacoes,\n"
            "       COALESCE(r.total_repassado, 0) AS repasses,\n"
            "       (COALESCE(p.qtd_estoque, 0) + COALESCE(d.total_doado, 0) - COALESCE(r.total_repassado, 0)) AS saldo_atual\n"
            "FROM Produto p\n"
            "LEFT JOIN (SELECT id_produto, SUM(qtd) AS total_doado FROM ComposicaoDoacaoProduto GROUP BY id_produto) d ON d.id_produto = p.id\n"
            "LEFT JOIN (SELECT id_produto, SUM(qtd) AS total_repassado FROM ComposicaoRepasse GROUP BY id_produto) r ON r.id_produto = p.id\n"
            "ORDER BY saldo_atual DESC, p.descricao;"
        ),
    },
    {
        "nome": "Fluxo de caixa por frente",
        "sql": (
            "SELECT f.id, f.nome,\n"
            "       COALESCE(ent.total_entrada, 0) AS entradas,\n"
            "       COALESCE(sai.total_saida, 0) AS saidas,\n"
            "       (COALESCE(ent.total_entrada, 0) - COALESCE(sai.total_saida, 0)) AS saldo\n"
            "FROM Frente f\n"
            "LEFT JOIN (\n"
            "    SELECT d.id_frente, SUM(dd.valor) AS total_entrada\n"
            "    FROM Doacao d\n"
            "    JOIN DoacaoDinheiro dd ON dd.id_doacao = d.id\n"
            "    GROUP BY d.id_frente\n"
            ") ent ON ent.id_frente = f.id\n"
            "LEFT JOIN (\n"
            "    SELECT id_frente, SUM(valor) AS total_saida\n"
            "    FROM Despesa\n"
            "    GROUP BY id_frente\n"
            ") sai ON sai.id_frente = f.id\n"
            "ORDER BY saldo DESC;"
        ),
    },
    {
        "nome": "Crianças por idade (menor para maior)",
        "sql": (
            "SELECT p.nome,\n"
            "       f.nome AS frente,\n"
            "       EXTRACT(YEAR FROM AGE(p.data_nascimento))::INT AS idade\n"
            "FROM Crianca c\n"
            "JOIN Pessoa p ON p.cpf = c.cpf_pessoa\n"
            "LEFT JOIN Frente f ON f.id = c.id_frente\n"
            "ORDER BY idade ASC NULLS LAST, p.nome;"
        ),
    },
    {
        "nome": "Líderes agrupados por frente",
        "sql": (
            "SELECT f.nome AS frente,\n"
            "       COUNT(v.cpf_pessoa) AS qtd_lideres,\n"
            "       STRING_AGG(p.nome, ', ' ORDER BY p.nome) AS lideres\n"
            "FROM Frente f\n"
            "LEFT JOIN Voluntario v ON v.id_frente = f.id AND v.lider = TRUE\n"
            "LEFT JOIN Pessoa p ON p.cpf = v.cpf_pessoa\n"
            "GROUP BY f.id, f.nome\n"
            "ORDER BY f.nome;"
        ),
    },
]


def executar_sql(sql_texto):
    """Executa o SQL digitado pelo usuário e devolve (colunas, linhas, ms, resumo).

    Aqui a conexão é aberta e fechada "na mão" (sem o atalho cursor() da
    ConexaoFactory), porque o resultado precisa vir como tuplas comuns:
    uma consulta pode ter duas colunas com o mesmo nome (ex.: p.id e f.id)
    e, num dicionário, uma apagaria a outra.
    """
    query = sql_texto.strip()
    if not query:
        raise ValueError("Digite uma consulta SQL para executar.")

    inicio = time.perf_counter()
    conexao = conexao_factory.conectar()
    try:
        with conexao:  # COMMIT/ROLLBACK automático
            with conexao.cursor() as cursor:
                # Transação somente leitura: o editor serve para consultas.
                # Um DELETE/UPDATE/DROP digitado aqui é recusado pelo banco.
                cursor.execute("SET TRANSACTION READ ONLY;")
                cursor.execute(query)
                duracao_ms = (time.perf_counter() - inicio) * 1000.0

                if cursor.description is None:  # comando sem resultado (ex.: SET)
                    resumo = f"Comando executado com sucesso em {duracao_ms:.0f} ms."
                    return [], [], duracao_ms, resumo

                colunas = [coluna[0] for coluna in cursor.description]
                linhas = cursor.fetchall()
                resumo = f"{len(linhas)} linha(s) retornada(s) em {duracao_ms:.0f} ms."
                return colunas, linhas, duracao_ms, resumo
    finally:
        conexao.close()


def contar_registros():
    """Quantidade de registros de cada tabela principal (cartões do menu)."""
    sql = """
        SELECT
            (SELECT COUNT(*) FROM Crianca)::int AS criancas,
            (SELECT COUNT(*) FROM Voluntario)::int AS voluntarios,
            (SELECT COUNT(*) FROM Doacao)::int AS doacoes,
            (SELECT COUNT(*) FROM Evento)::int AS eventos,
            (SELECT COUNT(*) FROM Despesa)::int AS despesas,
            (SELECT COUNT(*) FROM Frente)::int AS frentes,
            (SELECT COUNT(*) FROM Produto)::int AS produtos,
            (SELECT COUNT(*) FROM Repasse)::int AS repasses;
    """
    with conexao_factory.cursor() as cursor:
        cursor.execute(sql)
        return dict(cursor.fetchone())


def carregar_consultas_salvas():
    """Lê as consultas salvas do JSON (na primeira vez, cria o arquivo com os exemplos)."""
    if not os.path.isfile(ARQUIVO_CONSULTAS):
        salvar_consultas_salvas(CONSULTAS_INICIAIS)
        return list(CONSULTAS_INICIAIS)
    try:
        with open(ARQUIVO_CONSULTAS, "r", encoding="utf-8") as arquivo:
            return json.load(arquivo)
    except (OSError, json.JSONDecodeError):
        return list(CONSULTAS_INICIAIS)


def salvar_consultas_salvas(consultas):
    with open(ARQUIVO_CONSULTAS, "w", encoding="utf-8") as arquivo:
        json.dump(consultas, arquivo, ensure_ascii=False, indent=2)
