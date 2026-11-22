"""
Definição completa do esquema físico do banco de dados a partir de specs.txt.
Centraliza metadados de tabelas, colunas, tipos, chaves primárias e estrangeiras
para geração dinâmica das telas de consulta e cadastro no PyQt5.
"""

from dataclasses import dataclass, field
from typing import List, Optional, Tuple


@dataclass(frozen=True)
class ForeignKeySpec:
    ref_table: str
    ref_column: str
    lookup_sql: str  # Deve retornar (valor, rotulo_exibicao)


@dataclass(frozen=True)
class ColumnSpec:
    name: str
    label: str
    sql_type: str  # serial, varchar, text, char, int, numeric, boolean, date, timestamp, bytea
    required: bool = False
    is_pk: bool = False
    max_length: Optional[int] = None
    default: Optional[object] = None
    choices: Optional[List[Tuple[str, str]]] = None  # [(valor, rotulo), ...]
    fk: Optional[ForeignKeySpec] = None
    placeholder: str = ""


@dataclass(frozen=True)
class TableSpec:
    name: str
    title: str
    group: str
    description: str
    columns: List[ColumnSpec] = field(default_factory=list)

    @property
    def pk_columns(self) -> List[ColumnSpec]:
        return [c for c in self.columns if c.is_pk]

    @property
    def insertable_columns(self) -> List[ColumnSpec]:
        return [c for c in self.columns if c.sql_type != "serial"]


# Consultas amigáveis para preencher combos de chaves estrangeiras
FK_FRENTE = ForeignKeySpec(
    ref_table="frente",
    ref_column="id",
    lookup_sql="SELECT id, id || ' - ' || nome || COALESCE(' (' || cidade || ')', '') FROM frente ORDER BY id",
)

FK_IMAGEM = ForeignKeySpec(
    ref_table="imagem",
    ref_column="id",
    lookup_sql=(
        "SELECT id, 'Imagem #' || id || ' (' || "
        "COALESCE(octet_length(imagem), 0) || ' bytes)' FROM imagem ORDER BY id DESC"
    ),
)

FK_CATEGORIA_DESPESA = ForeignKeySpec(
    ref_table="categoriadespesa",
    ref_column="id",
    lookup_sql="SELECT id, id || ' - ' || categoria FROM categoriadespesa ORDER BY id",
)

FK_PESSOA = ForeignKeySpec(
    ref_table="pessoa",
    ref_column="cpf",
    lookup_sql="SELECT cpf, cpf || ' - ' || nome FROM pessoa ORDER BY nome, cpf",
)

FK_VOLUNTARIO = ForeignKeySpec(
    ref_table="voluntario",
    ref_column="cpf_pessoa",
    lookup_sql=(
        "SELECT v.cpf_pessoa, v.cpf_pessoa || ' - ' || COALESCE(p.nome, 'Sem nome') "
        "FROM voluntario v LEFT JOIN pessoa p ON p.cpf = v.cpf_pessoa "
        "ORDER BY p.nome, v.cpf_pessoa"
    ),
)

FK_CRIANCA = ForeignKeySpec(
    ref_table="crianca",
    ref_column="cpf_pessoa",
    lookup_sql=(
        "SELECT c.cpf_pessoa, c.cpf_pessoa || ' - ' || COALESCE(p.nome, 'Sem nome') "
        "FROM crianca c LEFT JOIN pessoa p ON p.cpf = c.cpf_pessoa "
        "ORDER BY p.nome, c.cpf_pessoa"
    ),
)

FK_MEMBRO_FAMILIAR = ForeignKeySpec(
    ref_table="membrofamiliar",
    ref_column="cpf_pessoa",
    lookup_sql=(
        "SELECT m.cpf_pessoa, m.cpf_pessoa || ' - ' || COALESCE(p.nome, 'Sem nome') "
        "FROM membrofamiliar m LEFT JOIN pessoa p ON p.cpf = m.cpf_pessoa "
        "ORDER BY p.nome, m.cpf_pessoa"
    ),
)

