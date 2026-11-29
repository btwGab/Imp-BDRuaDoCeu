"""Consultas SQL explícitas para Repasses com validação de saldo disponível."""

from typing import Any, Dict, List, Optional

from database.conexao_factory import conexao_factory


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
    with conexao_factory.cursor() as cursor:
        cursor.execute(sql)
        return cursor.fetchall()


def listar_itens_repasse(id_repasse: int) -> List[Dict[str, Any]]:
    sql = """
        SELECT cr.id_produto, p.descricao, cr.qtd
        FROM ComposicaoRepasse cr
        JOIN Produto p ON p.id = cr.id_produto
        WHERE cr.id_repasse = %s
        ORDER BY p.descricao ASC;
    """
    with conexao_factory.cursor() as cursor:
        cursor.execute(sql, (id_repasse,))
        return cursor.fetchall()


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

    with conexao_factory.cursor() as cursor:
        # 1. Verifica saldo atual no banco (excluindo o próprio repasse caso esteja editando)
        cursor.execute(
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
            int(r["id"]): {
                "descricao": r["descricao"],
                "qtd_base": int(r["qtd_base"]),
                "total_doado": int(r["total_doado"]),
                "total_repassado": int(r["total_repassado"]),
                "saldo_disponivel": int(r["saldo_disponivel"]),
            }
            for r in cursor.fetchall()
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
            cursor.execute(
                """
                INSERT INTO Repasse (data, cpf_pessoa)
                VALUES (%s, %s)
                RETURNING id;
                """,
                (dados_repasse["data"], dados_repasse["cpf_pessoa"]),
            )
            repasse_id = int(cursor.fetchone()["id"])
        else:
            cursor.execute(
                """
                UPDATE Repasse
                SET data = %s, cpf_pessoa = %s
                WHERE id = %s;
                """,
                (dados_repasse["data"], dados_repasse["cpf_pessoa"], id_repasse),
            )
            repasse_id = id_repasse
            cursor.execute("DELETE FROM ComposicaoRepasse WHERE id_repasse = %s;", (repasse_id,))

        # 3. Insere ComposicaoRepasse
        for item in itens_produto:
            cursor.execute(
                """
                INSERT INTO ComposicaoRepasse (id_produto, id_repasse, qtd)
                VALUES (%s, %s, %s);
                """,
                (int(item["id_produto"]), repasse_id, int(item["qtd"])),
            )

        return repasse_id


def excluir_repasse(id_repasse: int) -> None:
    """Exclui o Repasse (ON DELETE CASCADE remove ComposicaoRepasse)."""
    with conexao_factory.cursor() as cursor:
        cursor.execute("DELETE FROM Repasse WHERE id = %s;", (id_repasse,))
