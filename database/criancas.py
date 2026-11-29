"""Consultas SQL explícitas para Crianças, Membros Familiares e Vínculos Familiares."""

from typing import Any, Dict, List

from database.conexao_factory import conexao_factory


# =====================================================================
# CRIANÇAS (Pessoa + Crianca + Familia)
# =====================================================================

def listar_criancas() -> List[Dict[str, Any]]:
    """Lista todas as crianças com dados de Pessoa, nome da Frente e total de familiares."""
    sql = """
        SELECT
            c.cpf_pessoa AS cpf,
            p.nome,
            p.data_nascimento,
            p.sexo,
            p.cidade,
            p.estado,
            p.bairro,
            p.rua,
            p.numero,
            p.cep,
            c.grau_escolaridade,
            c.naturalidade,
            c.restricao_alimentar,
            c.tam_cima,
            c.tam_baixo,
            c.tam_calcado,
            c.escola,
            c.deficiencia_fisica_intelectual,
            c.programa_governamental,
            c.id_frente,
            f.nome AS nome_frente,
            COUNT(fam.cpf_membrofamiliar)::int AS total_familiares
        FROM Crianca c
        JOIN Pessoa p ON p.cpf = c.cpf_pessoa
        LEFT JOIN Frente f ON f.id = c.id_frente
        LEFT JOIN Familia fam ON fam.cpf_crianca = c.cpf_pessoa
        GROUP BY c.cpf_pessoa, p.cpf, f.nome
        ORDER BY p.nome ASC;
    """
    with conexao_factory.cursor() as cursor:
        cursor.execute(sql)
        return cursor.fetchall()


def listar_familia_da_crianca(cpf_crianca: str) -> List[Dict[str, Any]]:
    sql = """
        SELECT
            fam.cpf_membrofamiliar,
            p.nome AS nome_membro,
            fam.relacao,
            r.tipo_relacao,
            fam.responsavel
        FROM Familia fam
        JOIN MembroFamiliar mf ON mf.cpf_pessoa = fam.cpf_membrofamiliar
        JOIN Pessoa p ON p.cpf = mf.cpf_pessoa
        JOIN Relacao r ON r.id = fam.relacao
        WHERE fam.cpf_crianca = %s
        ORDER BY p.nome ASC;
    """
    with conexao_factory.cursor() as cursor:
        cursor.execute(sql, (cpf_crianca,))
        return cursor.fetchall()