FK_EVENTO = ForeignKeySpec(
    ref_table="evento",
    ref_column="id",
    lookup_sql=(
        "SELECT id, id || ' - ' || nome || "
        "COALESCE(' (' || to_char(data_hora, 'DD/MM/YYYY') || ')', '') "
        "FROM evento ORDER BY id DESC"
    ),
)

FK_PRODUTO = ForeignKeySpec(
    ref_table="produto",
    ref_column="id",
    lookup_sql=(
        "SELECT id, id || ' - ' || descricao || "
        "COALESCE(' [' || tipo_produto || ']', '') "
        "FROM produto ORDER BY id"
    ),
)

FK_DOACAO = ForeignKeySpec(
    ref_table="doacao",
    ref_column="id",
    lookup_sql=(
        "SELECT id, 'Doação #' || id || ' (' || to_char(data, 'DD/MM/YYYY HH24:MI') || ')' "
        "FROM doacao ORDER BY id DESC"
    ),
)

FK_DOACAO_PRODUTO = ForeignKeySpec(
    ref_table="doacaoproduto",
    ref_column="id_doacao",
    lookup_sql=(
        "SELECT dp.id_doacao, 'Doação de Produto #' || dp.id_doacao || "
        "COALESCE(' (' || to_char(d.data, 'DD/MM/YYYY HH24:MI') || ')', '') "
        "FROM doacaoproduto dp LEFT JOIN doacao d ON d.id = dp.id_doacao "
        "ORDER BY dp.id_doacao DESC"
    ),
)

FK_REPASSE = ForeignKeySpec(
    ref_table="repasse",
    ref_column="id",
    lookup_sql=(
        "SELECT r.id, 'Repasse #' || r.id || ' (' || to_char(r.data, 'DD/MM/YYYY') || "
        "COALESCE(' - ' || p.nome, '') || ')' "
        "FROM repasse r LEFT JOIN pessoa p ON p.cpf = r.cpf_pessoa "
        "ORDER BY r.id DESC"
    ),
)


SEXO_CHOICES = [
    ("M", "M - Masculino"),
    ("F", "F - Feminino"),
    ("O", "O - Outro"),
]

GENERO_VESTUARIO_CHOICES = [
    ("M", "M - Masculino"),
    ("F", "F - Feminino"),
    ("U", "U - Unissex"),
]

GROUP_ORDER = [
    "1. Entidades Base",
    "2. Pessoas e Família",
    "3. Eventos e Escalação",
    "4. Especializações de Produto",
    "5. Doações, Repasses e Despesas",
]


