"""
Interface principal PyQt5 para consultar e adicionar objetos no banco PostgreSQL.
"""

import sys
import time
from pathlib import Path
from typing import Any, Dict, List, Optional

from PyQt5.QtCore import Qt
from PyQt5.QtGui import QColor, QFont
from PyQt5.QtWidgets import (
    QApplication,
    QComboBox,
    QFrame,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QMainWindow,
    QMessageBox,
    QPushButton,
    QSplitter,
    QStatusBar,
    QTableWidget,
    QTableWidgetItem,
    QTreeWidget,
    QTreeWidgetItem,
    QVBoxLayout,
    QWidget,
)

from db import DatabaseManager, SERVICE_URI, format_pg_error
from schema import GROUP_ORDER, TABLES, TABLES_BY_NAME, TableSpec
from ui_dialogs import (
    AddRecordDialog,
    RowDetailDialog,
    SqlConsoleDialog,
    format_cell_value,
)


APP_STYLESHEET = """
QMainWindow, QDialog {
    background-color: #F4F6F9;
    color: #1E293B;
    font-family: "Segoe UI", Arial, sans-serif;
    font-size: 10pt;
}

#sidebar {
    background-color: #FFFFFF;
    border-right: 1px solid #E2E8F0;
}

#brandTitle {
    font-size: 13pt;
    font-weight: 700;
    color: #0F172A;
}

#brandSubtitle {
    font-size: 9pt;
    color: #64748B;
}

QTreeWidget {
    background-color: #FFFFFF;
    border: none;
    outline: 0;
    padding: 4px;
}

QTreeWidget::item {
    padding: 6px 8px;
    border-radius: 6px;
    color: #334155;
}

QTreeWidget::item:hover {
    background-color: #F1F5F9;
}

QTreeWidget::item:selected {
    background-color: #DBEAFE;
    color: #1D4ED8;
    font-weight: 600;
}

#headerCard, #toolbarCard, #tableCard {
    background-color: #FFFFFF;
    border: 1px solid #E2E8F0;
    border-radius: 10px;
}

#entityTitle {
    font-size: 15pt;
    font-weight: 700;
    color: #0F172A;
}

#tableBadge {
    background-color: #EEF2FF;
    color: #3730A3;
    border: 1px solid #C7D2FE;
    border-radius: 10px;
    padding: 2px 10px;
    font-family: "Consolas", monospace;
    font-size: 9pt;
    font-weight: 600;
}

#entityDesc {
    color: #475569;
    font-size: 9.5pt;
}

#dialogTitle {
    font-size: 13pt;
    font-weight: 700;
    color: #0F172A;
}

#dialogSubtitle {
    font-size: 9pt;
    color: #64748B;
}

#fkHintLabel {
    font-size: 8.5pt;
    color: #B45309;
}

#statusConnected {
    background-color: #DCFCE7;
    color: #166534;
    border: 1px solid #86EFAC;
    border-radius: 12px;
    padding: 4px 12px;
    font-weight: 600;
    font-size: 9pt;
}

#statusDisconnected {
    background-color: #FEE2E2;
    color: #991B1B;
    border: 1px solid #FCA5A5;
    border-radius: 12px;
    padding: 4px 12px;
    font-weight: 600;
    font-size: 9pt;
}

QLineEdit, QComboBox, QSpinBox, QDoubleSpinBox, QDateEdit, QDateTimeEdit, QPlainTextEdit {
    background-color: #FFFFFF;
    border: 1px solid #CBD5E1;
    border-radius: 6px;
    padding: 6px 8px;
    color: #0F172A;
}

QLineEdit:focus, QComboBox:focus, QSpinBox:focus, QDoubleSpinBox:focus,
QDateEdit:focus, QDateTimeEdit:focus, QPlainTextEdit:focus {
    border: 1.5px solid #2563EB;
}

QPushButton {
    background-color: #FFFFFF;
    border: 1px solid #CBD5E1;
    border-radius: 6px;
    padding: 6px 12px;
    color: #1E293B;
    font-weight: 500;
}

QPushButton:hover {
    background-color: #F8FAFC;
    border-color: #94A3B8;
}

QPushButton:disabled {
    color: #94A3B8;
    background-color: #F8FAFC;
}

QPushButton#primaryButton {
    background-color: #2563EB;
    border: 1px solid #1D4ED8;
    color: #FFFFFF;
    font-weight: 600;
}

QPushButton#primaryButton:hover {
    background-color: #1D4ED8;
}

QPushButton#dangerButton {
    background-color: #FFFFFF;
    border: 1px solid #FCA5A5;
    color: #B91C1C;
}

QPushButton#dangerButton:hover {
    background-color: #FEF2F2;
    border-color: #EF4444;
}

QTableWidget {
    background-color: #FFFFFF;
    alternate-background-color: #F8FAFC;
    gridline-color: #E2E8F0;
    border: none;
    selection-background-color: #DBEAFE;
    selection-color: #1E3A8A;
}

QHeaderView::section {
    background-color: #F1F5F9;
    color: #334155;
    padding: 7px 10px;
    border: none;
    border-bottom: 1px solid #CBD5E1;
    border-right: 1px solid #E2E8F0;
    font-weight: 600;
}

QStatusBar {
    background-color: #FFFFFF;
    border-top: 1px solid #E2E8F0;
    color: #475569;
}
"""


