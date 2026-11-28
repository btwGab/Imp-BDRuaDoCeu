"""Tela inicial no estilo visual Rua do Céu (grade 3x3 adaptada para PC)."""

from __future__ import annotations

from typing import Optional

from PyQt5.QtCore import Qt, pyqtSignal
from PyQt5.QtWidgets import QGridLayout, QLabel, QVBoxLayout, QWidget

from ui.widgets import DashboardTile, make_scroll_area


class HomePage(QWidget):
    """Menu principal com os 6 cards do protótipo + Frentes, Produtos e Repasses."""

    section_selected = pyqtSignal(str)

    def __init__(self, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)

        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)

        content = QWidget()
        v = QVBoxLayout(content)
        v.setContentsMargins(40, 36, 40, 40)
        v.setSpacing(24)
        v.setAlignment(Qt.AlignTop | Qt.AlignHCenter)

        container = QWidget()
        container.setMaximumWidth(880)
        c_layout = QVBoxLayout(container)
        c_layout.setContentsMargins(0, 0, 0, 0)
        c_layout.setSpacing(8)

        titulo = QLabel("Olá! Bem-vindo ao Rua do Céu")
        titulo.setObjectName("heroTitle")

        subtitulo = QLabel("Qual ação quer executar?")
        subtitulo.setObjectName("heroSubtitle")

        c_layout.addWidget(titulo)
        c_layout.addWidget(subtitulo)
        c_layout.addSpacing(18)

        # Grade 3x3 com os 6 cards exatos do protótipo + 3 cards auxiliares essenciais
        grid = QGridLayout()
        grid.setHorizontalSpacing(18)
        grid.setVerticalSpacing(18)

        tiles = [
            ("criancas", "Crianças", "Crianças, familiares e relações", "#E89D00", "crianca"),
            ("voluntarios", "Voluntários", "Equipe e disponibilidades", "#009900", "voluntario"),
            ("doacoes", "Doações", "Dinheiro e produtos doados", "#D61414", "doacao"),
            ("eventos", "Eventos", "Escalação, pauta e despesas", "#F00078", "evento"),
            ("despesas", "Despesas", "Lançamentos e categorias", "#00A2F3", "despesa"),
            ("relatorios", "Relatórios", "Executar e salvar consultas SQL", "#9000C8", "relatorio"),
            ("frentes", "Frentes", "Unidades e dados bancários", "#EA580C", "frente"),
            ("produtos", "Produtos", "Estoque, alimentos, roupas...", "#0D9488", "produto"),
            ("repasses", "Repasses", "Entregas para crianças com saldo", "#4F46E5", "repasse"),
        ]

        for idx, (key, title, sub, color, icon) in enumerate(tiles):
            tile = DashboardTile(title, sub, color, icon)
            tile.clicked.connect(lambda _checked=False, k=key: self.section_selected.emit(k))
            grid.addWidget(tile, idx // 3, idx % 3)

        c_layout.addLayout(grid)
        v.addWidget(container)
        outer.addWidget(make_scroll_area(content))
