"""Valores dos tipos ENUM criados no banco (ver CREATE TYPE no script de criação).

A tela usa estas listas para montar os campos de seleção (ex.: comportamento
Bom/Ruim/Péssimo). Se algum CREATE TYPE mudar no banco, atualize aqui também.
"""

ENUMS = {
    "tipo_doacao_enum": ["Dinheiro", "Produto"],
    "tipo_produto_enum": ["Alimento", "Vestuario", "Brinquedo", "Limpeza", "Outro"],
    "tipo_pessoa_enum": ["Voluntário", "Criança", "Membro Familiar"],
    "status_aprovacao_enum": [
        "Aprovado",
        "Aguardando aprovação",
        "Aguardando comprovante criminal",
        "Rejeitado",
    ],
    "dia_semana_enum": ["Domingo", "Segunda", "Terça", "Quarta", "Quinta", "Sexta", "Sábado"],
    "tam_cima_enum": ["GG", "G", "M", "P", "PP"],
    "comportamento_enum": ["Bom", "Ruim", "Péssimo"],
}
