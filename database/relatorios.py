"""Execução livre de consultas SQL e persistência de consultas salvas em JSON."""

from __future__ import annotations

import json
import os
import time
from typing import Any, Dict, List, Tuple

from database.connection import db


_RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SAVED_QUERIES_PATH = os.path.join(_RAIZ, "saved_queries.json")

CONSULTAS_INICIAIS: List[Dict[str, str]] = [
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


def executar_sql(sql_texto: str) -> Tuple[List[str], List[Tuple[Any, ...]], float, str]:
    """Executa uma consulta SQL informada pelo usuário e retorna (colunas, linhas, ms, resumo)."""
    query = sql_texto.strip()
    if not query:
        raise ValueError("Digite uma consulta SQL para executar.")

    inicio = time.perf_counter()
    with db.transacao(dict_rows=False) as cur:
        cur.execute(query)
        duracao_ms = (time.perf_counter() - inicio) * 1000.0
        if cur.description is not None:
            colunas = [desc[0] for desc in cur.description]
            linhas = [
                tuple(bytes(v) if isinstance(v, memoryview) else v for v in row)
                for row in cur.fetchall()
            ]
            resumo = f"{len(linhas)} linha(s) retornada(s) em {duracao_ms:.0f} ms."
            return colunas, linhas, duracao_ms, resumo

        afetadas = cur.rowcount if cur.rowcount >= 0 else 0
        resumo = f"Comando executado com sucesso ({afetadas} linha(s) afetada(s)) em {duracao_ms:.0f} ms."
        return [], [], duracao_ms, resumo


def carregar_consultas_salvas() -> List[Dict[str, str]]:
    """Lê as consultas salvas do arquivo JSON local (cria exemplos iniciais na primeira vez)."""
    if not os.path.isfile(SAVED_QUERIES_PATH):
        salvar_consultas_salvas(CONSULTAS_INICIAIS)
        return list(CONSULTAS_INICIAIS)
    try:
        with open(SAVED_QUERIES_PATH, "r", encoding="utf-8") as f:
            data = json.load(f)
            if isinstance(data, list):
                return [
                    {"nome": str(item.get("nome", "")), "sql": str(item.get("sql", ""))}
                    for item in data
                    if isinstance(item, dict)
                ]
    except (OSError, json.JSONDecodeError):
        pass
    return list(CONSULTAS_INICIAIS)


def salvar_consultas_salvas(consultas: List[Dict[str, str]]) -> None:
    with open(SAVED_QUERIES_PATH, "w", encoding="utf-8") as f:
        json.dump(consultas, f, ensure_ascii=False, indent=2)
