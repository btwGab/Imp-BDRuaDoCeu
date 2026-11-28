"""Consultas SQL explícitas para Repasses com validação de saldo disponível."""

from __future__ import annotations

from typing import Any, Dict, List, Optional

from database.connection import db


def listar_repasses() -> List[Dict[str, Any]]:
    sql = """
        SELECT
            r.id,
            r.data,
            r.cpf_pessoa,
            p.nome AS nome_crianca,
            f.nome AS nome_frente,
            COUNT(cr.id_produto)::int AS qtd_itens,
            COALESCE(SUM(cr.qtd), 0)::int AS total_unidades
        FROM Repasse r
        LEFT JOIN Crianca c ON c.cpf_pessoa = r.cpf_pessoa
        LEFT JOIN Pessoa p ON p.cpf = c.cpf_pessoa
        LEFT JOIN Frente f ON f.id = c.id_frente
        LEFT JOIN ComposicaoRepasse cr ON cr.id_repasse = r.id
        GROUP BY r.id, p.nome, f.nome
        ORDER BY r.data DESC, r.id DESC;
    """
    with db.cursor() as cur:
        cur.execute(sql)
        return [dict(r) for r in cur.fetchall()]


def listar_itens_repasse(id_repasse: int) -> List[Dict[str, Any]]:
    sql = """
        SELECT cr.id_produto, p.descricao, cr.qtd
        FROM ComposicaoRepasse cr
        JOIN Produto p ON p.id = cr.id_produto
        WHERE cr.id_repasse = %s
        ORDER BY p.descricao ASC;
    """
    with db.cursor() as cur:
        cur.execute(sql, (id_repasse,))
        return [dict(r) for r in cur.fetchall()]


def salvar_repasse(
    dados_repasse: Dict[str, Any],
    itens_produto: List[Dict[str, Any]],
    id_repasse: Optional[int] = None,
) -> int:
    """Salva Repasse + ComposicaoRepasse validando o saldo dentro da transação:
    saldo = COALESCE(Produto.qtd_estoque, 0) + SUM(Doações) - SUM(Repasses anteriores).
    """
    if not itens_produto:
        raise ValueError("Adicione pelo menos 1 produto ao repasse.")

    ids_produtos = [int(i["id_produto"]) for i in itens_produto]

    with db.transacao(dict_rows=False) as cur:
        # 1. Verifica saldo atual no banco (excluindo o próprio repasse caso esteja editando)
        cur.execute(
            """
            SELECT
                p.id,
                p.descricao,
                COALESCE(p.qtd_estoque, 0)::int AS qtd_base,
                COALESCE(d.total_doado, 0)::int AS total_doado,
                COALESCE(r.total_repassado, 0)::int AS total_repassado,
                (
                    COALESCE(p.qtd_estoque, 0)
                    + COALESCE(d.total_doado, 0)
                    - COALESCE(r.total_repassado, 0)
                )::int AS saldo_disponivel
            FROM Produto p
            LEFT JOIN (
                SELECT id_produto, SUM(qtd) AS total_doado
                FROM ComposicaoDoacaoProduto
                WHERE id_produto = ANY(%s)
                GROUP BY id_produto
            ) d ON d.id_produto = p.id
            LEFT JOIN (
                SELECT id_produto, SUM(qtd) AS total_repassado
                FROM ComposicaoRepasse
                WHERE id_produto = ANY(%s)
                  AND (%s::int IS NULL OR id_repasse <> %s::int)
                GROUP BY id_produto
            ) r ON r.id_produto = p.id
            WHERE p.id = ANY(%s);
            """,
            (ids_produtos, ids_produtos, id_repasse, id_repasse, ids_produtos),
        )
        saldos = {
            int(r[0]): {
                "descricao": r[1],
                "qtd_base": int(r[2]),
                "total_doado": int(r[3]),
                "total_repassado": int(r[4]),
                "saldo_disponivel": int(r[5]),
            }
            for r in cur.fetchall()
        }

        for item in itens_produto:
            pid = int(item["id_produto"])
            qtd = int(item["qtd"])
            info = saldos.get(pid)
            if info is None:
                raise ValueError(f"Produto #{pid} não encontrado.")
            if qtd <= 0:
                raise ValueError("A quantidade repassada deve ser maior que zero.")
            if qtd > info["saldo_disponivel"]:
                raise ValueError(
                    f"Saldo insuficiente para '{info['descricao']}':\n"
                    f"Solicitado: {qtd} · Disponível: {max(0, info['saldo_disponivel'])}\n"
                    f"(Base: {info['qtd_base']} + Doações: {info['total_doado']} "
                    f"- Repasses: {info['total_repassado']})"
                )

        # 2. Insere ou atualiza Repasse
        if id_repasse is None:
            cur.execute(
                """
                INSERT INTO Repasse (data, cpf_pessoa)
                VALUES (%s, %s)
                RETURNING id;
                """,
                (dados_repasse["data"], dados_repasse["cpf_pessoa"]),
            )
            repasse_id = int(cur.fetchone()[0])
        else:
            cur.execute(
                """
                UPDATE Repasse
                SET data = %s, cpf_pessoa = %s
                WHERE id = %s;
                """,
                (dados_repasse["data"], dados_repasse["cpf_pessoa"], id_repasse),
            )
            repasse_id = id_repasse
            cur.execute("DELETE FROM ComposicaoRepasse WHERE id_repasse = %s;", (repasse_id,))

        # 3. Insere ComposicaoRepasse
        for item in itens_produto:
            cur.execute(
                """
                INSERT INTO ComposicaoRepasse (id_produto, id_repasse, qtd)
                VALUES (%s, %s, %s);
                """,
                (int(item["id_produto"]), repasse_id, int(item["qtd"])),
            )

        return repasse_id


def excluir_repasse(id_repasse: int) -> None:
    """Exclui o Repasse (ON DELETE CASCADE remove ComposicaoRepasse)."""
    with db.cursor(dict_rows=False) as cur:
        cur.execute("DELETE FROM Repasse WHERE id = %s;", (id_repasse,))
