"""Janela principal do sistema Rua do Céu (PyQt5 + PostgreSQL Aiven)."""

from __future__ import annotations

from typing import Dict, Optional

from PyQt5.QtCore import QSettings, Qt, QTimer
from PyQt5.QtWidgets import (
    QApplication,
    QFrame,
    QHBoxLayout,
    QLabel,
    QMainWindow,
    QMessageBox,
    QPushButton,
    QSizePolicy,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from database import db, formatar_erro_pg
from ui.criancas_page import CriancasPage
from ui.despesas_page import DespesasPage
from ui.doacoes_page import DoacoesPage
from ui.eventos_page import EventosPage
from ui.frentes_page import FrentesPage
from ui.home_page import HomePage
from ui.produtos_page import ProdutosPage
from ui.relatorios_page import RelatoriosPage
from ui.repasses_page import RepassesPage
from ui.theme import ThemeSwitch, apply_app_theme
from ui.voluntarios_page import VoluntariosPage
from ui.widgets import BaseSectionPage, RuaDoCeuLogo


class AppWindow(QMainWindow):
    """Aplicação desktop Rua do Céu com navegação estilo protótipo adaptada para PC."""

    def __init__(self, auto_connect: bool = True) -> None:
        super().__init__()
        self.settings = QSettings("RuaDoCeu", "GestaoAivenPG")
        self.dark_mode: bool = self.settings.value("ui/dark_mode", False, type=bool)
        self._pages: Dict[str, BaseSectionPage] = {}
        self._current_key: str = "home"

        self.setWindowTitle("Rua do Céu — Gestão do Banco de Dados")
        self.resize(1240, 780)
        self.setMinimumSize(980, 640)

        self._build_ui()
        self._apply_theme(self.dark_mode)

        if auto_connect:
            QTimer.singleShot(0, self._conectar_banco)

    def _build_ui(self) -> None:
        central = QWidget()
        self.setCentralWidget(central)
        root = QVBoxLayout(central)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        # Barra superior estilo Rua do Céu
        top_bar = QFrame()
        top_bar.setObjectName("topBar")
        top_bar.setFixedHeight(66)
        tb = QHBoxLayout(top_bar)
        tb.setContentsMargins(24, 8, 24, 8)
        tb.setSpacing(14)

        self.back_btn = QPushButton("‹  Início")
        self.back_btn.setObjectName("ghostBlueBtn")
        self.back_btn.setCursor(Qt.PointingHandCursor)
        self.back_btn.clicked.connect(self._on_back_clicked)
        self.back_btn.setVisible(False)

        self.logo = RuaDoCeuLogo()
        self.logo.clicked.connect(self.go_home)

        self.conn_badge = QLabel("Conectando...")
        self.conn_badge.setObjectName("statusDisconnected")
        self.conn_badge.setSizePolicy(QSizePolicy.Fixed, QSizePolicy.Fixed)
        self.conn_badge.setFixedHeight(28)

        self.theme_lbl = QLabel("Claro")
        self.theme_lbl.setObjectName("muted")
        self.theme_switch = ThemeSwitch(checked=self.dark_mode)
        self.theme_switch.toggled.connect(self._on_theme_toggled)

        self.exit_btn = QPushButton("↪ Sair")
        self.exit_btn.setObjectName("ghostBlueBtn")
        self.exit_btn.setCursor(Qt.PointingHandCursor)
        self.exit_btn.clicked.connect(self.close)

        tb.addWidget(self.back_btn)
        tb.addWidget(self.logo)
        tb.addSpacing(8)
        tb.addWidget(self.conn_badge)
        tb.addStretch()
        tb.addWidget(self.theme_lbl)
        tb.addWidget(self.theme_switch)
        tb.addSpacing(10)
        tb.addWidget(self.exit_btn)
        root.addWidget(top_bar)

        # Pilha principal de telas
        self.stack = QStackedWidget()

        # Tela 0: Aviso offline / reconexão
        offline_page = QWidget()
        ol = QVBoxLayout(offline_page)
        ol.setAlignment(Qt.AlignCenter)
        card = QFrame()
        card.setObjectName("formSection")
        card.setMaximumWidth(480)
        cl = QVBoxLayout(card)
        cl.setContentsMargins(32, 32, 32, 32)
        cl.setSpacing(14)
        cl.setAlignment(Qt.AlignCenter)
        t = QLabel("Conectando ao Aiven PostgreSQL")
        t.setObjectName("sectionHeading")
        t.setAlignment(Qt.AlignCenter)
        self.offline_desc = QLabel(
            "Aguarde enquanto o sistema conecta automaticamente ao banco de dados."
        )
        self.offline_desc.setObjectName("muted")
        self.offline_desc.setWordWrap(True)
        self.offline_desc.setAlignment(Qt.AlignCenter)
        self.retry_btn = QPushButton("Tentar Reconectar")
        self.retry_btn.setObjectName("primaryBtn")
        self.retry_btn.clicked.connect(self._conectar_banco)
        cl.addWidget(t)
        cl.addWidget(self.offline_desc)
        cl.addWidget(self.retry_btn)
        ol.addWidget(card)
        self.offline_page = offline_page
        self.stack.addWidget(offline_page)

        # Tela 1: Home (grade 3x3)
        self.home_page = HomePage()
        self.home_page.section_selected.connect(self.open_section)
        self.stack.addWidget(self.home_page)

        # Telas de seção
        section_classes = {
            "criancas": CriancasPage,
            "voluntarios": VoluntariosPage,
            "doacoes": DoacoesPage,
            "eventos": EventosPage,
            "despesas": DespesasPage,
            "relatorios": RelatoriosPage,
            "frentes": FrentesPage,
            "produtos": ProdutosPage,
            "repasses": RepassesPage,
        }
        for key, cls in section_classes.items():
            page = cls()
            page.navigate_to.connect(self.open_section)
            page.status_message.connect(self.statusBar().showMessage)
            self._pages[key] = page
            self.stack.addWidget(page)

        root.addWidget(self.stack, 1)
        self.statusBar().showMessage("Iniciando sistema Rua do Céu...")

    def _on_theme_toggled(self, checked: bool) -> None:
        self.dark_mode = checked
        self.settings.setValue("ui/dark_mode", checked)
        self._apply_theme(checked)

    def _apply_theme(self, dark_mode: bool) -> None:
        app = QApplication.instance()
        if app is not None:
            apply_app_theme(app, dark_mode)
        self.theme_lbl.setText("Escuro" if dark_mode else "Claro")

    def _conectar_banco(self) -> None:
        self.statusBar().showMessage("Conectando ao banco de dados Aiven...")
        QApplication.setOverrideCursor(Qt.WaitCursor)
        QApplication.processEvents()
        try:
            db.conectar()
            self._atualizar_badge_conexao()
            self.go_home()
            self.statusBar().showMessage(f"Conectado a {db.dbname}@{db.host}.")
        except Exception as exc:
            self._atualizar_badge_conexao()
            self.offline_desc.setText(
                f"Não foi possível conectar ao banco de dados:\n\n{formatar_erro_pg(exc)}"
            )
            self.stack.setCurrentWidget(self.offline_page)
            self.statusBar().showMessage("Erro ao conectar ao Aiven.")
            QMessageBox.warning(
                self,
                "Falha na conexão",
                f"Não foi possível conectar ao Aiven:\n\n{formatar_erro_pg(exc)}",
            )
        finally:
            QApplication.restoreOverrideCursor()

    def _atualizar_badge_conexao(self) -> None:
        if db.conectado:
            self.conn_badge.setText(f"● Conectado ({db.dbname})")
            self.conn_badge.setObjectName("statusConnected")
        else:
            self.conn_badge.setText("● Desconectado")
            self.conn_badge.setObjectName("statusDisconnected")
        self.conn_badge.style().unpolish(self.conn_badge)
        self.conn_badge.style().polish(self.conn_badge)

    def go_home(self) -> None:
        if not db.conectado:
            self.stack.setCurrentWidget(self.offline_page)
            self.back_btn.setVisible(False)
            return
        self._current_key = "home"
        self.stack.setCurrentWidget(self.home_page)
        self.back_btn.setVisible(False)
        self.statusBar().showMessage("Menu principal — escolha uma ação.")

    def _on_back_clicked(self) -> None:
        page = self._pages.get(self._current_key)
        if page is not None and hasattr(page, "is_in_form") and page.is_in_form():
            page.leave_form()
            return
        self.go_home()

    def open_section(self, key: str) -> None:
        if not db.conectado:
            QMessageBox.warning(self, "Sem conexão", "Conecte-se ao banco de dados primeiro.")
            return
        page = self._pages.get(key)
        if page is None:
            return
        self._current_key = key
        if hasattr(page, "leave_form"):
            page.leave_form()
        self.stack.setCurrentWidget(page)
        self.back_btn.setVisible(True)
        QApplication.setOverrideCursor(Qt.WaitCursor)
        QApplication.processEvents()
        try:
            page.refresh_data()
        finally:
            QApplication.restoreOverrideCursor()

    def closeEvent(self, event) -> None:
        db.desconectar()
        super().closeEvent(event)
