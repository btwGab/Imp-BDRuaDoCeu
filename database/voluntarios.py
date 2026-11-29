"""Consultas SQL explícitas para Voluntários e Disponibilidade."""

from typing import Any, Dict, List, Optional

import psycopg2

from database.conexao_factory import conexao_factory


def listar_voluntarios() -> List[Dict[str, Any]]:
    sql = """
        SELECT
            v.cpf_pessoa AS cpf,
            p.nome,
            p.data_nascimento,
            p.sexo,
            p.cidade,
            p.estado,
            p.bairro,
            p.rua,
            p.numero,
            p.cep,
            v.e_mail,
            v.telefone,
            v.lider,
            v.status_aprovacao,
            COALESCE(octet_length(v.arquivo), 0) AS tamanho_arquivo,
            v.data_emissao,
            v.id_frente,
            f.nome AS nome_frente
        FROM Voluntario v
        JOIN Pessoa p ON p.cpf = v.cpf_pessoa
        LEFT JOIN Frente f ON f.id = v.id_frente
        ORDER BY p.nome ASC;
    """
    with conexao_factory.cursor() as cursor:
        cursor.execute(sql)
        return cursor.fetchall()


def buscar_arquivo_voluntario(cpf: str) -> Optional[bytes]:
    sql = "SELECT arquivo FROM Voluntario WHERE cpf_pessoa = %s;"
    with conexao_factory.cursor() as cursor:
        cursor.execute(sql, (cpf,))
        linha = cursor.fetchone()
        if linha is None or linha["arquivo"] is None:
            return None
        return bytes(linha["arquivo"])


def salvar_voluntario(
    dados_pessoa: Dict[str, Any],
    dados_voluntario: Dict[str, Any],
    editando: bool = False,
) -> None:
    """Salva Pessoa ('Voluntário') + Voluntario em uma única transação."""
    cpf = dados_pessoa["cpf"]
    arquivo = dados_voluntario.get("arquivo")
    arquivo_param = psycopg2.Binary(arquivo) if isinstance(arquivo, (bytes, bytearray)) else None
    alterar_arquivo = dados_voluntario.get("alterar_arquivo", True)

    with conexao_factory.cursor() as cursor:
        if not editando:
            cursor.execute(
                """
                INSERT INTO Pessoa (
                    cpf, nome, data_nascimento, sexo, tipo_pessoa,
                    cidade, estado, bairro, rua, numero, cep
                )
                VALUES (%s, %s, %s, %s, 'Voluntário', %s, %s, %s, %s, %s, %s);
                """,
                (
                    cpf,
                    dados_pessoa["nome"],
                    dados_pessoa.get("data_nascimento"),
                    dados_pessoa.get("sexo"),
                    dados_pessoa.get("cidade"),
                    dados_pessoa.get("estado"),
                    dados_pessoa.get("bairro"),
                    dados_pessoa.get("rua"),
                    dados_pessoa.get("numero"),
                    dados_pessoa.get("cep"),
                ),
            )
            cursor.execute(
                """
                INSERT INTO Voluntario (
                    cpf_pessoa, e_mail, telefone, lider, status_aprovacao,
                    arquivo, data_emissao, id_frente
                )
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s);
                """,
                (
                    cpf,
                    dados_voluntario.get("e_mail"),
                    dados_voluntario.get("telefone"),
                    bool(dados_voluntario.get("lider", False)),
                    dados_voluntario.get("status_aprovacao", "Aguardando aprovação"),
                    arquivo_param,
                    dados_voluntario.get("data_emissao"),
                    dados_voluntario["id_frente"],
                ),
            )
        else:
            cursor.execute(
                """
                UPDATE Pessoa
                SET nome = %s, data_nascimento = %s, sexo = %s,
                    cidade = %s, estado = %s, bairro = %s,
                    rua = %s, numero = %s, cep = %s
                WHERE cpf = %s;
                """,
                (
                    dados_pessoa["nome"],
                    dados_pessoa.get("data_nascimento"),
                    dados_pessoa.get("sexo"),
                    dados_pessoa.get("cidade"),
                    dados_pessoa.get("estado"),
                    dados_pessoa.get("bairro"),
                    dados_pessoa.get("rua"),
                    dados_pessoa.get("numero"),
                    dados_pessoa.get("cep"),
                    cpf,
                ),
            )
            if alterar_arquivo:
                cursor.execute(
                    """
                    UPDATE Voluntario
                    SET e_mail = %s, telefone = %s, lider = %s,
                        status_aprovacao = %s, arquivo = %s,
                        data_emissao = %s, id_frente = %s
                    WHERE cpf_pessoa = %s;
                    """,
                    (
                        dados_voluntario.get("e_mail"),
                        dados_voluntario.get("telefone"),
                        bool(dados_voluntario.get("lider", False)),
                        dados_voluntario.get("status_aprovacao"),
                        arquivo_param,
                        dados_voluntario.get("data_emissao"),
                        dados_voluntario["id_frente"],
                        cpf,
                    ),
                )
            else:
                cursor.execute(
                    """
                    UPDATE Voluntario
                    SET e_mail = %s, telefone = %s, lider = %s,
                        status_aprovacao = %s, data_emissao = %s, id_frente = %s
                    WHERE cpf_pessoa = %s;
                    """,
                    (
                        dados_voluntario.get("e_mail"),
                        dados_voluntario.get("telefone"),
                        bool(dados_voluntario.get("lider", False)),
                        dados_voluntario.get("status_aprovacao"),
                        dados_voluntario.get("data_emissao"),
                        dados_voluntario["id_frente"],
                        cpf,
                    ),
                )


