"""Consultas SQL explícitas para Produtos e especializações (Alimento, Vestuario, Brinquedo, Limpeza)."""

from typing import Any, Dict, List, Optional

from database.conexao_factory import conexao_factory


def listar_produtos_com_saldo(exclude_repasse_id: Optional[int] = None) -> List[Dict[str, Any]]:
    """Lista todos os produtos com detalhes específicos e saldo disponível:
    saldo = COALESCE(qtd_estoque, 0) + SUM(doações) - SUM(repasses).
    """
    sql = """
        SELECT
            p.id,
            p.descricao,
            COALESCE(p.qtd_estoque, 0)::int AS qtd_estoque,
            p.tipo_produto,
            COALESCE(d.total_doado, 0)::int AS total_doado,
            COALESCE(r.total_repassado, 0)::int AS total_repassado,
            (
                COALESCE(p.qtd_estoque, 0)
                + COALESCE(d.total_doado, 0)
                - COALESCE(r.total_repassado, 0)
            )::int AS saldo_disponivel,
            a.unidade_medida AS alimento_unidade,
            a.qtd_unitaria AS alimento_qtd_unitaria,
            v.tamanho AS vestuario_tamanho,
            v.genero AS vestuario_genero,
            b.faixa_etaria AS brinquedo_faixa_etaria,
            l.unidade_medida AS limpeza_unidade,
            l.qtd_unitaria AS limpeza_qtd_unitaria
        FROM Produto p
        LEFT JOIN (
            SELECT id_produto, SUM(qtd) AS total_doado
            FROM ComposicaoDoacaoProduto
            GROUP BY id_produto
        ) d ON d.id_produto = p.id
        LEFT JOIN (
            SELECT id_produto, SUM(qtd) AS total_repassado
            FROM ComposicaoRepasse
            WHERE (%s::int IS NULL OR id_repasse <> %s::int)
            GROUP BY id_produto
        ) r ON r.id_produto = p.id
        LEFT JOIN Alimento a ON a.id_produto = p.id
        LEFT JOIN Vestuario v ON v.id_produto = p.id
        LEFT JOIN Brinquedo b ON b.id_produto = p.id
        LEFT JOIN Limpeza l ON l.id_produto = p.id
        ORDER BY p.descricao ASC;
    """
    with conexao_factory.cursor() as cursor:
        cursor.execute(sql, (exclude_repasse_id, exclude_repasse_id))
        return cursor.fetchall()


def salvar_produto_outro(
    descricao: str,
    qtd_estoque: int,
    id_produto: Optional[int] = None,
) -> int:
    """Cria ou atualiza um Produto sem tabela filha (categoria Outro/Outros)."""
    tipo_outro = "Outro"  # valor do ENUM tipo_produto_enum
    with conexao_factory.cursor() as cursor:
        if id_produto is None:
            cursor.execute(
                """
                INSERT INTO Produto (descricao, qtd_estoque, tipo_produto)
                VALUES (%s, %s, %s)
                RETURNING id;
                """,
                (descricao, qtd_estoque, tipo_outro),
            )
            return int(cursor.fetchone()["id"])

        cursor.execute(
            """
            UPDATE Produto
            SET descricao = %s, qtd_estoque = %s
            WHERE id = %s;
            """,
            (descricao, qtd_estoque, id_produto),
        )
        return id_produto


def salvar_alimento(dados: Dict[str, Any], id_produto: Optional[int] = None) -> int:
    """Salva Produto ('Alimento') + Alimento em 1 transação."""
    with conexao_factory.cursor() as cursor:
        if id_produto is None:
            cursor.execute(
                """
                INSERT INTO Produto (descricao, qtd_estoque, tipo_produto)
                VALUES (%s, %s, 'Alimento')
                RETURNING id;
                """,
                (dados["descricao"], dados.get("qtd_estoque", 0)),
            )
            novo_id = int(cursor.fetchone()["id"])
            cursor.execute(
                """
                INSERT INTO Alimento (id_produto, unidade_medida, qtd_unitaria)
                VALUES (%s, %s, %s);
                """,
                (novo_id, dados.get("unidade_medida"), dados.get("qtd_unitaria")),
            )
            return novo_id

        cursor.execute(
            "UPDATE Produto SET descricao = %s, qtd_estoque = %s WHERE id = %s;",
            (dados["descricao"], dados.get("qtd_estoque", 0), id_produto),
        )
        cursor.execute(
            """
            UPDATE Alimento
            SET unidade_medida = %s, qtd_unitaria = %s
            WHERE id_produto = %s;
            """,
            (dados.get("unidade_medida"), dados.get("qtd_unitaria"), id_produto),
        )
        return id_produto


