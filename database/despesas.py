"""Consultas SQL explícitas para Despesas."""

from __future__ import annotations

from typing import Any, Dict, List, Optional

import psycopg2

from database.connection import db


def listar_despesas() -> List[Dict[str, Any]]:
    sql = """
        SELECT
            d.id,
            d.data,
            d.valor,
            d.descricao,
            COALESCE(octet_length(d.comprovante), 0) AS tamanho_comprovante,
            d.id_categoriadespesa,
            c.categoria AS nome_categoria,
            d.id_evento,
            e.nome AS nome_evento,
            d.id_frente,
            f.nome AS nome_frente
        FROM Despesa d
        LEFT JOIN CategoriaDespesa c ON c.id = d.id_categoriadespesa
        LEFT JOIN Evento e ON e.id = d.id_evento
        LEFT JOIN Frente f ON f.id = d.id_frente
        ORDER BY d.data DESC, d.id DESC;
    """
    with db.cursor() as cur:
        cur.execute(sql)
        return [dict(r) for r in cur.fetchall()]


def buscar_comprovante_despesa(id_despesa: int) -> Optional[bytes]:
    sql = "SELECT comprovante FROM Despesa WHERE id = %s;"
    with db.cursor(dict_rows=False) as cur:
        cur.execute(sql, (id_despesa,))
        row = cur.fetchone()
        if not row or row[0] is None:
            return None
        return bytes(row[0]) if isinstance(row[0], memoryview) else row[0]


def salvar_despesa(dados: Dict[str, Any], id_despesa: Optional[int] = None) -> int:
    comp = dados.get("comprovante")
    comp_param = psycopg2.Binary(comp) if isinstance(comp, (bytes, bytearray)) else None
    alterar_comp = dados.get("alterar_comprovante", True)

    with db.cursor(dict_rows=False) as cur:
        if id_despesa is None:
            cur.execute(
                """
                INSERT INTO Despesa (
                    data, valor, comprovante, descricao,
                    id_categoriadespesa, id_evento, id_frente
                )
                VALUES (%s, %s, %s, %s, %s, %s, %s)
                RETURNING id;
                """,
                (
                    dados["data"],
                    dados["valor"],
                    comp_param,
                    dados.get("descricao"),
                    dados["id_categoriadespesa"],
                    dados.get("id_evento"),
                    dados["id_frente"],
                ),
            )
            return int(cur.fetchone()[0])

        if alterar_comp:
            cur.execute(
                """
                UPDATE Despesa
                SET data = %s, valor = %s, comprovante = %s, descricao = %s,
                    id_categoriadespesa = %s, id_evento = %s, id_frente = %s
                WHERE id = %s;
                """,
                (
                    dados["data"],
                    dados["valor"],
                    comp_param,
                    dados.get("descricao"),
                    dados["id_categoriadespesa"],
                    dados.get("id_evento"),
                    dados["id_frente"],
                    id_despesa,
                ),
            )
        else:
            cur.execute(
                """
                UPDATE Despesa
                SET data = %s, valor = %s, descricao = %s,
                    id_categoriadespesa = %s, id_evento = %s, id_frente = %s
                WHERE id = %s;
                """,
                (
                    dados["data"],
                    dados["valor"],
                    dados.get("descricao"),
                    dados["id_categoriadespesa"],
                    dados.get("id_evento"),
                    dados["id_frente"],
                    id_despesa,
                ),
            )
        return id_despesa


def excluir_despesa(id_despesa: int) -> None:
    with db.cursor(dict_rows=False) as cur:
        cur.execute("DELETE FROM Despesa WHERE id = %s;", (id_despesa,))