def salvar_crianca(
    dados_pessoa: Dict[str, Any],
    dados_crianca: Dict[str, Any],
    familiares: List[Dict[str, Any]],
    editando: bool = False,
) -> None:
    """Salva Pessoa ('Criança') + Crianca + Membros Familiares (novos ou existentes) em 1 transação."""
    if not familiares:
        raise ValueError("É obrigatório informar pelo menos 1 Membro Familiar para a criança.")

    cpf = dados_pessoa["cpf"]
    with conexao_factory.cursor() as cursor:
        if not editando:
            cursor.execute(
                """
                INSERT INTO Pessoa (
                    cpf, nome, data_nascimento, sexo, tipo_pessoa,
                    cidade, estado, bairro, rua, numero, cep
                )
                VALUES (%s, %s, %s, %s, 'Criança', %s, %s, %s, %s, %s, %s);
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
                INSERT INTO Crianca (
                    cpf_pessoa, grau_escolaridade, naturalidade, restricao_alimentar,
                    tam_cima, tam_baixo, tam_calcado, escola,
                    deficiencia_fisica_intelectual, programa_governamental, id_frente
                )
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s);
                """,
                (
                    cpf,
                    dados_crianca.get("grau_escolaridade"),
                    dados_crianca.get("naturalidade"),
                    dados_crianca.get("restricao_alimentar"),
                    dados_crianca.get("tam_cima"),
                    dados_crianca.get("tam_baixo"),
                    dados_crianca.get("tam_calcado"),
                    dados_crianca.get("escola"),
                    dados_crianca.get("deficiencia_fisica_intelectual"),
                    dados_crianca.get("programa_governamental"),
                    dados_crianca["id_frente"],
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
            cursor.execute(
                """
                UPDATE Crianca
                SET grau_escolaridade = %s, naturalidade = %s, restricao_alimentar = %s,
                    tam_cima = %s, tam_baixo = %s, tam_calcado = %s, escola = %s,
                    deficiencia_fisica_intelectual = %s, programa_governamental = %s,
                    id_frente = %s
                WHERE cpf_pessoa = %s;
                """,
                (
                    dados_crianca.get("grau_escolaridade"),
                    dados_crianca.get("naturalidade"),
                    dados_crianca.get("restricao_alimentar"),
                    dados_crianca.get("tam_cima"),
                    dados_crianca.get("tam_baixo"),
                    dados_crianca.get("tam_calcado"),
                    dados_crianca.get("escola"),
                    dados_crianca.get("deficiencia_fisica_intelectual"),
                    dados_crianca.get("programa_governamental"),
                    dados_crianca["id_frente"],
                    cpf,
                ),
            )
            cursor.execute("DELETE FROM Familia WHERE cpf_crianca = %s;", (cpf,))

        for fam in familiares:
            if fam.get("modo") == "novo":
                p_mf = fam["pessoa"]
                d_mf = fam["membro"]
                cpf_membro = p_mf["cpf"]
                cursor.execute(
                    """
                    INSERT INTO Pessoa (
                        cpf, nome, data_nascimento, sexo, tipo_pessoa,
                        cidade, estado, bairro, rua, numero, cep
                    )
                    VALUES (%s, %s, %s, %s, 'Membro Familiar', %s, %s, %s, %s, %s, %s);
                    """,
                    (
                        cpf_membro,
                        p_mf["nome"],
                        p_mf.get("data_nascimento"),
                        p_mf.get("sexo"),
                        p_mf.get("cidade"),
                        p_mf.get("estado"),
                        p_mf.get("bairro"),
                        p_mf.get("rua"),
                        p_mf.get("numero"),
                        p_mf.get("cep"),
                    ),
                )
                cursor.execute(
                    """
                    INSERT INTO MembroFamiliar (cpf_pessoa, telefone, e_mail, profissao, escolaridade)
                    VALUES (%s, %s, %s, %s, %s);
                    """,
                    (
                        cpf_membro,
                        d_mf.get("telefone"),
                        d_mf.get("e_mail"),
                        d_mf.get("profissao"),
                        d_mf.get("escolaridade"),
                    ),
                )
            else:
                cpf_membro = fam["cpf_membrofamiliar"]

            cursor.execute(
                """
                INSERT INTO Familia (cpf_membrofamiliar, cpf_crianca, relacao, responsavel)
                VALUES (%s, %s, %s, %s);
                """,
                (cpf_membro, cpf, fam["relacao"], bool(fam.get("responsavel", False))),
            )


def excluir_crianca(cpf: str) -> None:
    """Exclui a Pessoa (ON DELETE CASCADE remove Crianca, Familia e Pauta)."""
    with conexao_factory.cursor() as cursor:
        cursor.execute("DELETE FROM Pessoa WHERE cpf = %s;", (cpf,))


# =====================================================================
# MEMBROS FAMILIARES (Pessoa + MembroFamiliar + Familia >= 1 Criança)
# =====================================================================

def listar_membros_familiares() -> List[Dict[str, Any]]:
    sql = """
        SELECT
            mf.cpf_pessoa AS cpf,
            p.nome,
            p.data_nascimento,
            p.sexo,
            p.cidade,
            p.estado,
            p.bairro,
            p.rua,
            p.numero,
            p.cep,
            mf.telefone,
            mf.e_mail,
            mf.profissao,
            mf.escolaridade,
            COUNT(fam.cpf_crianca)::int AS total_criancas
        FROM MembroFamiliar mf
        JOIN Pessoa p ON p.cpf = mf.cpf_pessoa
        LEFT JOIN Familia fam ON fam.cpf_membrofamiliar = mf.cpf_pessoa
        GROUP BY mf.cpf_pessoa, p.cpf
        ORDER BY p.nome ASC;
    """
    with conexao_factory.cursor() as cursor:
        cursor.execute(sql)
        return cursor.fetchall()


def listar_criancas_do_membro(cpf_membro: str) -> List[Dict[str, Any]]:
    sql = """
        SELECT
            fam.cpf_crianca,
            p.nome AS nome_crianca,
            fam.relacao,
            r.tipo_relacao,
            fam.responsavel
        FROM Familia fam
        JOIN Crianca c ON c.cpf_pessoa = fam.cpf_crianca
        JOIN Pessoa p ON p.cpf = c.cpf_pessoa
        JOIN Relacao r ON r.id = fam.relacao
        WHERE fam.cpf_membrofamiliar = %s
        ORDER BY p.nome ASC;
    """
    with conexao_factory.cursor() as cursor:
        cursor.execute(sql, (cpf_membro,))
        return cursor.fetchall()


def salvar_membro_familiar(
    dados_pessoa: Dict[str, Any],
    dados_membro: Dict[str, Any],
    criancas_vinculadas: List[Dict[str, Any]],
    editando: bool = False,
) -> None:
    """Salva Pessoa ('Membro Familiar') + MembroFamiliar + vínculo obrigatório com >= 1 Criança."""
    if not criancas_vinculadas:
        raise ValueError("Não pode existir Membro Familiar sem vínculo com pelo menos 1 Criança.")

    cpf = dados_pessoa["cpf"]
    with conexao_factory.cursor() as cursor:
        if not editando:
            cursor.execute(
                """
                INSERT INTO Pessoa (
                    cpf, nome, data_nascimento, sexo, tipo_pessoa,
                    cidade, estado, bairro, rua, numero, cep
                )
                VALUES (%s, %s, %s, %s, 'Membro Familiar', %s, %s, %s, %s, %s, %s);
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
                INSERT INTO MembroFamiliar (cpf_pessoa, telefone, e_mail, profissao, escolaridade)
                VALUES (%s, %s, %s, %s, %s);
                """,
                (
                    cpf,
                    dados_membro.get("telefone"),
                    dados_membro.get("e_mail"),
                    dados_membro.get("profissao"),
                    dados_membro.get("escolaridade"),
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
            cursor.execute(
                """
                UPDATE MembroFamiliar
                SET telefone = %s, e_mail = %s, profissao = %s, escolaridade = %s
                WHERE cpf_pessoa = %s;
                """,
                (
                    dados_membro.get("telefone"),
                    dados_membro.get("e_mail"),
                    dados_membro.get("profissao"),
                    dados_membro.get("escolaridade"),
                    cpf,
                ),
            )
            cursor.execute("DELETE FROM Familia WHERE cpf_membrofamiliar = %s;", (cpf,))

        for vinc in criancas_vinculadas:
            cursor.execute(
                """
                INSERT INTO Familia (cpf_membrofamiliar, cpf_crianca, relacao, responsavel)
                VALUES (%s, %s, %s, %s);
                """,
                (cpf, vinc["cpf_crianca"], vinc["relacao"], bool(vinc.get("responsavel", False))),
            )


def excluir_membro_familiar(cpf: str) -> None:
    """Exclui a Pessoa (ON DELETE CASCADE remove MembroFamiliar e Familia)."""
    with conexao_factory.cursor() as cursor:
        cursor.execute("DELETE FROM Pessoa WHERE cpf = %s;", (cpf,))
