"""Consultas SQL explícitas para Eventos, Escalação de Voluntários, Pauta e Despesas do Evento."""

from __future__ import annotations

from typing import Any, Dict, List, Optional

from database.connection import db


def listar_eventos() -> List[Dict[str, Any]]:
    sql = """
        SELECT
            e.id,
            e.nome,
            e.data_hora,
            e.especial,
            e.programacao,
            e.id_imagem,
            e.id_frente,
            f.nome AS nome_frente,
            e.cidade,
            e.estado,
            e.bairro,
            e.rua,
            e.numero,
            (SELECT COUNT(*) FROM EscalacaoEvento ee WHERE ee.id_evento = e.id)::int AS total_voluntarios,
            (SELECT COUNT(*) FROM Pauta pt WHERE pt.id_evento = e.id)::int AS total_criancas,
            (SELECT COUNT(*) FROM Despesa dp WHERE dp.id_evento = e.id)::int AS total_despesas
        FROM Evento e
        LEFT JOIN Frente f ON f.id = e.id_frente
        ORDER BY e.data_hora DESC NULLS LAST, e.id DESC;
    """
    with db.cursor() as cur:
        cur.execute(sql)
        return [dict(r) for r in cur.fetchall()]


def carregar_relacoes_evento(id_evento: int) -> Dict[str, List[Dict[str, Any]]]:
    """Carrega voluntários escalados, crianças na pauta e despesas vinculadas ao evento."""
    with db.cursor() as cur:
        cur.execute(
            "SELECT cpf_pessoa FROM EscalacaoEvento WHERE id_evento = %s ORDER BY cpf_pessoa;",
            (id_evento,),
        )
        voluntarios = [dict(r) for r in cur.fetchall()]

        cur.execute(
            "SELECT cpf_pessoa, comportamento FROM Pauta WHERE id_evento = %s ORDER BY cpf_pessoa;",
            (id_evento,),
        )
        pauta = [dict(r) for r in cur.fetchall()]

        cur.execute(
            """
            SELECT id, data, valor, descricao, id_categoriadespesa
            FROM Despesa
            WHERE id_evento = %s
            ORDER BY id ASC;
            """,
            (id_evento,),
        )
        despesas = [dict(r) for r in cur.fetchall()]

    return {"voluntarios": voluntarios, "pauta": pauta, "despesas": despesas}


def salvar_evento(
    dados_evento: Dict[str, Any],
    voluntarios_cpfs: List[str],
    pauta_itens: List[Dict[str, Any]],
    despesas_itens: List[Dict[str, Any]],
    id_evento: Optional[int] = None,
) -> int:
    """Salva Evento + EscalacaoEvento + Pauta + Despesas vinculadas em 1 transação."""
    with db.transacao(dict_rows=False) as cur:
        if id_evento is None:
            cur.execute(
                """
                INSERT INTO Evento (
                    data_hora, nome, especial, programacao, id_imagem,
                    id_frente, cidade, estado, bairro, rua, numero
                )
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                RETURNING id;
                """,
                (
                    dados_evento.get("data_hora"),
                    dados_evento["nome"],
                    bool(dados_evento.get("especial", False)),
                    dados_evento.get("programacao"),
                    dados_evento.get("id_imagem"),
                    dados_evento["id_frente"],
                    dados_evento.get("cidade"),
                    dados_evento.get("estado"),
                    dados_evento.get("bairro"),
                    dados_evento.get("rua"),
                    dados_evento.get("numero"),
                ),
            )
            evento_id = int(cur.fetchone()[0])
        else:
            cur.execute(
                """
                UPDATE Evento
                SET data_hora = %s, nome = %s, especial = %s, programacao = %s,
                    id_imagem = %s, id_frente = %s, cidade = %s, estado = %s,
                    bairro = %s, rua = %s, numero = %s
                WHERE id = %s;
                """,
                (
                    dados_evento.get("data_hora"),
                    dados_evento["nome"],
                    bool(dados_evento.get("especial", False)),
                    dados_evento.get("programacao"),
                    dados_evento.get("id_imagem"),
                    dados_evento["id_frente"],
                    dados_evento.get("cidade"),
                    dados_evento.get("estado"),
                    dados_evento.get("bairro"),
                    dados_evento.get("rua"),
                    dados_evento.get("numero"),
                    id_evento,
                ),
            )
            evento_id = id_evento
            cur.execute("DELETE FROM EscalacaoEvento WHERE id_evento = %s;", (evento_id,))
            cur.execute("DELETE FROM Pauta WHERE id_evento = %s;", (evento_id,))

        for cpf_vol in voluntarios_cpfs:
            cur.execute(
                "INSERT INTO EscalacaoEvento (id_evento, cpf_pessoa) VALUES (%s, %s);",
                (evento_id, cpf_vol),
            )

        for item in pauta_itens:
            cur.execute(
                "INSERT INTO Pauta (id_evento, cpf_pessoa, comportamento) VALUES (%s, %s, %s);",
                (evento_id, item["cpf_pessoa"], item.get("comportamento")),
            )

        # Despesas vinculadas ao evento (preserva comprovantes de despesas já existentes)
        id_frente = dados_evento["id_frente"]
        existentes = set()
        if id_evento is not None:
            cur.execute("SELECT id FROM Despesa WHERE id_evento = %s;", (evento_id,))
            existentes = {r[0] for r in cur.fetchall()}
            mantidas = {d["id"] for d in despesas_itens if d.get("id") is not None}
            removidas = list(existentes - mantidas)
            if removidas:
                cur.execute(
                    "DELETE FROM Despesa WHERE id = ANY(%s) AND id_evento = %s;",
                    (removidas, evento_id),
                )

        for desp in despesas_itens:
            if desp.get("id") is not None and desp["id"] in existentes:
                cur.execute(
                    """
                    UPDATE Despesa
                    SET data = %s, valor = %s, descricao = %s,
                        id_categoriadespesa = %s, id_frente = %s
                    WHERE id = %s;
                    """,
                    (
                        desp["data"],
                        desp["valor"],
                        desp.get("descricao"),
                        desp["id_categoriadespesa"],
                        id_frente,
                        desp["id"],
                    ),
                )
            else:
                cur.execute(
                    """
                    INSERT INTO Despesa (
                        data, valor, descricao, id_categoriadespesa, id_evento, id_frente
                    )
                    VALUES (%s, %s, %s, %s, %s, %s);
                    """,
                    (
                        desp["data"],
                        desp["valor"],
                        desp.get("descricao"),
                        desp["id_categoriadespesa"],
                        evento_id,
                        id_frente,
                    ),
                )

        return evento_id


def excluir_evento(id_evento: int) -> None:
    """Exclui o Evento (ON DELETE CASCADE remove Pauta e EscalacaoEvento; Despesa fica SET NULL)."""
    with db.cursor(dict_rows=False) as cur:
        cur.execute("DELETE FROM Evento WHERE id = %s;", (id_evento,))
