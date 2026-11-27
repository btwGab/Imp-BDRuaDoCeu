import psycopg2

SERVICE_URI = "postgres://avnadmin:AVNS_MrED0iYcZYsWfeH2Nxy@ruadoceu-gabrielpma404-8a21.c.aivencloud.com:13104/defaultdb?sslmode=require"
psycopg2.connect(SERVICE_URI)

# CREATE
def criar_frente(nome, cidade=None, estado=None, bairro=None,
                 agencia=None, numero_conta=None, nome_banco=None):
    sql = """
        INSERT INTO Frente (nome, cidade, estado, bairro, agencia, numero_conta, nome_banco)
        VALUES (%s, %s, %s, %s, %s, %s, %s)
        RETURNING id;
    """
    with conectar() as conn:
        with conn.cursor() as cur:
            cur.execute(sql, (nome, cidade, estado, bairro, agencia, numero_conta, nome_banco))
            novo_id = cur.fetchone()[0]
    return novo_id


# READ (Listar todas)
def listar_frentes():
    sql = """
        SELECT id, nome, cidade, estado, bairro, agencia, numero_conta, nome_banco
        FROM Frente
        ORDER BY nome ASC;
    """
    with conectar() as conn:
        with conn.cursor() as cur:
            cur.execute(sql)
            return cur.fetchall()


# READ (Buscar uma por ID)
def buscar_frente_por_id(id_frente):
    sql = """
        SELECT id, nome, cidade, estado, bairro, agencia, numero_conta, nome_banco
        FROM Frente
        WHERE id = %s;
    """
    with conectar() as conn:
        with conn.cursor() as cur:
            cur.execute(sql, (id_frente,))
            return cur.fetchone()


# UPDATE
def atualizar_frente(id_frente, nome, cidade=None, estado=None, bairro=None,
                     agencia=None, numero_conta=None, nome_banco=None):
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
    with conectar() as conn:
        with conn.cursor() as cur:
            cur.execute(sql, (nome, cidade, estado, bairro, agencia, numero_conta, nome_banco, id_frente))
            return cur.rowcount > 0


# DELETE
def deletar_frente(id_frente):
    sql = "DELETE FROM Frente WHERE id = %s;"
    try:
        with conectar() as conn:
            with conn.cursor() as cur:
                cur.execute(sql, (id_frente,))
                return cur.rowcount > 0
    except psycopg2.errors.ForeignKeyViolation:
        print("Não é possível excluir: existem crianças nesta frente com repasses registrados.")
        return False