def excluir_voluntario(cpf: str) -> None:
    """Exclui a Pessoa (ON DELETE CASCADE remove Voluntario, Disponibilidade e EscalacaoEvento)."""
    with conexao_factory.cursor() as cursor:
        cursor.execute("DELETE FROM Pessoa WHERE cpf = %s;", (cpf,))


# =====================================================================
# DISPONIBILIDADES
# =====================================================================

def listar_disponibilidades() -> List[Dict[str, Any]]:
    sql = """
        SELECT
            d.id,
            d.dia_semana,
            d.hora_i,
            d.hora_f,
            d.cpf_pessoa,
            p.nome AS nome_voluntario,
            f.nome AS nome_frente
        FROM Disponibilidade d
        JOIN Voluntario v ON v.cpf_pessoa = d.cpf_pessoa
        JOIN Pessoa p ON p.cpf = v.cpf_pessoa
        LEFT JOIN Frente f ON f.id = v.id_frente
        ORDER BY p.nome ASC, d.dia_semana ASC, d.hora_i ASC;
    """
    with conexao_factory.cursor() as cursor:
        cursor.execute(sql)
        return cursor.fetchall()


def criar_disponibilidade(dados: Dict[str, Any]) -> int:
    sql = """
        INSERT INTO Disponibilidade (dia_semana, hora_i, hora_f, cpf_pessoa)
        VALUES (%s, %s, %s, %s)
        RETURNING id;
    """
    with conexao_factory.cursor() as cursor:
        cursor.execute(
            sql,
            (dados["dia_semana"], dados["hora_i"], dados["hora_f"], dados["cpf_pessoa"]),
        )
        return int(cursor.fetchone()["id"])


def atualizar_disponibilidade(id_disp: int, dados: Dict[str, Any]) -> None:
    sql = """
        UPDATE Disponibilidade
        SET dia_semana = %s, hora_i = %s, hora_f = %s, cpf_pessoa = %s
        WHERE id = %s;
    """
    with conexao_factory.cursor() as cursor:
        cursor.execute(
            sql,
            (
                dados["dia_semana"],
                dados["hora_i"],
                dados["hora_f"],
                dados["cpf_pessoa"],
                id_disp,
            ),
        )


def excluir_disponibilidade(id_disp: int) -> None:
    with conexao_factory.cursor() as cursor:
        cursor.execute("DELETE FROM Disponibilidade WHERE id = %s;", (id_disp,))
