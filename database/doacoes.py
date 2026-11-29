"""Consultas SQL explícitas para Doações (Dinheiro ou Produto + Composição)."""

from typing import Any, Dict, List, Optional

from database.conexao_factory import conexao_factory


def listar_doacoes() -> List[Dict[str, Any]]:
    sql = """
        SELECT
            d.id,
            d.data,
            d.tipo_doacao,
            d.id_frente,
            f.nome AS nome_frente,
            dd.valor AS valor_dinheiro,
            COUNT(cdp.id_produto)::int AS qtd_itens,
            COALESCE(SUM(cdp.qtd), 0)::int AS total_unidades
        FROM Doacao d
        LEFT JOIN Frente f ON f.id = d.id_frente
        LEFT JOIN DoacaoDinheiro dd ON dd.id_doacao = d.id
        LEFT JOIN ComposicaoDoacaoProduto cdp ON cdp.id_doacao = d.id
        GROUP BY d.id, f.nome, dd.valor
        ORDER BY d.data DESC, d.id DESC;
    """
    with conexao_factory.cursor() as cursor:
        cursor.execute(sql)
        return cursor.fetchall()


def listar_itens_doacao(id_doacao: int) -> List[Dict[str, Any]]:
    sql = """
        SELECT
            cdp.id_produto,
            p.descricao,
            cdp.qtd
        FROM ComposicaoDoacaoProduto cdp
        JOIN Produto p ON p.id = cdp.id_produto
        WHERE cdp.id_doacao = %s
        ORDER BY p.descricao ASC;
    """
    with conexao_factory.cursor() as cursor:
        cursor.execute(sql, (id_doacao,))
        return cursor.fetchall()


def salvar_doacao(
    dados_doacao: Dict[str, Any],
    valor_dinheiro: Any = None,
    itens_produto: Optional[List[Dict[str, Any]]] = None,
    id_doacao: Optional[int] = None,
) -> int:
    """Salva Doacao + (DoacaoDinheiro OU DoacaoProduto + ComposicaoDoacaoProduto) em 1 transação."""
    tipo = str(dados_doacao["tipo_doacao"])
    itens = itens_produto or []

    if tipo == "Dinheiro" and valor_dinheiro is None:
        raise ValueError("Informe o valor da doação em dinheiro.")
    if tipo == "Produto" and not itens:
        raise ValueError("Informe pelo menos 1 produto para a doação.")

    with conexao_factory.cursor() as cursor:
        if id_doacao is None:
            cursor.execute(
                """
                INSERT INTO Doacao (data, tipo_doacao, id_frente)
                VALUES (%s, %s, %s)
                RETURNING id;
                """,
                (dados_doacao["data"], tipo, dados_doacao["id_frente"]),
            )
            doacao_id = int(cursor.fetchone()["id"])
        else:
            cursor.execute(
                """
                UPDATE Doacao
                SET data = %s, tipo_doacao = %s, id_frente = %s
                WHERE id = %s;
                """,
                (dados_doacao["data"], tipo, dados_doacao["id_frente"], id_doacao),
            )
            doacao_id = id_doacao

        if tipo == "Dinheiro":
            cursor.execute("DELETE FROM DoacaoProduto WHERE id_doacao = %s;", (doacao_id,))
            cursor.execute(
                """
                INSERT INTO DoacaoDinheiro (id_doacao, valor)
                VALUES (%s, %s)
                ON CONFLICT (id_doacao) DO UPDATE SET valor = EXCLUDED.valor;
                """,
                (doacao_id, valor_dinheiro),
            )
        else:
            cursor.execute("DELETE FROM DoacaoDinheiro WHERE id_doacao = %s;", (doacao_id,))
            cursor.execute(
                """
                INSERT INTO DoacaoProduto (id_doacao)
                VALUES (%s)
                ON CONFLICT (id_doacao) DO NOTHING;
                """,
                (doacao_id,),
            )
            cursor.execute("DELETE FROM ComposicaoDoacaoProduto WHERE id_doacao = %s;", (doacao_id,))
            for item in itens:
                cursor.execute(
                    """
                    INSERT INTO ComposicaoDoacaoProduto (id_produto, id_doacao, qtd)
                    VALUES (%s, %s, %s);
                    """,
                    (int(item["id_produto"]), doacao_id, int(item["qtd"])),
                )

        return doacao_id


def excluir_doacao(id_doacao: int) -> None:
    """Exclui a Doacao (ON DELETE CASCADE remove DoacaoDinheiro, DoacaoProduto e Composição)."""
    with conexao_factory.cursor() as cursor:
        cursor.execute("DELETE FROM Doacao WHERE id = %s;", (id_doacao,))
