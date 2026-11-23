"""Regras de negócio do domínio: campos obrigatórios, filtros de FK e pré-requisitos por tabela."""

from __future__ import annotations

from dataclasses import dataclass, field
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

# Filtros de FK para especializações (ex: Voluntario só lista Pessoas do tipo 'Voluntário')
FK_FILTERS: Dict[Tuple[str, str], FKFilterSpec] = {
    ("voluntario", "cpf_pessoa"): FKFilterSpec("tipo_pessoa", "Voluntário"),
    ("crianca", "cpf_pessoa"): FKFilterSpec("tipo_pessoa", "Criança"),
    ("membrofamiliar", "cpf_pessoa"): FKFilterSpec("tipo_pessoa", "Membro Familiar"),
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
            table="pessoa",
            label="Pessoa (Voluntário)",
            required=True,
            filter_col="tipo_pessoa",
            filter_val="Voluntário",
            reason="Um voluntário precisa estar cadastrado como Pessoa do tipo 'Voluntário'.",
        ),
        PrerequisiteSpec(
            table="frente",
            label="Frente",
            required=True,
            reason="Todo voluntário precisa estar vinculado a uma Frente.",
        ),
    ],
    "crianca": [
        PrerequisiteSpec(
            table="pessoa",
            label="Pessoa (Criança)",
            required=True,
            filter_col="tipo_pessoa",
            filter_val="Criança",
            reason="Uma criança precisa estar cadastrada como Pessoa do tipo 'Criança'.",
        ),
        PrerequisiteSpec(
            table="frente",
            label="Frente",
            required=True,
            reason="Toda criança precisa estar vinculada a uma Frente.",
        ),
        PrerequisiteSpec(
            table="membrofamiliar",
            label="Membro Familiar",
            required=True,
            reason="Ao cadastrar uma criança é obrigatório vincular pelo menos 1 Membro Familiar.",
        ),
        PrerequisiteSpec(
            table="relacao",
            label="Relação Familiar",
            required=True,
            reason="É necessário existir ao menos um tipo de relação (ex: Mãe, Pai, Avó).",
        ),
    ],
    "membrofamiliar": [
        PrerequisiteSpec(
            table="pessoa",
            label="Pessoa (Membro Familiar)",
            required=True,
            filter_col="tipo_pessoa",
            filter_val="Membro Familiar",
            reason="Um membro familiar precisa estar cadastrado como Pessoa do tipo 'Membro Familiar'.",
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