class MainWindow(QMainWindow):
    def __init__(self, db: Optional[DatabaseManager] = None):
        super().__init__()
        self.db = db or DatabaseManager(SERVICE_URI)
        self.current_table: TableSpec = TABLES[0]
        self._table_items: Dict[str, QTreeWidgetItem] = {}

        self.setWindowTitle("Gestor de Banco de Dados — Rua do Céu (PostgreSQL / PyQt5)")
        self.resize(1280, 780)
        self.setMinimumSize(960, 620)

        self._build_ui()
        self._populate_sidebar()
        self._select_table(TABLES[0].name, load_data=False)

        # Conecta e carrega a primeira entidade na inicialização
        self._check_connection(show_error_dialog=False)
        if self.db.is_connected():
            self.load_current_table()

    def _build_ui(self):
        central = QWidget()
        self.setCentralWidget(central)
        outer_layout = QHBoxLayout(central)
        outer_layout.setContentsMargins(0, 0, 0, 0)
        outer_layout.setSpacing(0)

        splitter = QSplitter(Qt.Horizontal)
        outer_layout.addWidget(splitter)

        # -------------------- PAINEL LATERAL --------------------
        sidebar = QWidget()
        sidebar.setObjectName("sidebar")
        sidebar.setMinimumWidth(250)
        sidebar.setMaximumWidth(340)
        side_layout = QVBoxLayout(sidebar)
        side_layout.setContentsMargins(14, 16, 14, 14)
        side_layout.setSpacing(10)

        brand = QLabel("Banco de Dados")
        brand.setObjectName("brandTitle")
        brand_sub = QLabel("Consulta e Cadastro de Entidades")
        brand_sub.setObjectName("brandSubtitle")
        side_layout.addWidget(brand)
        side_layout.addWidget(brand_sub)

        self.sidebar_filter = QLineEdit()
        self.sidebar_filter.setPlaceholderText("Filtrar entidade...")
        self.sidebar_filter.setClearButtonEnabled(True)
        self.sidebar_filter.textChanged.connect(self._filter_sidebar)
        side_layout.addWidget(self.sidebar_filter)

        self.entity_tree = QTreeWidget()
        self.entity_tree.setHeaderHidden(True)
        self.entity_tree.setIndentation(14)
        self.entity_tree.itemClicked.connect(self._on_tree_item_clicked)
        side_layout.addWidget(self.entity_tree, 1)

        btn_sql = QPushButton("Consulta SQL Livre")
        btn_sql.clicked.connect(self._open_sql_console)
        side_layout.addWidget(btn_sql)

        btn_schema = QPushButton("Criar/Validar Tabelas (specs.txt)")
        btn_schema.setToolTip("Executa CREATE TABLE IF NOT EXISTS a partir de specs.txt")
        btn_schema.clicked.connect(self._apply_specs_schema)
        side_layout.addWidget(btn_schema)

        splitter.addWidget(sidebar)

        # -------------------- ÁREA PRINCIPAL --------------------
        main_pane = QWidget()
        main_layout = QVBoxLayout(main_pane)
        main_layout.setContentsMargins(18, 16, 18, 14)
        main_layout.setSpacing(12)

        # Card de cabeçalho
        header_card = QFrame()
        header_card.setObjectName("headerCard")
        header_layout = QHBoxLayout(header_card)
        header_layout.setContentsMargins(16, 12, 16, 12)
        header_layout.setSpacing(12)

        title_col = QVBoxLayout()
        title_col.setSpacing(4)
        title_row = QHBoxLayout()
        title_row.setSpacing(10)

        self.lbl_entity_title = QLabel()
        self.lbl_entity_title.setObjectName("entityTitle")
        self.lbl_table_badge = QLabel()
        self.lbl_table_badge.setObjectName("tableBadge")

        title_row.addWidget(self.lbl_entity_title)
        title_row.addWidget(self.lbl_table_badge)
        title_row.addStretch(1)

        self.lbl_entity_desc = QLabel()
        self.lbl_entity_desc.setObjectName("entityDesc")
        self.lbl_entity_desc.setWordWrap(True)

        title_col.addLayout(title_row)
        title_col.addWidget(self.lbl_entity_desc)
        header_layout.addLayout(title_col, 1)

        conn_col = QHBoxLayout()
        conn_col.setSpacing(8)
        self.lbl_conn_status = QLabel("Conectando...")
        self.lbl_conn_status.setObjectName("statusDisconnected")
        self.btn_reconnect = QPushButton("Reconectar")
        self.btn_reconnect.clicked.connect(self._on_reconnect_clicked)
        conn_col.addWidget(self.lbl_conn_status)
        conn_col.addWidget(self.btn_reconnect)
        header_layout.addLayout(conn_col)

        main_layout.addWidget(header_card)

        # Card de busca e ações
        toolbar_card = QFrame()
        toolbar_card.setObjectName("toolbarCard")
        tb_outer = QVBoxLayout(toolbar_card)
        tb_outer.setContentsMargins(14, 10, 14, 10)
        tb_outer.setSpacing(10)

        search_row = QHBoxLayout()
        search_row.setSpacing(8)

        self.search_input = QLineEdit()
        self.search_input.setPlaceholderText("Pesquisar registros nesta entidade...")
        self.search_input.setClearButtonEnabled(True)
        self.search_input.returnPressed.connect(self.load_current_table)

        self.col_filter_combo = QComboBox()
        self.col_filter_combo.setMinimumWidth(170)

        self.limit_combo = QComboBox()
        self.limit_combo.addItem("Até 100", 100)
        self.limit_combo.addItem("Até 500", 500)
        self.limit_combo.addItem("Até 1000", 1000)
        self.limit_combo.addItem("Todos", 0)
        self.limit_combo.setCurrentIndex(1)
        self.limit_combo.currentIndexChanged.connect(lambda _: self.load_current_table())

        btn_search = QPushButton("Consultar")
        btn_search.clicked.connect(self.load_current_table)

        btn_clear_search = QPushButton("Limpar")
        btn_clear_search.clicked.connect(self._clear_search)

        search_row.addWidget(self.search_input, 1)
        search_row.addWidget(self.col_filter_combo)
        search_row.addWidget(self.limit_combo)
        search_row.addWidget(btn_search)
        search_row.addWidget(btn_clear_search)
        tb_outer.addLayout(search_row)

        actions_row = QHBoxLayout()
        actions_row.setSpacing(8)

        self.btn_add = QPushButton("+ Adicionar Novo")
        self.btn_add.setObjectName("primaryButton")
        self.btn_add.clicked.connect(self._open_add_dialog)

        self.btn_refresh = QPushButton("Atualizar")
        self.btn_refresh.clicked.connect(self.load_current_table)

        self.btn_details = QPushButton("Ver Detalhes")
        self.btn_details.setEnabled(False)
        self.btn_details.clicked.connect(self._open_details_dialog)

        self.btn_delete = QPushButton("Excluir Selecionado")
        self.btn_delete.setObjectName("dangerButton")
        self.btn_delete.setEnabled(False)
        self.btn_delete.clicked.connect(self._delete_selected_row)

        self.lbl_count = QLabel("0 registros")
        self.lbl_count.setObjectName("dialogSubtitle")

        actions_row.addWidget(self.btn_add)
        actions_row.addWidget(self.btn_refresh)
        actions_row.addWidget(self.btn_details)
        actions_row.addWidget(self.btn_delete)
        actions_row.addStretch(1)
        actions_row.addWidget(self.lbl_count)
        tb_outer.addLayout(actions_row)

        main_layout.addWidget(toolbar_card)

        # Card da tabela
        table_card = QFrame()
        table_card.setObjectName("tableCard")
        table_layout = QVBoxLayout(table_card)
        table_layout.setContentsMargins(1, 1, 1, 1)

        self.table_widget = QTableWidget()
        self.table_widget.setEditTriggers(QTableWidget.NoEditTriggers)
        self.table_widget.setSelectionBehavior(QTableWidget.SelectRows)
        self.table_widget.setSelectionMode(QTableWidget.SingleSelection)
        self.table_widget.setAlternatingRowColors(True)
        self.table_widget.setSortingEnabled(True)
        self.table_widget.verticalHeader().setVisible(False)
        self.table_widget.itemSelectionChanged.connect(self._on_selection_changed)
        self.table_widget.cellDoubleClicked.connect(lambda _r, _c: self._open_details_dialog())

        table_layout.addWidget(self.table_widget)
        main_layout.addWidget(table_card, 1)

        splitter.addWidget(main_pane)
        splitter.setSizes([270, 1010])

        # Barra de status
        self.status_bar = QStatusBar()
        self.setStatusBar(self.status_bar)
        self.status_bar.showMessage("Pronto.")

    def _populate_sidebar(self):
        self.entity_tree.clear()
        self._table_items.clear()

        groups: Dict[str, QTreeWidgetItem] = {}
        group_font = QFont()
        group_font.setBold(True)

        for group_name in GROUP_ORDER:
            g_item = QTreeWidgetItem([group_name])
            g_item.setFont(0, group_font)
            g_item.setFlags(g_item.flags() & ~Qt.ItemIsSelectable)
            g_item.setForeground(0, QColor("#475569"))
            self.entity_tree.addTopLevelItem(g_item)
            groups[group_name] = g_item

        for table in TABLES:
            parent_item = groups[table.group]
            child = QTreeWidgetItem([table.title])
            child.setData(0, Qt.UserRole, table.name)
            child.setToolTip(0, f"Tabela SQL: {table.name}\n{table.description}")
            parent_item.addChild(child)
            self._table_items[table.name] = child

        self.entity_tree.expandAll()

    def _filter_sidebar(self, text: str):
        needle = text.strip().lower()
        for i in range(self.entity_tree.topLevelItemCount()):
            group_item = self.entity_tree.topLevelItem(i)
            any_visible = False
            for j in range(group_item.childCount()):
                child = group_item.child(j)
                table_name = child.data(0, Qt.UserRole)
                spec = TABLES_BY_NAME[table_name]
                matches = (
                    not needle
                    or needle in spec.title.lower()
                    or needle in spec.name.lower()
                )
                child.setHidden(not matches)
                if matches:
                    any_visible = True
            group_item.setHidden(not any_visible)

    def _on_tree_item_clicked(self, item: QTreeWidgetItem, _column: int):
        table_name = item.data(0, Qt.UserRole)
        if table_name:
            self._select_table(table_name, load_data=True)

    def _select_table(self, table_name: str, load_data: bool = True):
        table = TABLES_BY_NAME[table_name]
        self.current_table = table

        item = self._table_items.get(table_name)
        if item is not None:
            self.entity_tree.setCurrentItem(item)

        self.lbl_entity_title.setText(table.title)
        self.lbl_table_badge.setText(f"tabela: {table.name}")
        self.lbl_entity_desc.setText(table.description)

        self.search_input.blockSignals(True)
        self.search_input.clear()
        self.search_input.blockSignals(False)

        self.col_filter_combo.clear()
        self.col_filter_combo.addItem("Todas as colunas", None)
        for col in table.columns:
            if col.sql_type != "bytea":
                self.col_filter_combo.addItem(col.label, col.name)

        if load_data:
            self.load_current_table()

    def _update_conn_badge(self, connected: bool):
        if connected:
            self.lbl_conn_status.setText("● Conectado (Aiven)")
            self.lbl_conn_status.setObjectName("statusConnected")
        else:
            self.lbl_conn_status.setText("● Desconectado")
            self.lbl_conn_status.setObjectName("statusDisconnected")
        # Força recálculo de QSS após troca de objectName
        self.lbl_conn_status.style().unpolish(self.lbl_conn_status)
        self.lbl_conn_status.style().polish(self.lbl_conn_status)

    def _check_connection(self, show_error_dialog: bool = True) -> bool:
        try:
            self.db.connect()
            self._update_conn_badge(True)
            self.status_bar.showMessage("Conectado ao PostgreSQL (Aiven).")
            return True
        except Exception as exc:
            self._update_conn_badge(False)
            self.status_bar.showMessage("Falha na conexão com o banco de dados.")
            if show_error_dialog:
                QMessageBox.critical(self, "Erro de Conexão", format_pg_error(exc))
            return False

    def _on_reconnect_clicked(self):
        self.db.close()
        if self._check_connection(show_error_dialog=True):
            self.load_current_table()

    def _clear_search(self):
        self.search_input.clear()
        self.col_filter_combo.setCurrentIndex(0)
        self.load_current_table()

    def load_current_table(self):
        table = self.current_table
        search_text = self.search_input.text()
        search_col = self.col_filter_combo.currentData()
        limit_val = self.limit_combo.currentData()
        limit = limit_val if limit_val else None

        start = time.perf_counter()
        QApplication.setOverrideCursor(Qt.WaitCursor)
        try:
            _col_names, rows = self.db.fetch_rows(
                table,
                search_text=search_text,
                search_column=search_col,
                limit=limit,
            )
            self._update_conn_badge(True)
        except Exception as exc:
            QApplication.restoreOverrideCursor()
            self._update_conn_badge(self.db.is_connected())
            self.table_widget.setRowCount(0)
            self.lbl_count.setText("0 registros")
            QMessageBox.critical(
                self,
                f"Erro ao consultar {table.title}",
                format_pg_error(exc),
            )
            return
        finally:
            if QApplication.overrideCursor() is not None:
                QApplication.restoreOverrideCursor()

        elapsed_ms = (time.perf_counter() - start) * 1000.0
        self._render_table(table, rows)
        self.lbl_count.setText(
            f"{len(rows)} registro" if len(rows) == 1 else f"{len(rows)} registros"
        )
        self.status_bar.showMessage(
            f"Tabela '{table.name}' consultada em {elapsed_ms:.0f} ms ({len(rows)} linha(s))."
        )

    def _render_table(self, table: TableSpec, rows: List[tuple]):
        self.table_widget.setSortingEnabled(False)
        self.table_widget.clear()
        self.table_widget.setColumnCount(len(table.columns))
        self.table_widget.setHorizontalHeaderLabels([c.label for c in table.columns])
        self.table_widget.setRowCount(len(rows))

        pk_indices = [idx for idx, c in enumerate(table.columns) if c.is_pk]

        for r_idx, row in enumerate(rows):
            pk_dict = {table.columns[idx].name: row[idx] for idx in pk_indices}
            for c_idx, col in enumerate(table.columns):
                raw_val = row[c_idx]
                display = format_cell_value(col, raw_val)
                item = QTableWidgetItem(display)
                if raw_val is None:
                    item.setForeground(QColor("#94A3B8"))
                if col.sql_type in ("serial", "int", "numeric"):
                    item.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)
                if c_idx == 0:
                    item.setData(Qt.UserRole, pk_dict)
                self.table_widget.setItem(r_idx, c_idx, item)

        header = self.table_widget.horizontalHeader()
        header.setSectionResizeMode(QHeaderView.ResizeToContents)
        header.setStretchLastSection(True)
        self.table_widget.setSortingEnabled(True)
        self._on_selection_changed()

    def _selected_pk(self) -> Optional[Dict[str, Any]]:
        row_idx = self.table_widget.currentRow()
        if row_idx < 0:
            return None
        first_item = self.table_widget.item(row_idx, 0)
        if first_item is None:
            return None
        return first_item.data(Qt.UserRole)

    def _on_selection_changed(self):
        has_sel = self._selected_pk() is not None
        self.btn_details.setEnabled(has_sel)
        self.btn_delete.setEnabled(has_sel)

    def _open_add_dialog(self):
        dlg = AddRecordDialog(self.current_table, self.db, self)
        if dlg.exec_() == AddRecordDialog.Accepted:
            self.load_current_table()
            pk_info = f" (PK: {dlg.inserted_pk})" if dlg.inserted_pk else ""
            self.status_bar.showMessage(
                f"Novo registro adicionado em '{self.current_table.title}'{pk_info}."
            )

    def _open_details_dialog(self):
        pk = self._selected_pk()
        if not pk:
            return
        QApplication.setOverrideCursor(Qt.WaitCursor)
        try:
            row_data = self.db.fetch_single_row(self.current_table, pk)
        except Exception as exc:
            QApplication.restoreOverrideCursor()
            QMessageBox.critical(self, "Erro ao carregar detalhes", format_pg_error(exc))
            return
        finally:
            if QApplication.overrideCursor() is not None:
                QApplication.restoreOverrideCursor()

        if row_data is None:
            QMessageBox.information(
                self,
                "Registro não encontrado",
                "Este registro pode ter sido removido do banco de dados.",
            )
            self.load_current_table()
            return

        dlg = RowDetailDialog(self.current_table, row_data, self)
        dlg.exec_()

    def _delete_selected_row(self):
        pk = self._selected_pk()
        if not pk:
            return

        pk_desc = ", ".join(f"{k} = {v}" for k, v in pk.items())
        reply = QMessageBox.question(
            self,
            "Confirmar exclusão",
            f"Deseja realmente excluir o registro de '{self.current_table.title}'?\n\n{pk_desc}",
            QMessageBox.Yes | QMessageBox.No,
            QMessageBox.No,
        )
        if reply != QMessageBox.Yes:
            return

        try:
            self.db.delete_row(self.current_table, pk)
        except Exception as exc:
            QMessageBox.critical(self, "Erro ao excluir", format_pg_error(exc))
            return

        self.load_current_table()
        self.status_bar.showMessage(
            f"Registro ({pk_desc}) excluído de '{self.current_table.title}'."
        )

    def _open_sql_console(self):
        dlg = SqlConsoleDialog(self.db, self)
        dlg.exec_()

    def _apply_specs_schema(self):
        specs_path = Path(__file__).resolve().parent / "specs.txt"
        if not specs_path.exists():
            QMessageBox.warning(
                self, "Arquivo não encontrado", f"Não foi possível localizar:\n{specs_path}"
            )
            return

        reply = QMessageBox.question(
            self,
            "Criar/Validar Tabelas",
            "Deseja executar o script specs.txt (CREATE TABLE IF NOT EXISTS) no banco?\n\n"
            "Tabelas já existentes não serão apagadas.",
            QMessageBox.Yes | QMessageBox.No,
            QMessageBox.Yes,
        )
        if reply != QMessageBox.Yes:
            return

        QApplication.setOverrideCursor(Qt.WaitCursor)
        try:
            self.db.apply_schema_file(specs_path)
            self._update_conn_badge(True)
        except Exception as exc:
            QApplication.restoreOverrideCursor()
            QMessageBox.critical(self, "Erro ao aplicar specs.txt", format_pg_error(exc))
            return
        finally:
            if QApplication.overrideCursor() is not None:
                QApplication.restoreOverrideCursor()

        QMessageBox.information(
            self,
            "Schema validado",
            "Todas as tabelas definidas em specs.txt foram criadas/validadas com sucesso!",
        )
        self.load_current_table()

    def closeEvent(self, event):
        self.db.close()
        super().closeEvent(event)


def run_app():
    QApplication.setAttribute(Qt.AA_EnableHighDpiScaling, True)
    QApplication.setAttribute(Qt.AA_UseHighDpiPixmaps, True)
    app = QApplication(sys.argv)
    app.setStyleSheet(APP_STYLESHEET)
    window = MainWindow()
    window.show()
    sys.exit(app.exec_())


if __name__ == "__main__":
    run_app()
