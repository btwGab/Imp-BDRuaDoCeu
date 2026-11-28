"""Página de Relatórios: editor SQL livre, execução direta no banco e biblioteca de SQLs salvos."""

from __future__ import annotations

import datetime
from typing import Any, Dict, List, Optional

from PyQt5.QtCore import Qt
from PyQt5.QtGui import QFont, QKeySequence
from PyQt5.QtWidgets import (
    QAbstractItemView,
    QFrame,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMessageBox,
    QPlainTextEdit,
    QPushButton,
    QShortcut,
    QSplitter,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from database import formatar_erro_pg
from database.relatorios import (
    carregar_consultas_salvas,
    executar_sql,
    salvar_consultas_salvas,
)
from ui.widgets import BaseSectionPage


def _fmt_val(v: Any) -> str:
    if v is None:
        return "NULL"
    if isinstance(v, bool):
        return "Sim" if v else "Não"
    if isinstance(v, (bytes, bytearray)):
        return f"[Binário {len(v)} B]"
    if isinstance(v, datetime.datetime):
        return v.strftime("%d/%m/%Y %H:%M")
    if isinstance(v, datetime.date):
        return v.strftime("%d/%m/%Y")
    return str(v)


class RelatoriosPage(BaseSectionPage):
    """Permite escrever, executar e salvar consultas SQL diretamente na tela de Relatórios."""

    def __init__(self, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self.consultas: List[Dict[str, str]] = carregar_consultas_salvas()
        self._build_ui()
        self._render_saved_list()

    def _build_ui(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(28, 22, 28, 20)
        root.setSpacing(14)

        # Cabeçalho
        head = QHBoxLayout()
        title_box = QVBoxLayout()
        title_box.setSpacing(2)
        title = QLabel("Relatórios SQL")
        title.setObjectName("pageTitle")
        sub = QLabel(
            "Escreva ou escolha uma consulta SQL salva para executar diretamente no PostgreSQL e visualizar o resultado."
        )
        sub.setObjectName("muted")
        title_box.addWidget(title)
        title_box.addWidget(sub)
        head.addLayout(title_box, 1)
        root.addLayout(head)

        splitter = QSplitter(Qt.Horizontal)
        splitter.setHandleWidth(8)

        # Painel esquerdo: Consultas Salvas
        left = QFrame()
        left.setObjectName("formSection")
        left.setMinimumWidth(250)
        left.setMaximumWidth(340)
        l_lay = QVBoxLayout(left)
        l_lay.setContentsMargins(14, 14, 14, 14)
        l_lay.setSpacing(10)

        l_head = QHBoxLayout()
        l_title = QLabel("Consultas salvas")
        l_title.setObjectName("sectionHeading")
        btn_new = QPushButton("+ Nova")
        btn_new.setObjectName("cardEditBtn")
        btn_new.clicked.connect(self._nova_consulta)
        l_head.addWidget(l_title, 1)
        l_head.addWidget(btn_new)
        l_lay.addLayout(l_head)

        self.saved_list = QListWidget()
        self.saved_list.itemSelectionChanged.connect(self._on_select_saved)
        self.saved_list.itemDoubleClicked.connect(lambda _: self.executar())
        l_lay.addWidget(self.saved_list, 1)

        btn_del_saved = QPushButton("Excluir consulta selecionada")
        btn_del_saved.setObjectName("cardDeleteBtn")
        btn_del_saved.clicked.connect(self._excluir_consulta_salva)
        l_lay.addWidget(btn_del_saved)

        splitter.addWidget(left)

        # Painel direito: Editor SQL + Resultado
        right = QWidget()
        r_lay = QVBoxLayout(right)
        r_lay.setContentsMargins(0, 0, 0, 0)
        r_lay.setSpacing(12)

        # Barra de nome + botões de ação
        top_controls = QHBoxLayout()
        top_controls.setSpacing(8)
        self.name_edit = QLineEdit()
        self.name_edit.setPlaceholderText("Nome para salvar esta consulta (ex: Fluxo de caixa)")

        self.save_btn = QPushButton("Salvar SQL")
        self.save_btn.clicked.connect(self._salvar_consulta)

        self.clear_btn = QPushButton("Limpar")
        self.clear_btn.clicked.connect(self._limpar_editor)

        self.run_btn = QPushButton("▶ Executar SQL (Ctrl+Enter)")
        self.run_btn.setObjectName("primaryBtn")
        self.run_btn.clicked.connect(self.executar)

        top_controls.addWidget(self.name_edit, 1)
        top_controls.addWidget(self.save_btn)
        top_controls.addWidget(self.clear_btn)
        top_controls.addWidget(self.run_btn)
        r_lay.addLayout(top_controls)

        # Editor de código SQL
        self.sql_editor = QPlainTextEdit()
        self.sql_editor.setPlaceholderText("Digite ou cole aqui sua consulta SQL (ex: SELECT * FROM Frente;)")
        mono = QFont("Consolas", 11)
        mono.setStyleHint(QFont.Monospace)
        self.sql_editor.setFont(mono)
        self.sql_editor.setMinimumHeight(170)

        # Tabela de resultados
        res_wrap = QWidget()
        res_lay = QVBoxLayout(res_wrap)
        res_lay.setContentsMargins(0, 0, 0, 0)
        res_lay.setSpacing(6)

        self.result_info = QLabel("Aguardando execução de uma consulta SQL.")
        self.result_info.setObjectName("muted")

        self.result_table = QTableWidget()
        self.result_table.setAlternatingRowColors(True)
        self.result_table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.result_table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.result_table.horizontalHeader().setStretchLastSection(True)
        self.result_table.horizontalHeader().setSectionResizeMode(QHeaderView.Interactive)
        self.result_table.verticalHeader().setDefaultSectionSize(32)

        res_lay.addWidget(self.result_info)
        res_lay.addWidget(self.result_table, 1)

        v_split = QSplitter(Qt.Vertical)
        v_split.addWidget(self.sql_editor)
        v_split.addWidget(res_wrap)
        v_split.setSizes([210, 340])
        r_lay.addWidget(v_split, 1)

        splitter.addWidget(right)
        splitter.setSizes([280, 820])
        root.addWidget(splitter, 1)

        QShortcut(QKeySequence("Ctrl+Return"), self, activated=self.executar)
        QShortcut(QKeySequence("Ctrl+Enter"), self, activated=self.executar)

    def _render_saved_list(self, select_index: Optional[int] = None) -> None:
        self.saved_list.blockSignals(True)
        self.saved_list.clear()
        for item in self.consultas:
            self.saved_list.addItem(QListWidgetItem(item["nome"]))
        self.saved_list.blockSignals(False)

        if select_index is not None and 0 <= select_index < self.saved_list.count():
            self.saved_list.setCurrentRow(select_index)
        elif self.saved_list.count() > 0 and not self.sql_editor.toPlainText().strip():
            self.saved_list.setCurrentRow(0)

    def _on_select_saved(self) -> None:
        row = self.saved_list.currentRow()
        if 0 <= row < len(self.consultas):
            item = self.consultas[row]
            self.name_edit.setText(item["nome"])
            self.sql_editor.setPlainText(item["sql"])

    def _nova_consulta(self) -> None:
        self.saved_list.clearSelection()
        self.name_edit.clear()
        self.sql_editor.clear()
        self.name_edit.setFocus()

    def _limpar_editor(self) -> None:
        self.sql_editor.clear()
        self.result_table.clear()
        self.result_table.setRowCount(0)
        self.result_table.setColumnCount(0)
        self.result_info.setText("Editor limpo.")

    def _salvar_consulta(self) -> None:
        nome = self.name_edit.text().strip()
        sql_txt = self.sql_editor.toPlainText().strip()
        if not nome:
            QMessageBox.warning(self, "Nome obrigatório", "Digite um nome para salvar a consulta.")
            self.name_edit.setFocus()
            return
        if not sql_txt:
            QMessageBox.warning(self, "SQL vazio", "Escreva o código SQL antes de salvar.")
            self.sql_editor.setFocus()
            return

        # Atualiza se já existe com mesmo nome, ou adiciona nova
        idx_existente = next(
            (i for i, c in enumerate(self.consultas) if c["nome"].lower() == nome.lower()),
            None,
        )
        if idx_existente is not None:
            self.consultas[idx_existente] = {"nome": nome, "sql": sql_txt}
            alvo = idx_existente
        else:
            self.consultas.append({"nome": nome, "sql": sql_txt})
            alvo = len(self.consultas) - 1

        salvar_consultas_salvas(self.consultas)
        self._render_saved_list(select_index=alvo)
        self.status_message.emit(f"Consulta '{nome}' salva com sucesso.")

    def _excluir_consulta_salva(self) -> None:
        row = self.saved_list.currentRow()
        if not (0 <= row < len(self.consultas)):
            return
        nome = self.consultas[row]["nome"]
        resp = QMessageBox.question(
            self,
            "Excluir consulta",
            f"Remover a consulta salva '{nome}'?",
            QMessageBox.Yes | QMessageBox.No,
            QMessageBox.No,
        )
        if resp != QMessageBox.Yes:
            return
        self.consultas.pop(row)
        salvar_consultas_salvas(self.consultas)
        self._render_saved_list()
        self.status_message.emit(f"Consulta '{nome}' removida.")

    def executar(self) -> None:
        sql_txt = self.sql_editor.toPlainText().strip()
        if not sql_txt:
            QMessageBox.information(self, "SQL vazio", "Digite uma consulta SQL para executar.")
            return
        try:
            colunas, linhas, _ms, resumo = executar_sql(sql_txt)
        except Exception as exc:
            self.result_info.setText("Erro ao executar consulta.")
            QMessageBox.critical(self, "Erro SQL", formatar_erro_pg(exc))
            return

        self.result_table.setUpdatesEnabled(False)
        self.result_table.setSortingEnabled(False)
        self.result_table.clear()
        self.result_table.setColumnCount(len(colunas))
        self.result_table.setRowCount(len(linhas))
        self.result_table.setHorizontalHeaderLabels(colunas)

        for r_idx, row in enumerate(linhas):
            for c_idx, val in enumerate(row):
                self.result_table.setItem(r_idx, c_idx, QTableWidgetItem(_fmt_val(val)))

        self.result_table.resizeColumnsToContents()
        for c_idx in range(len(colunas)):
            w = self.result_table.columnWidth(c_idx)
            self.result_table.setColumnWidth(c_idx, max(95, min(w + 20, 320)))

        self.result_table.setSortingEnabled(True)
        self.result_table.setUpdatesEnabled(True)
        self.result_info.setText(resumo)
        self.status_message.emit(resumo)