def salvar_vestuario(dados: Dict[str, Any], id_produto: Optional[int] = None) -> int:
    """Salva Produto ('Vestuario') + Vestuario em 1 transação."""
    with conexao_factory.cursor() as cursor:
        if id_produto is None:
            cursor.execute(
                """
                INSERT INTO Produto (descricao, qtd_estoque, tipo_produto)
                VALUES (%s, %s, 'Vestuario')
                RETURNING id;
                """,
                (dados["descricao"], dados.get("qtd_estoque", 0)),
            )
            novo_id = int(cursor.fetchone()["id"])
            cursor.execute(
                """
                INSERT INTO Vestuario (id_produto, tamanho, genero)
                VALUES (%s, %s, %s);
                """,
                (novo_id, dados.get("tamanho"), dados.get("genero")),
            )
            return novo_id

        cursor.execute(
            "UPDATE Produto SET descricao = %s, qtd_estoque = %s WHERE id = %s;",
            (dados["descricao"], dados.get("qtd_estoque", 0), id_produto),
        )
        cursor.execute(
            "UPDATE Vestuario SET tamanho = %s, genero = %s WHERE id_produto = %s;",
            (dados.get("tamanho"), dados.get("genero"), id_produto),
        )
        return id_produto


def salvar_brinquedo(dados: Dict[str, Any], id_produto: Optional[int] = None) -> int:
    """Salva Produto ('Brinquedo') + Brinquedo em 1 transação."""
    with conexao_factory.cursor() as cursor:
        if id_produto is None:
            cursor.execute(
                """
                INSERT INTO Produto (descricao, qtd_estoque, tipo_produto)
                VALUES (%s, %s, 'Brinquedo')
                RETURNING id;
                """,
                (dados["descricao"], dados.get("qtd_estoque", 0)),
            )
            novo_id = int(cursor.fetchone()["id"])
            cursor.execute(
                "INSERT INTO Brinquedo (id_produto, faixa_etaria) VALUES (%s, %s);",
                (novo_id, dados.get("faixa_etaria")),
            )
            return novo_id

        cursor.execute(
            "UPDATE Produto SET descricao = %s, qtd_estoque = %s WHERE id = %s;",
            (dados["descricao"], dados.get("qtd_estoque", 0), id_produto),
        )
        cursor.execute(
            "UPDATE Brinquedo SET faixa_etaria = %s WHERE id_produto = %s;",
            (dados.get("faixa_etaria"), id_produto),
        )
        return id_produto


def salvar_limpeza(dados: Dict[str, Any], id_produto: Optional[int] = None) -> int:
    """Salva Produto ('Limpeza') + Limpeza em 1 transação."""
    with conexao_factory.cursor() as cursor:
        if id_produto is None:
            cursor.execute(
                """
                INSERT INTO Produto (descricao, qtd_estoque, tipo_produto)
                VALUES (%s, %s, 'Limpeza')
                RETURNING id;
                """,
                (dados["descricao"], dados.get("qtd_estoque", 0)),
            )
            novo_id = int(cursor.fetchone()["id"])
            cursor.execute(
                """
                INSERT INTO Limpeza (id_produto, unidade_medida, qtd_unitaria)
                VALUES (%s, %s, %s);
                """,
                (novo_id, dados.get("unidade_medida"), dados.get("qtd_unitaria")),
            )
            return novo_id

        cursor.execute(
            "UPDATE Produto SET descricao = %s, qtd_estoque = %s WHERE id = %s;",
            (dados["descricao"], dados.get("qtd_estoque", 0), id_produto),
        )
        cursor.execute(
            """
            UPDATE Limpeza
            SET unidade_medida = %s, qtd_unitaria = %s
            WHERE id_produto = %s;
            """,
            (dados.get("unidade_medida"), dados.get("qtd_unitaria"), id_produto),
        )
        return id_produto


def excluir_produto(id_produto: int) -> None:
    """Exclui o Produto (ON DELETE CASCADE remove Alimento/Vestuario/Brinquedo/Limpeza)."""
    with conexao_factory.cursor() as cursor:
        cursor.execute("DELETE FROM Produto WHERE id = %s;", (id_produto,))
