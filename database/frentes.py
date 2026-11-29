"""Consultas SQL simples para Frentes, Relações Familiares, Categorias de Despesa e Imagens."""

from typing import Any, Dict, List, Optional

import psycopg2

from database.conexao_factory import conexao_factory


# =====================================================================
# FRENTES
# =====================================================================

def listar_frentes() -> List[Dict[str, Any]]:
    sql = """
        SELECT id, nome, cidade, estado, bairro, agencia, numero_conta, nome_banco
        FROM Frente
        ORDER BY nome ASC;
    """
    with conexao_factory.cursor() as cursor:
        cursor.execute(sql)
        return cursor.fetchall()


def criar_frente(dados: Dict[str, Any]) -> int:
    sql = """
        INSERT INTO Frente (nome, cidade, estado, bairro, agencia, numero_conta, nome_banco)
        VALUES (%s, %s, %s, %s, %s, %s, %s)
        RETURNING id;
    """
    with conexao_factory.cursor() as cursor:
        cursor.execute(
            sql,
            (
                dados["nome"],
                dados.get("cidade"),
                dados.get("estado"),
                dados.get("bairro"),
                dados.get("agencia"),
                dados.get("numero_conta"),
                dados.get("nome_banco"),
            ),
        )
        return int(cursor.fetchone()["id"])


def atualizar_frente(id_frente: int, dados: Dict[str, Any]) -> None:
    sql = """
        UPDATE Frente
        SET nome = %s,
            cidade = %s,
            estado = %s,
            bairro = %s,
            agencia = %s,
            numero_conta = %s,
            nome_banco = %s
        WHERE id = %s;
    """
    with conexao_factory.cursor() as cursor:
        cursor.execute(
            sql,
            (
                dados["nome"],
                dados.get("cidade"),
                dados.get("estado"),
                dados.get("bairro"),
                dados.get("agencia"),
                dados.get("numero_conta"),
                dados.get("nome_banco"),
                id_frente,
            ),
        )


def excluir_frente(id_frente: int) -> None:
    sql = "DELETE FROM Frente WHERE id = %s;"
    with conexao_factory.cursor() as cursor:
        cursor.execute(sql, (id_frente,))


# =====================================================================
# RELAÇÕES FAMILIARES (ex: Mãe, Pai, Avó)
# =====================================================================

def listar_relacoes() -> List[Dict[str, Any]]:
    sql = "SELECT id, tipo_relacao FROM Relacao ORDER BY tipo_relacao ASC;"
    with conexao_factory.cursor() as cursor:
        cursor.execute(sql)
        return cursor.fetchall()


def criar_relacao(tipo_relacao: str) -> int:
    sql = "INSERT INTO Relacao (tipo_relacao) VALUES (%s) RETURNING id;"
    with conexao_factory.cursor() as cursor:
        cursor.execute(sql, (tipo_relacao,))
        return int(cursor.fetchone()["id"])


def atualizar_relacao(id_relacao: int, tipo_relacao: str) -> None:
    sql = "UPDATE Relacao SET tipo_relacao = %s WHERE id = %s;"
    with conexao_factory.cursor() as cursor:
        cursor.execute(sql, (tipo_relacao, id_relacao))


def excluir_relacao(id_relacao: int) -> None:
    sql = "DELETE FROM Relacao WHERE id = %s;"
    with conexao_factory.cursor() as cursor:
        cursor.execute(sql, (id_relacao,))


# =====================================================================
# CATEGORIAS DE DESPESA
# =====================================================================

def listar_categorias_despesa() -> List[Dict[str, Any]]:
    sql = "SELECT id, categoria FROM CategoriaDespesa ORDER BY categoria ASC;"
    with conexao_factory.cursor() as cursor:
        cursor.execute(sql)
        return cursor.fetchall()


def criar_categoria_despesa(categoria: str) -> int:
    sql = "INSERT INTO CategoriaDespesa (categoria) VALUES (%s) RETURNING id;"
    with conexao_factory.cursor() as cursor:
        cursor.execute(sql, (categoria,))
        return int(cursor.fetchone()["id"])


def atualizar_categoria_despesa(id_cat: int, categoria: str) -> None:
    sql = "UPDATE CategoriaDespesa SET categoria = %s WHERE id = %s;"
    with conexao_factory.cursor() as cursor:
        cursor.execute(sql, (categoria, id_cat))


def excluir_categoria_despesa(id_cat: int) -> None:
    sql = "DELETE FROM CategoriaDespesa WHERE id = %s;"
    with conexao_factory.cursor() as cursor:
        cursor.execute(sql, (id_cat,))


# =====================================================================
# IMAGENS (usadas opcionalmente em Eventos)
# =====================================================================

def listar_imagens() -> List[Dict[str, Any]]:
    sql = "SELECT id, COALESCE(octet_length(imagem), 0) AS tamanho_bytes FROM Imagem ORDER BY id DESC;"
    with conexao_factory.cursor() as cursor:
        cursor.execute(sql)
        return cursor.fetchall()


def criar_imagem(dados_bytes: bytes) -> int:
    sql = "INSERT INTO Imagem (imagem) VALUES (%s) RETURNING id;"
    with conexao_factory.cursor() as cursor:
        cursor.execute(sql, (psycopg2.Binary(dados_bytes),))
        return int(cursor.fetchone()["id"])


def buscar_imagem_bytes(id_imagem: int) -> Optional[bytes]:
    sql = "SELECT imagem FROM Imagem WHERE id = %s;"
    with conexao_factory.cursor() as cursor:
        cursor.execute(sql, (id_imagem,))
        linha = cursor.fetchone()
        if linha is None or linha["imagem"] is None:
            return None
        return bytes(linha["imagem"])
