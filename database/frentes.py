"""Consultas SQL simples para Frentes, Relações Familiares, Categorias de Despesa e Imagens."""

from __future__ import annotations

from typing import Any, Dict, List, Optional

import psycopg2

from database.connection import db


# =====================================================================
# FRENTES
# =====================================================================

def listar_frentes() -> List[Dict[str, Any]]:
    sql = """
        SELECT id, nome, cidade, estado, bairro, agencia, numero_conta, nome_banco
        FROM Frente
        ORDER BY nome ASC;
    """
    with db.cursor() as cur:
        cur.execute(sql)
        return [dict(r) for r in cur.fetchall()]


def criar_frente(dados: Dict[str, Any]) -> int:
    sql = """
        INSERT INTO Frente (nome, cidade, estado, bairro, agencia, numero_conta, nome_banco)
        VALUES (%s, %s, %s, %s, %s, %s, %s)
        RETURNING id;
    """
    with db.cursor(dict_rows=False) as cur:
        cur.execute(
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
        return int(cur.fetchone()[0])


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
    with db.cursor(dict_rows=False) as cur:
        cur.execute(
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
    with db.cursor(dict_rows=False) as cur:
        cur.execute(sql, (id_frente,))


# =====================================================================
# RELAÇÕES FAMILIARES (ex: Mãe, Pai, Avó)
# =====================================================================

def listar_relacoes() -> List[Dict[str, Any]]:
    sql = "SELECT id, tipo_relacao FROM Relacao ORDER BY tipo_relacao ASC;"
    with db.cursor() as cur:
        cur.execute(sql)
        return [dict(r) for r in cur.fetchall()]


def criar_relacao(tipo_relacao: str) -> int:
    sql = "INSERT INTO Relacao (tipo_relacao) VALUES (%s) RETURNING id;"
    with db.cursor(dict_rows=False) as cur:
        cur.execute(sql, (tipo_relacao,))
        return int(cur.fetchone()[0])


def atualizar_relacao(id_relacao: int, tipo_relacao: str) -> None:
    sql = "UPDATE Relacao SET tipo_relacao = %s WHERE id = %s;"
    with db.cursor(dict_rows=False) as cur:
        cur.execute(sql, (tipo_relacao, id_relacao))


def excluir_relacao(id_relacao: int) -> None:
    sql = "DELETE FROM Relacao WHERE id = %s;"
    with db.cursor(dict_rows=False) as cur:
        cur.execute(sql, (id_relacao,))


# =====================================================================
# CATEGORIAS DE DESPESA
# =====================================================================

def listar_categorias_despesa() -> List[Dict[str, Any]]:
    sql = "SELECT id, categoria FROM CategoriaDespesa ORDER BY categoria ASC;"
    with db.cursor() as cur:
        cur.execute(sql)
        return [dict(r) for r in cur.fetchall()]


def criar_categoria_despesa(categoria: str) -> int:
    sql = "INSERT INTO CategoriaDespesa (categoria) VALUES (%s) RETURNING id;"
    with db.cursor(dict_rows=False) as cur:
        cur.execute(sql, (categoria,))
        return int(cur.fetchone()[0])


def atualizar_categoria_despesa(id_cat: int, categoria: str) -> None:
    sql = "UPDATE CategoriaDespesa SET categoria = %s WHERE id = %s;"
    with db.cursor(dict_rows=False) as cur:
        cur.execute(sql, (categoria, id_cat))


def excluir_categoria_despesa(id_cat: int) -> None:
    sql = "DELETE FROM CategoriaDespesa WHERE id = %s;"
    with db.cursor(dict_rows=False) as cur:
        cur.execute(sql, (id_cat,))


# =====================================================================
# IMAGENS (usadas opcionalmente em Eventos)
# =====================================================================

def listar_imagens() -> List[Dict[str, Any]]:
    sql = "SELECT id, COALESCE(octet_length(imagem), 0) AS tamanho_bytes FROM Imagem ORDER BY id DESC;"
    with db.cursor() as cur:
        cur.execute(sql)
        return [dict(r) for r in cur.fetchall()]


def criar_imagem(dados_bytes: bytes) -> int:
    sql = "INSERT INTO Imagem (imagem) VALUES (%s) RETURNING id;"
    with db.cursor(dict_rows=False) as cur:
        cur.execute(sql, (psycopg2.Binary(dados_bytes),))
        return int(cur.fetchone()[0])


def buscar_imagem_bytes(id_imagem: int) -> Optional[bytes]:
    sql = "SELECT imagem FROM Imagem WHERE id = %s;"
    with db.cursor(dict_rows=False) as cur:
        cur.execute(sql, (id_imagem,))
        row = cur.fetchone()
        if not row or row[0] is None:
            return None
        return bytes(row[0]) if isinstance(row[0], memoryview) else row[0]