TABLES: List[TableSpec] = [
    # =====================================================================
    # 1. ENTIDADES BASE
    # =====================================================================
    TableSpec(
        name="frente",
        title="Frente",
        group="1. Entidades Base",
        description="Unidades/frentes de atuação e dados bancários.",
        columns=[
            ColumnSpec("id", "ID", "serial", is_pk=True),
            ColumnSpec("nome", "Nome", "varchar", required=True, placeholder="Ex.: Frente Centro"),
            ColumnSpec("cidade", "Cidade", "varchar", placeholder="Ex.: Belo Horizonte"),
            ColumnSpec("estado", "Estado", "varchar", placeholder="Ex.: MG"),
            ColumnSpec("bairro", "Bairro", "varchar"),
            ColumnSpec("agencia", "Agência", "varchar"),
            ColumnSpec("numero_conta", "Número da Conta", "varchar"),
            ColumnSpec("nome_banco", "Nome do Banco", "varchar"),
        ],
    ),
    TableSpec(
        name="imagem",
        title="Imagem",
        group="1. Entidades Base",
        description="Repositório de imagens (armazenadas em BYTEA) usadas em eventos.",
        columns=[
            ColumnSpec("id", "ID", "serial", is_pk=True),
            ColumnSpec("imagem", "Arquivo de Imagem", "bytea"),
        ],
    ),
    TableSpec(
        name="categoriadespesa",
        title="Categoria de Despesa",
        group="1. Entidades Base",
        description="Categorias para classificação de despesas.",
        columns=[
            ColumnSpec("id", "ID", "serial", is_pk=True),
            ColumnSpec(
                "categoria",
                "Categoria",
                "varchar",
                required=True,
                max_length=50,
                placeholder="Ex.: Alimentação, Transporte, Material",
            ),
        ],
    ),
    TableSpec(
        name="pessoa",
        title="Pessoa",
        group="1. Entidades Base",
        description="Cadastro base de pessoas (Voluntários, Crianças e Membros Familiares).",
        columns=[
            ColumnSpec("cpf", "CPF", "varchar", required=True, is_pk=True, placeholder="Somente números ou formatado"),
            ColumnSpec("nome", "Nome Completo", "varchar", required=True),
            ColumnSpec("data_nascimento", "Data de Nascimento", "date"),
            ColumnSpec("sexo", "Sexo", "char", max_length=1, choices=SEXO_CHOICES),
            ColumnSpec(
                "tipo_pessoa",
                "Tipo de Pessoa",
                "varchar",
                max_length=30,
                placeholder="Ex.: Voluntario, Crianca, MembroFamiliar",
            ),
            ColumnSpec("cidade", "Cidade", "varchar"),
            ColumnSpec("estado", "Estado", "varchar"),
            ColumnSpec("bairro", "Bairro", "varchar"),
            ColumnSpec("rua", "Rua", "varchar"),
            ColumnSpec("numero", "Número", "int"),
            ColumnSpec("cep", "CEP", "varchar", placeholder="Ex.: 30000-000"),
        ],
    ),
    TableSpec(
        name="produto",
        title="Produto",
        group="1. Entidades Base",
        description="Cadastro geral de itens em estoque.",
        columns=[
            ColumnSpec("id", "ID", "serial", is_pk=True),
            ColumnSpec("descricao", "Descrição", "varchar", required=True, placeholder="Ex.: Arroz 5kg"),
            ColumnSpec("qtd_estoque", "Qtd. em Estoque", "int", default=0),
            ColumnSpec(
                "tipo_produto",
                "Tipo de Produto",
                "varchar",
                max_length=30,
                placeholder="Ex.: Alimento, Vestuario, Brinquedo, Limpeza",
            ),
        ],
    ),

    # =====================================================================
    # 2. ESPECIALIZAÇÕES DE PESSOA E RELACIONAMENTOS FAMILIARES
    # =====================================================================
    TableSpec(
        name="voluntario",
        title="Voluntário",
        group="2. Pessoas e Família",
        description="Especialização de Pessoa para voluntários vinculados a uma Frente.",
        columns=[
            ColumnSpec("cpf_pessoa", "Pessoa (CPF)", "varchar", required=True, is_pk=True, fk=FK_PESSOA),
            ColumnSpec("e_mail", "E-mail", "varchar", placeholder="nome@exemplo.com"),
            ColumnSpec("telefone", "Telefone", "varchar", placeholder="(00) 90000-0000"),
            ColumnSpec("lider", "Líder", "boolean", default=False),
            ColumnSpec("status_aprovacao", "Status de Aprovação", "varchar", max_length=30, placeholder="Ex.: Aprovado, Pendente"),
            ColumnSpec("arquivo", "Arquivo / Documento", "bytea"),
            ColumnSpec("status_validacao", "Status de Validação", "varchar", max_length=30, placeholder="Ex.: Validado, Pendente"),
            ColumnSpec("data_emissao", "Data de Emissão", "date"),
            ColumnSpec("id_frente", "Frente", "int", fk=FK_FRENTE),
        ],
    ),
    TableSpec(
        name="crianca",
        title="Criança",
        group="2. Pessoas e Família",
        description="Especialização de Pessoa para crianças assistidas.",
        columns=[
            ColumnSpec("cpf_pessoa", "Pessoa (CPF)", "varchar", required=True, is_pk=True, fk=FK_PESSOA),
            ColumnSpec("grau_escolaridade", "Grau de Escolaridade", "varchar"),
            ColumnSpec("naturalidade", "Naturalidade", "varchar"),
            ColumnSpec("restricao_alimentar", "Restrição Alimentar", "varchar"),
            ColumnSpec("tam_cima", "Tam. Parte de Cima", "varchar", max_length=10, placeholder="Ex.: P, M, 10"),
            ColumnSpec("tam_baixo", "Tam. Parte de Baixo", "int"),
            ColumnSpec("tam_calcado", "Tam. Calçado", "int"),
            ColumnSpec("escola", "Escola", "varchar"),
            ColumnSpec("deficiencia_fisica_intelectual", "Deficiência Física/Intelectual", "varchar"),
            ColumnSpec("programa_governamental", "Programa Governamental", "varchar"),
            ColumnSpec("id_frente", "Frente", "int", fk=FK_FRENTE),
        ],
    ),
    TableSpec(
        name="membrofamiliar",
        title="Membro Familiar",
        group="2. Pessoas e Família",
        description="Especialização de Pessoa para familiares/responsáveis.",
        columns=[
            ColumnSpec("cpf_pessoa", "Pessoa (CPF)", "varchar", required=True, is_pk=True, fk=FK_PESSOA),
            ColumnSpec("telefone", "Telefone", "varchar"),
            ColumnSpec("e_mail", "E-mail", "varchar"),
            ColumnSpec("profissao", "Profissão", "varchar"),
            ColumnSpec("escolaridade", "Escolaridade", "varchar"),
        ],
    ),
    TableSpec(
        name="disponibilidade",
        title="Disponibilidade",
        group="2. Pessoas e Família",
        description="Horários ou dias disponíveis de um voluntário.",
        columns=[
            ColumnSpec("id", "ID", "serial", is_pk=True),
            ColumnSpec("disponibilidade", "Disponibilidade", "varchar", required=True, placeholder="Ex.: Sábados pela manhã"),
            ColumnSpec("cpf_pessoa", "Voluntário", "varchar", required=True, fk=FK_VOLUNTARIO),
        ],
    ),
    TableSpec(
        name="familia",
        title="Família",
        group="2. Pessoas e Família",
        description="Vínculo entre Membro Familiar e Criança.",
        columns=[
            ColumnSpec("cpf_membrofamiliar", "Membro Familiar", "varchar", required=True, is_pk=True, fk=FK_MEMBRO_FAMILIAR),
            ColumnSpec("cpf_crianca", "Criança", "varchar", required=True, is_pk=True, fk=FK_CRIANCA),
            ColumnSpec("tipo_relacao", "Tipo de Relação", "varchar", max_length=30, placeholder="Ex.: Mãe, Pai, Avó, Tio"),
            ColumnSpec("responsavel", "Responsável Legal", "boolean", default=False),
        ],
    ),

    # =====================================================================
    # 3. EVENTOS, PAUTA E ESCALAÇÃO
    # =====================================================================
    TableSpec(
        name="evento",
        title="Evento",
        group="3. Eventos e Escalação",
        description="Eventos organizados pelas frentes.",
        columns=[
            ColumnSpec("id", "ID", "serial", is_pk=True),
            ColumnSpec("nome", "Nome do Evento", "varchar", required=True),
            ColumnSpec("data_hora", "Data e Hora", "timestamp"),
            ColumnSpec("especial", "Evento Especial", "boolean", default=False),
            ColumnSpec("programacao", "Programação", "text"),
            ColumnSpec("cidade", "Cidade", "varchar"),
            ColumnSpec("estado", "Estado", "varchar"),
            ColumnSpec("bairro", "Bairro", "varchar"),
            ColumnSpec("rua", "Rua", "varchar"),
            ColumnSpec("numero", "Número", "int"),
            ColumnSpec("id_imagem", "Imagem", "int", fk=FK_IMAGEM),
            ColumnSpec("id_frente", "Frente", "int", fk=FK_FRENTE),
        ],
    ),
    TableSpec(
        name="pauta",
        title="Pauta (Presença de Crianças)",
        group="3. Eventos e Escalação",
        description="Registro de presença e comportamento das crianças em um evento.",
        columns=[
            ColumnSpec("id_evento", "Evento", "int", required=True, is_pk=True, fk=FK_EVENTO),
            ColumnSpec("cpf_pessoa", "Criança", "varchar", required=True, is_pk=True, fk=FK_CRIANCA),
            ColumnSpec("comportamento", "Comportamento", "varchar", max_length=30, placeholder="Ex.: Ótimo, Bom, Regular"),
            ColumnSpec("presenca", "Presença", "varchar", max_length=30, placeholder="Ex.: Presente, Falta, Justificada"),
        ],
    ),
    TableSpec(
        name="escalacaoevento",
        title="Escalação de Evento",
        group="3. Eventos e Escalação",
        description="Voluntários escalados para atuar em um evento.",
        columns=[
            ColumnSpec("id_evento", "Evento", "int", required=True, is_pk=True, fk=FK_EVENTO),
            ColumnSpec("cpf_pessoa", "Voluntário", "varchar", required=True, is_pk=True, fk=FK_VOLUNTARIO),
        ],
    ),

    # =====================================================================
    # 4. ESPECIALIZAÇÕES DE PRODUTO
    # =====================================================================
    TableSpec(
        name="alimento",
        title="Alimento",
        group="4. Especializações de Produto",
        description="Detalhes específicos de produtos alimentícios.",
        columns=[
            ColumnSpec("id_produto", "Produto", "int", required=True, is_pk=True, fk=FK_PRODUTO),
            ColumnSpec("unidade_medida", "Unidade de Medida", "varchar", placeholder="Ex.: kg, g, L, un"),
            ColumnSpec("qtd_unitaria", "Qtd. Unitária", "int"),
        ],
    ),
    TableSpec(
        name="vestuario",
        title="Vestuário",
        group="4. Especializações de Produto",
        description="Detalhes específicos de peças de vestuário.",
        columns=[
            ColumnSpec("id_produto", "Produto", "int", required=True, is_pk=True, fk=FK_PRODUTO),
            ColumnSpec("tamanho", "Tamanho", "varchar", placeholder="Ex.: P, M, G, 10"),
            ColumnSpec("genero", "Gênero", "char", max_length=1, choices=GENERO_VESTUARIO_CHOICES),
        ],
    ),
    TableSpec(
        name="brinquedo",
        title="Brinquedo",
        group="4. Especializações de Produto",
        description="Detalhes específicos de brinquedos.",
        columns=[
            ColumnSpec("id_produto", "Produto", "int", required=True, is_pk=True, fk=FK_PRODUTO),
            ColumnSpec("faixa_etaria", "Faixa Etária", "varchar", placeholder="Ex.: 3 a 6 anos"),
        ],
    ),
    TableSpec(
        name="limpeza",
        title="Limpeza",
        group="4. Especializações de Produto",
        description="Detalhes específicos de produtos de limpeza.",
        columns=[
            ColumnSpec("id_produto", "Produto", "int", required=True, is_pk=True, fk=FK_PRODUTO),
            ColumnSpec("unidade_medida", "Unidade de Medida", "varchar", placeholder="Ex.: mL, L, un"),
            ColumnSpec("qtd_unitaria", "Qtd. Unitária", "int"),
        ],
    ),

    # =====================================================================
    # 5. DOAÇÕES, REPASSES E DESPESAS
    # =====================================================================
    TableSpec(
        name="doacao",
        title="Doação",
        group="5. Doações, Repasses e Despesas",
        description="Registro geral de doações recebidas por uma frente.",
        columns=[
            ColumnSpec("id", "ID", "serial", is_pk=True),
            ColumnSpec("data", "Data e Hora", "timestamp", required=True),
            ColumnSpec("id_frente", "Frente", "int", fk=FK_FRENTE),
        ],
    ),
    TableSpec(
        name="doacaodinheiro",
        title="Doação em Dinheiro",
        group="5. Doações, Repasses e Despesas",
        description="Especialização de Doação para valores monetários.",
        columns=[
            ColumnSpec("id_doacao", "Doação", "int", required=True, is_pk=True, fk=FK_DOACAO),
            ColumnSpec("valor", "Valor (R$)", "numeric", required=True),
        ],
    ),
    TableSpec(
        name="doacaoproduto",
        title="Doação de Produto",
        group="5. Doações, Repasses e Despesas",
        description="Especialização de Doação para itens físicos.",
        columns=[
            ColumnSpec("id_doacao", "Doação", "int", required=True, is_pk=True, fk=FK_DOACAO),
        ],
    ),
    TableSpec(
        name="composicaodoacaoproduto",
        title="Composição de Doação de Produto",
        group="5. Doações, Repasses e Despesas",
        description="Produtos e quantidades pertencentes a uma Doação de Produto.",
        columns=[
            ColumnSpec("id_produto", "Produto", "int", required=True, is_pk=True, fk=FK_PRODUTO),
            ColumnSpec("id_doacao", "Doação de Produto", "int", required=True, is_pk=True, fk=FK_DOACAO_PRODUTO),
            ColumnSpec("qtd", "Quantidade", "int", required=True, default=1),
        ],
    ),
    TableSpec(
        name="repasse",
        title="Repasse",
        group="5. Doações, Repasses e Despesas",
        description="Entrega/repasse de produtos destinados a uma criança.",
        columns=[
            ColumnSpec("id", "ID", "serial", is_pk=True),
            ColumnSpec("data", "Data e Hora", "timestamp", required=True),
            ColumnSpec("cpf_pessoa", "Criança", "varchar", fk=FK_CRIANCA),
        ],
    ),
    TableSpec(
        name="composicaorepasse",
        title="Composição de Repasse",
        group="5. Doações, Repasses e Despesas",
        description="Produtos e quantidades incluídos em um Repasse.",
        columns=[
            ColumnSpec("id_produto", "Produto", "int", required=True, is_pk=True, fk=FK_PRODUTO),
            ColumnSpec("id_repasse", "Repasse", "int", required=True, is_pk=True, fk=FK_REPASSE),
            ColumnSpec("qtd", "Quantidade", "int", required=True, default=1),
        ],
    ),
    TableSpec(
        name="despesa",
        title="Despesa",
        group="5. Doações, Repasses e Despesas",
        description="Registro financeiro de despesas com comprovante opcional.",
        columns=[
            ColumnSpec("id", "ID", "serial", is_pk=True),
            ColumnSpec("data", "Data e Hora", "timestamp", required=True),
            ColumnSpec("valor", "Valor (R$)", "numeric", required=True),
            ColumnSpec("comprovante", "Comprovante", "bytea"),
            ColumnSpec("descricao", "Descrição", "text"),
            ColumnSpec("id_categoriadespesa", "Categoria de Despesa", "int", fk=FK_CATEGORIA_DESPESA),
            ColumnSpec("id_evento", "Evento", "int", fk=FK_EVENTO),
            ColumnSpec("id_frente", "Frente", "int", fk=FK_FRENTE),
        ],
    ),
]

TABLES_BY_NAME = {t.name: t for t in TABLES}
