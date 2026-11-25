"""Regras de negócio do domínio: especializações de Pessoa, campos obrigatórios e pré-requisitos."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, List, Optional, Set, Tuple


@dataclass(frozen=True)
class PrerequisiteSpec:
    """Define um pré-requisito de registros em outra tabela para cadastrar em uma entidade."""

    table: str
    label: str
    required: bool = True
    filter_col: Optional[str] = None
    filter_val: Optional[str] = None
    reason: str = ""


@dataclass(frozen=True)
class FKFilterSpec:
    """Filtro opcional aplicado ao dropdown de uma chave estrangeira."""

    column: str
    value: str


# Tabelas abstratas onde não é permitido criar registros diretamente
NO_DIRECT_INSERT_TABLES: Dict[str, List[Tuple[str, str]]] = {
    "pessoa": [
        ("voluntario", "Voluntário"),
        ("crianca", "Criança"),
        ("membrofamiliar", "Membro Familiar"),
    ],
}

# Mapeamento das especializações de Pessoa -> valor fixo do ENUM tipo_pessoa_enum
PESSOA_SPECIALIZATIONS: Dict[str, str] = {
    "voluntario": "Voluntário",
    "crianca": "Criança",
    "membrofamiliar": "Membro Familiar",
}

# Colunas que devem ser tratadas como OBRIGATÓRIAS na aplicação mesmo quando o SQL permite NULL
MANDATORY_COLUMNS: Dict[str, Set[str]] = {
    "voluntario": {"cpf_pessoa", "id_frente"},
    "crianca": {"cpf_pessoa", "id_frente"},
    "membrofamiliar": {"cpf_pessoa"},
    "evento": {"nome", "id_frente"},
    "despesa": {"data", "valor", "id_categoriadespesa", "id_frente"},
    "doacao": {"data", "tipo_doacao", "id_frente"},
    "repasse": {"data", "cpf_pessoa"},
    "disponibilidade": {"dia_semana", "hora_i", "hora_f", "cpf_pessoa"},
    "familia": {"cpf_membrofamiliar", "cpf_crianca", "relacao"},
    "pauta": {"id_evento", "cpf_pessoa"},
    "escalacaoevento": {"id_evento", "cpf_pessoa"},
    "doacaodinheiro": {"id_doacao", "valor"},
    "doacaoproduto": {"id_doacao"},
    "composicaodoacaoproduto": {"id_produto", "id_doacao", "qtd"},
    "composicaorepasse": {"id_produto", "id_repasse", "qtd"},
    "alimento": {"id_produto"},
    "vestuario": {"id_produto"},
    "brinquedo": {"id_produto"},
    "limpeza": {"id_produto"},
}

# Filtros de FK para especializações de Produto e Doacao
FK_FILTERS: Dict[Tuple[str, str], FKFilterSpec] = {
    ("alimento", "id_produto"): FKFilterSpec("tipo_produto", "Alimento"),
    ("vestuario", "id_produto"): FKFilterSpec("tipo_produto", "Vestuario"),
    ("brinquedo", "id_produto"): FKFilterSpec("tipo_produto", "Brinquedo"),
    ("limpeza", "id_produto"): FKFilterSpec("tipo_produto", "Limpeza"),
    ("doacaodinheiro", "id_doacao"): FKFilterSpec("tipo_doacao", "Dinheiro"),
    ("doacaoproduto", "id_doacao"): FKFilterSpec("tipo_doacao", "Produto"),
}

# Mapa completo de pré-requisitos por tabela (em lowercase, padrão PostgreSQL)
TABLE_PREREQUISITES: Dict[str, List[PrerequisiteSpec]] = {
    "voluntario": [
        PrerequisiteSpec(
            table="frente",
            label="Frente",
            required=True,
            reason="Todo voluntário precisa estar vinculado a uma Frente. Os dados de Pessoa são preenchidos na mesma tela.",
        ),
    ],
    "crianca": [
        PrerequisiteSpec(
            table="frente",
            label="Frente",
            required=True,
            reason="Toda criança precisa estar vinculada a uma Frente.",
        ),
        PrerequisiteSpec(
            table="relacao",
            label="Relação Familiar",
            required=True,
            reason="Necessário ao menos 1 tipo de relação (ex: Mãe, Pai) para cadastrar os Membros Familiares junto com a criança.",
        ),
        PrerequisiteSpec(
            table="membrofamiliar",
            label="Membro Familiar (existente)",
            required=False,
            reason="Opcional: você pode criar novos Membros Familiares direto na tela da Criança ou vincular existentes.",
        ),
    ],
    "membrofamiliar": [
        PrerequisiteSpec(
            table="crianca",
            label="Criança",
            required=True,
            reason="Não pode existir Membro Familiar sem vínculo com pelo menos 1 Criança.",
        ),
        PrerequisiteSpec(
            table="relacao",
            label="Relação Familiar",
            required=True,
            reason="É necessário definir o tipo de relação com a criança (ex: Mãe, Pai, Avó).",
        ),
    ],
    "disponibilidade": [
        PrerequisiteSpec(
            table="voluntario",
            label="Voluntário",
            required=True,
            reason="A disponibilidade pertence a um Voluntário cadastrado.",
        ),
    ],
    "familia": [
        PrerequisiteSpec(
            table="membrofamiliar",
            label="Membro Familiar",
            required=True,
            reason="Vínculo familiar exige um Membro Familiar.",
        ),
        PrerequisiteSpec(
            table="crianca",
            label="Criança",
            required=True,
            reason="Vínculo familiar exige uma Criança.",
        ),
        PrerequisiteSpec(
            table="relacao",
            label="Relação Familiar",
            required=True,
            reason="Vínculo familiar exige um tipo de Relação.",
        ),
    ],
    "alimento": [
        PrerequisiteSpec(
            table="produto",
            label="Produto (Alimento)",
            required=True,
            filter_col="tipo_produto",
            filter_val="Alimento",
            reason="Exige um Produto cadastrado com tipo 'Alimento'.",
        ),
    ],
    "vestuario": [
        PrerequisiteSpec(
            table="produto",
            label="Produto (Vestuário)",
            required=True,
            filter_col="tipo_produto",
            filter_val="Vestuario",
            reason="Exige um Produto cadastrado com tipo 'Vestuario'.",
        ),
    ],
    "brinquedo": [
        PrerequisiteSpec(
            table="produto",
            label="Produto (Brinquedo)",
            required=True,
            filter_col="tipo_produto",
            filter_val="Brinquedo",
            reason="Exige um Produto cadastrado com tipo 'Brinquedo'.",
        ),
    ],
    "limpeza": [
        PrerequisiteSpec(
            table="produto",
            label="Produto (Limpeza)",
            required=True,
            filter_col="tipo_produto",
            filter_val="Limpeza",
            reason="Exige um Produto cadastrado com tipo 'Limpeza'.",
        ),
    ],
    "evento": [
        PrerequisiteSpec(
            table="frente",
            label="Frente",
            required=True,
            reason="Todo evento precisa estar vinculado a uma Frente.",
        ),
        PrerequisiteSpec(
            table="voluntario",
            label="Voluntário (escalação)",
            required=False,
            reason="Opcional: escale 1 ou mais voluntários para o evento.",
        ),
        PrerequisiteSpec(
            table="crianca",
            label="Criança (pauta)",
            required=False,
            reason="Opcional: inclua 1 ou mais crianças na pauta do evento.",
        ),
        PrerequisiteSpec(
            table="categoriadespesa",
            label="Categoria Despesa",
            required=False,
            reason="Necessário caso deseje adicionar despesas diretamente no evento.",
        ),
        PrerequisiteSpec(
            table="imagem",
            label="Imagem",
            required=False,
            reason="Opcional: associe uma imagem ao evento.",
        ),
    ],
    "pauta": [
        PrerequisiteSpec(table="evento", label="Evento", required=True),
        PrerequisiteSpec(table="crianca", label="Criança", required=True),
    ],
    "escalacaoevento": [
        PrerequisiteSpec(table="evento", label="Evento", required=True),
        PrerequisiteSpec(table="voluntario", label="Voluntário", required=True),
    ],
    "doacao": [
        PrerequisiteSpec(
            table="frente",
            label="Frente",
            required=True,
            reason="Toda doação precisa estar vinculada a uma Frente.",
        ),
    ],
    "doacaodinheiro": [
        PrerequisiteSpec(
            table="doacao",
            label="Doação (Dinheiro)",
            required=True,
            filter_col="tipo_doacao",
            filter_val="Dinheiro",
            reason="Exige uma Doação cadastrada com tipo 'Dinheiro'.",
        ),
    ],
    "doacaoproduto": [
        PrerequisiteSpec(
            table="doacao",
            label="Doação (Produto)",
            required=True,
            filter_col="tipo_doacao",
            filter_val="Produto",
            reason="Exige uma Doação cadastrada com tipo 'Produto'.",
        ),
    ],
    "composicaodoacaoproduto": [
        PrerequisiteSpec(table="doacaoproduto", label="Doação Produto", required=True),
        PrerequisiteSpec(table="produto", label="Produto", required=True),
    ],
    "repasse": [
        PrerequisiteSpec(
            table="crianca",
            label="Criança",
            required=True,
            reason="Todo repasse precisa estar vinculado a uma Criança.",
        ),
    ],
    "composicaorepasse": [
        PrerequisiteSpec(table="repasse", label="Repasse", required=True),
        PrerequisiteSpec(table="produto", label="Produto", required=True),
    ],
    "despesa": [
        PrerequisiteSpec(
            table="frente",
            label="Frente",
            required=True,
            reason="Toda despesa precisa estar vinculada a uma Frente.",
        ),
        PrerequisiteSpec(
            table="categoriadespesa",
            label="Categoria Despesa",
            required=True,
            reason="Toda despesa precisa de uma Categoria de Despesa.",
        ),
        PrerequisiteSpec(
            table="evento",
            label="Evento",
            required=False,
            reason="Opcional: vincule a despesa a um Evento.",
        ),
    ],
}


def is_direct_insert_blocked(table_name: str) -> bool:
    return table_name.lower() in NO_DIRECT_INSERT_TABLES


def get_direct_insert_alternatives(table_name: str) -> List[Tuple[str, str]]:
    return list(NO_DIRECT_INSERT_TABLES.get(table_name.lower(), []))


def get_pessoa_tipo_for_table(table_name: str) -> Optional[str]:
    return PESSOA_SPECIALIZATIONS.get(table_name.lower())


def is_column_mandatory(table_name: str, column_name: str, sql_is_nullable: bool) -> bool:
    """Retorna True se a coluna for obrigatória pelo SQL ou pelas regras de domínio."""
    if not sql_is_nullable:
        return True
    return column_name.lower() in MANDATORY_COLUMNS.get(table_name.lower(), set())


def get_fk_filter(table_name: str, column_name: str) -> Optional[FKFilterSpec]:
    """Retorna filtro de especialização de FK para (tabela, coluna), se aplicável."""
    return FK_FILTERS.get((table_name.lower(), column_name.lower()))


def get_table_prerequisites(table_name: str) -> List[PrerequisiteSpec]:
    """Retorna a lista de pré-requisitos definidos para a tabela."""
    return list(TABLE_PREREQUISITES.get(table_name.lower(), []))
