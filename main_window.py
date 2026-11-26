"""Janela principal do gerenciador PostgreSQL (Aiven) em PyQt5."""

from __future__ import annotations

import datetime
import os
from typing import Any, Dict, List, Optional, Tuple

from PyQt5.QtCore import QSettings, Qt, QTimer
from PyQt5.QtGui import QColor, QFont, QKeySequence
from PyQt5.QtWidgets import (
    QAbstractItemView,
    QApplication,
    QFrame,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMainWindow,
    QMenu,
    QMessageBox,
    QPushButton,
    QShortcut,
    QSplitter,
    QStackedWidget,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from db import (
    ConnectionConfig,
    DatabaseManager,
    PrerequisiteStatus,
    TableSchema,
    format_pg_error,
)
from dialogs import RecordDialog
from domain_rules import (
    PRODUTO_SPECIALIZATION_LINKS,
    get_direct_insert_alternatives,
    get_pessoa_tipo_for_table,
    get_produto_tipo_for_table,
    is_direct_insert_blocked,
)
from themes import ThemeSwitch, apply_app_theme


def _format_cell_display(value: Any) -> Tuple[str, bool]:
    """Formata um valor vindo do PostgreSQL para exibição na tabela. Retorna (texto, is_null)."""
    if value is None:
        return "NULL", True
    if isinstance(value, bool):
        return ("Sim" if value else "Não"), False
    if isinstance(value, (bytes, bytearray, memoryview)):
        size = len(value)
        if size < 1024:
            return f"[Binário · {size} B]", False
        return f"[Binário · {size / 1024:.1f} KB]", False
    if isinstance(value, datetime.datetime):
        return value.strftime("%Y-%m-%d %H:%M:%S"), False
    if isinstance(value, datetime.date):
        return value.strftime("%Y-%m-%d"), False
    if isinstance(value, datetime.time):
        return value.strftime("%H:%M:%S"), False
    return str(value), False


class MainWindow(QMainWindow):
    """Interface principal para explorar tabelas, visualizar pré-requisitos e realizar CRUD."""

    def __init__(self, auto_connect: bool = True) -> None:
        super().__init__()
        self.db = DatabaseManager()
        self.settings = QSettings("AivenPGManager", "BancoDadosApp")

        self.current_table: Optional[str] = None
        self.current_schema: Optional[TableSchema] = None
        self.current_prerequisites: List[PrerequisiteStatus] = []
        self.all_tables: List[Tuple[str, int]] = []
        self.dark_mode: bool = self.settings.value("ui/dark_mode", False, type=bool)

        self.setWindowTitle("Aiven PostgreSQL Manager")
        self.resize(1280, 780)
        self.setMinimumSize(980, 600)

        self._build_ui()
        self._setup_shortcuts()
        self._apply_theme(self.dark_mode)
        self._update_connection_ui()

        env_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), ".env")
        self._env_config = ConnectionConfig.from_env(env_path)

        if auto_connect and self._env_config.host:
            QTimer.singleShot(0, self._auto_connect)

    def _build_ui(self) -> None:
        central = QWidget()
        self.setCentralWidget(central)
        main_layout = QVBoxLayout(central)
        main_layout.setContentsMargins(0, 0, 0, 0)
        main_layout.setSpacing(0)

        # Barra superior global
        top_bar = QFrame()
        top_bar.setObjectName("topBar")
        top_layout = QHBoxLayout(top_bar)
        top_layout.setContentsMargins(18, 10, 18, 10)
        top_layout.setSpacing(12)

        app_title = QLabel("Aiven PostgreSQL Manager")
        app_title.setObjectName("appTitle")
        top_layout.addWidget(app_title)

        self.conn_badge = QLabel("Desconectado")
        self.conn_badge.setObjectName("statusDisconnected")
        top_layout.addWidget(self.conn_badge)

        top_layout.addStretch()

        self.theme_label = QLabel("Tema Claro")
        self.theme_label.setObjectName("subtitle")
        self.theme_switch = ThemeSwitch(checked=self.dark_mode)
        self.theme_switch.toggled.connect(self._on_theme_toggled)

        top_layout.addWidget(self.theme_label)
        top_layout.addWidget(self.theme_switch)

        main_layout.addWidget(top_bar)

        # Splitter principal
        splitter = QSplitter(Qt.Horizontal)
        splitter.setHandleWidth(1)

        # ---------------- SIDEBAR ----------------
        sidebar = QFrame()
        sidebar.setObjectName("sidebar")
        sidebar.setMinimumWidth(240)
        sidebar.setMaximumWidth(360)
        sb_layout = QVBoxLayout(sidebar)
        sb_layout.setContentsMargins(14, 14, 14, 14)
        sb_layout.setSpacing(10)

        tbl_header = QHBoxLayout()
        tbl_lbl = QLabel("TABELAS DO BANCO")
        tbl_lbl.setObjectName("sectionTitle")
        self.tables_count_badge = QLabel("0")
        self.tables_count_badge.setObjectName("badge")

        self.refresh_tables_btn = QPushButton("↻")
        self.refresh_tables_btn.setFixedSize(28, 28)
        self.refresh_tables_btn.setToolTip("Recarregar lista de tabelas e ENUMs")
        self.refresh_tables_btn.clicked.connect(self.reload_schema_and_tables)
        self.refresh_tables_btn.setEnabled(False)

        tbl_header.addWidget(tbl_lbl)
        tbl_header.addWidget(self.tables_count_badge)
        tbl_header.addStretch()
        tbl_header.addWidget(self.refresh_tables_btn)
        sb_layout.addLayout(tbl_header)

        self.table_filter_input = QLineEdit()
        self.table_filter_input.setPlaceholderText("Filtrar tabelas...")
        self.table_filter_input.setClearButtonEnabled(True)
        self.table_filter_input.textChanged.connect(self._filter_table_list)
        sb_layout.addWidget(self.table_filter_input)

        self.table_list = QListWidget()
        self.table_list.itemSelectionChanged.connect(self._on_table_selected)
        sb_layout.addWidget(self.table_list, 1)

        splitter.addWidget(sidebar)

        # ---------------- ÁREA PRINCIPAL ----------------
        self.stack = QStackedWidget()

        # Página 0: Status de conexão / reconexão
        welcome_page = QWidget()
        w_layout = QVBoxLayout(welcome_page)
        w_layout.setAlignment(Qt.AlignCenter)

        card = QFrame()
        card.setObjectName("card")
        card.setMaximumWidth(500)
        c_layout = QVBoxLayout(card)
        c_layout.setContentsMargins(32, 32, 32, 32)
        c_layout.setSpacing(14)
        c_layout.setAlignment(Qt.AlignCenter)

        w_title = QLabel("Conexão com o banco de dados")
        w_title.setObjectName("tableTitle")
        w_title.setAlignment(Qt.AlignCenter)

        w_desc = QLabel(
            "O programa conecta automaticamente ao banco configurado no Aiven. "
            "Caso a conexão falhe, verifique sua internet e clique abaixo para tentar novamente."
        )
        w_desc.setObjectName("subtitle")
        w_desc.setWordWrap(True)
        w_desc.setAlignment(Qt.AlignCenter)

        self.retry_btn = QPushButton("Reconectar")
        self.retry_btn.setObjectName("primaryBtn")
        self.retry_btn.setMinimumHeight(38)
        self.retry_btn.clicked.connect(self._auto_connect)

        c_layout.addWidget(w_title)
        c_layout.addWidget(w_desc)
        c_layout.addSpacing(6)
        c_layout.addWidget(self.retry_btn)
        w_layout.addWidget(card)
        self.stack.addWidget(welcome_page)

        # Página 1: Workspace da tabela
        workspace_page = QWidget()
        ws_layout = QVBoxLayout(workspace_page)
        ws_layout.setContentsMargins(18, 16, 18, 14)
        ws_layout.setSpacing(10)

        # Cabeçalho da tabela ativa
        info_row = QHBoxLayout()
        title_col = QVBoxLayout()
        title_col.setSpacing(2)

        self.active_table_title = QLabel("Selecione uma tabela")
        self.active_table_title.setObjectName("tableTitle")

        self.active_table_meta = QLabel(
            "Escolha uma tabela na barra lateral para gerenciar os registros."
        )
        self.active_table_meta.setObjectName("subtitle")

        title_col.addWidget(self.active_table_title)
        title_col.addWidget(self.active_table_meta)
        info_row.addLayout(title_col, 1)
        ws_layout.addLayout(info_row)

        # Barra visual de Pré-requisitos da Entidade
        self.prereq_bar = QFrame()
        self.prereq_bar.setObjectName("prereqBar")
        prereq_outer = QHBoxLayout(self.prereq_bar)
        prereq_outer.setContentsMargins(12, 8, 12, 8)
        prereq_outer.setSpacing(8)

        prereq_title = QLabel("PRÉ-REQUISITOS:")
        prereq_title.setObjectName("sectionTitle")
        prereq_outer.addWidget(prereq_title)

        self.prereq_chips_layout = QHBoxLayout()
        self.prereq_chips_layout.setSpacing(6)
        prereq_outer.addLayout(self.prereq_chips_layout)
        prereq_outer.addStretch()
        self.prereq_bar.setVisible(False)
        ws_layout.addWidget(self.prereq_bar)

        # Barra de ações CRUD + Filtro
        action_bar = QHBoxLayout()
        action_bar.setSpacing(8)

        self.add_btn = QPushButton("+ Adicionar")
        self.add_btn.setObjectName("primaryBtn")
        self.add_btn.setToolTip("Adicionar novo registro (Ctrl+N)")
        self.add_btn.clicked.connect(self.add_record)

        self.edit_btn = QPushButton("✎ Editar")
        self.edit_btn.setToolTip("Editar registro selecionado (ou duplo clique)")
        self.edit_btn.clicked.connect(self.edit_selected_record)

        self.delete_btn = QPushButton("🗑 Excluir")
        self.delete_btn.setObjectName("dangerBtn")
        self.delete_btn.setToolTip("Excluir registro(s) selecionado(s) (Delete)")
        self.delete_btn.clicked.connect(self.delete_selected_records)

        self.refresh_rows_btn = QPushButton("↻ Atualizar")
        self.refresh_rows_btn.setToolTip("Recarregar registros da tabela (F5)")
        self.refresh_rows_btn.clicked.connect(self.reload_current_table)

        self.row_search_input = QLineEdit()
        self.row_search_input.setPlaceholderText("Pesquisar nos registros...")
        self.row_search_input.setClearButtonEnabled(True)
        self.row_search_input.setMinimumWidth(220)
        self.row_search_input.setMaximumWidth(320)
        self.row_search_input.textChanged.connect(self._filter_table_rows)

        action_bar.addWidget(self.add_btn)
        action_bar.addWidget(self.edit_btn)
        action_bar.addWidget(self.delete_btn)
        action_bar.addWidget(self.refresh_rows_btn)
        action_bar.addStretch()
        action_bar.addWidget(self.row_search_input)
        ws_layout.addLayout(action_bar)

        # Tabela de dados
        self.data_table = QTableWidget()
        self.data_table.setAlternatingRowColors(True)
        self.data_table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.data_table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.data_table.setSelectionMode(QAbstractItemView.ExtendedSelection)
        self.data_table.setContextMenuPolicy(Qt.CustomContextMenu)
        self.data_table.verticalHeader().setDefaultSectionSize(34)
        self.data_table.horizontalHeader().setStretchLastSection(True)
        self.data_table.horizontalHeader().setSectionResizeMode(QHeaderView.Interactive)

        self.data_table.itemDoubleClicked.connect(lambda _: self.edit_selected_record())
        self.data_table.itemSelectionChanged.connect(self._update_crud_buttons)
        self.data_table.customContextMenuRequested.connect(self._show_table_context_menu)

        ws_layout.addWidget(self.data_table, 1)
        self.stack.addWidget(workspace_page)

        splitter.addWidget(self.stack)
        splitter.setSizes([270, 1010])
        main_layout.addWidget(splitter, 1)

        self.statusBar().showMessage(
            "Pronto. Conecte-se ao banco PostgreSQL do Aiven para começar."
        )

    def _setup_shortcuts(self) -> None:
        QShortcut(QKeySequence("Ctrl+N"), self, activated=self.add_record)
        QShortcut(QKeySequence("F5"), self, activated=self.reload_current_table)
        QShortcut(QKeySequence("Delete"), self, activated=self.delete_selected_records)
        QShortcut(QKeySequence("Ctrl+F"), self, activated=self.row_search_input.setFocus)

    # =========================================================================
    # Tema Claro / Escuro
    # =========================================================================

    def _on_theme_toggled(self, checked: bool) -> None:
        self.dark_mode = checked
        self.settings.setValue("ui/dark_mode", checked)
        self._apply_theme(checked)

    def _apply_theme(self, dark_mode: bool) -> None:
        app = QApplication.instance()
        if app is not None:
            apply_app_theme(app, dark_mode)
        self.theme_label.setText("Tema Escuro" if dark_mode else "Tema Claro")
        null_color = QColor("#64748b") if dark_mode else QColor("#94a3b8")
        for r in range(self.data_table.rowCount()):
            for c in range(self.data_table.columnCount()):
                item = self.data_table.item(r, c)
                if item is not None and item.data(Qt.UserRole + 1) is True:
                    item.setForeground(null_color)

    # =========================================================================
    # Conexão e Listagem de Tabelas
    # =========================================================================

    def _auto_connect(self) -> None:
        """Conecta automaticamente ao banco configurado em .env / variáveis de ambiente."""
        if not self._env_config or not self._env_config.host:
            QMessageBox.critical(
                self,
                "Configuração ausente",
                "Arquivo '.env' com DATABASE_URL não encontrado na pasta do programa.",
            )
            return
        self.statusBar().showMessage(
            f"Conectando a {self._env_config.dbname}@{self._env_config.host}..."
        )
        QApplication.setOverrideCursor(Qt.WaitCursor)
        QApplication.processEvents()
        try:
            self.db.connect(self._env_config)
            self._update_connection_ui()
            self.load_tables()
        except Exception as exc:
            self._update_connection_ui()
            self.statusBar().showMessage("Falha na conexão com o banco.")
            QMessageBox.warning(
                self,
                "Falha na conexão",
                f"Não foi possível conectar ao Aiven:\n\n{format_pg_error(exc)}",
            )
        finally:
            QApplication.restoreOverrideCursor()

    def _update_connection_ui(self) -> None:
        connected = self.db.is_connected
        if connected and self.db.config:
            self.conn_badge.setText(
                f"Conectado · {self.db.config.dbname}@{self.db.config.host}"
            )
            self.conn_badge.setObjectName("statusConnected")
            self.stack.setCurrentIndex(1)
        else:
            self.conn_badge.setText("Desconectado")
            self.conn_badge.setObjectName("statusDisconnected")
            self.tables_count_badge.setText("0")
            self.stack.setCurrentIndex(0)

        self.conn_badge.style().unpolish(self.conn_badge)
        self.conn_badge.style().polish(self.conn_badge)

        self.refresh_tables_btn.setEnabled(connected)
        self._update_crud_buttons()

    def reload_schema_and_tables(self) -> None:
        if not self.db.is_connected:
            return
        try:
            self.db.refresh_metadata()
            self.load_tables(keep_selection=True)
            if self.current_table:
                self.load_table_data(self.current_table)
            self.statusBar().showMessage("Lista de tabelas e metadados ENUM atualizados.")
        except Exception as exc:
            QMessageBox.critical(
                self, "Erro ao recarregar metadados", format_pg_error(exc)
            )

    def load_tables(self, keep_selection: bool = False) -> None:
        if not self.db.is_connected:
            return
        previous_table = self.current_table if keep_selection else None
        try:
            self.all_tables = self.db.list_tables()
        except Exception as exc:
            QMessageBox.critical(
                self,
                "Erro ao listar tabelas",
                f"Não foi possível consultar as tabelas:\n\n{format_pg_error(exc)}",
            )
            return

        self.tables_count_badge.setText(str(len(self.all_tables)))
        self._render_table_list(select_table=previous_table)

        if not self.all_tables:
            self.active_table_title.setText("Nenhuma tabela encontrada")
            self.active_table_meta.setText("O schema 'public' não contém tabelas ainda.")
            self.prereq_bar.setVisible(False)
            self.data_table.clear()
            self.data_table.setRowCount(0)
            self.data_table.setColumnCount(0)
            self.current_table = None
            self.current_schema = None
            self._update_crud_buttons()

    def _render_table_list(self, select_table: Optional[str] = None) -> None:
        query = self.table_filter_input.text().strip().lower()
        self.table_list.blockSignals(True)
        self.table_list.clear()

        target_item: Optional[QListWidgetItem] = None
        for tname, count in self.all_tables:
            if query and query not in tname.lower():
                continue
            item = QListWidgetItem(f"{tname}   ({count})")
            item.setData(Qt.UserRole, tname)
            self.table_list.addItem(item)
            if select_table and tname.lower() == select_table.lower():
                target_item = item

        self.table_list.blockSignals(False)

        if target_item is not None:
            self.table_list.setCurrentItem(target_item)
        elif self.table_list.count() > 0 and self.current_table is None:
            self.table_list.setCurrentRow(0)

    def _filter_table_list(self) -> None:
        self._render_table_list(select_table=self.current_table)

    def select_table_by_name(self, logical_name: str) -> None:
        """Navega diretamente para uma tabela na sidebar (usado pelos chips de pré-requisitos)."""
        if self.table_filter_input.text():
            self.table_filter_input.clear()
        for i in range(self.table_list.count()):
            item = self.table_list.item(i)
            tname = item.data(Qt.UserRole)
            if tname and tname.lower() == logical_name.lower():
                self.table_list.setCurrentRow(i)
                return

    def _on_table_selected(self) -> None:
        items = self.table_list.selectedItems()
        if not items:
            return
        table_name = items[0].data(Qt.UserRole)
        if table_name:
            self.load_table_data(table_name)

    # =========================================================================
    # Barra Visual de Pré-requisitos
    # =========================================================================

    def _render_prerequisites_bar(self, table_name: str) -> None:
        while self.prereq_chips_layout.count():
            child = self.prereq_chips_layout.takeAt(0)
            if child.widget() is not None:
                child.widget().deleteLater()

        self.prereq_bar.setVisible(True)

        # Caso especial: tabela abstrata (ex: Pessoa) — não permite cadastro isolado
        if is_direct_insert_blocked(table_name):
            self.current_prerequisites = []
            info_lbl = QLabel("Cadastro isolado desativado — cadastre via:")
            info_lbl.setObjectName("subtitle")
            self.prereq_chips_layout.addWidget(info_lbl)
            for alt_table, alt_label in get_direct_insert_alternatives(table_name):
                chip = QPushButton(f"→ {alt_label}")
                chip.setObjectName("prereqOk")
                chip.setCursor(Qt.PointingHandCursor)
                chip.setToolTip(
                    f"Os dados de '{table_name}' são criados automaticamente ao cadastrar em '{alt_table}'."
                )
                chip.clicked.connect(
                    lambda _checked=False, t=alt_table: self.select_table_by_name(t)
                )
                self.prereq_chips_layout.addWidget(chip)
            return

        # Caso especial: Produto — cadastro direto cria 'Outros'; especializações têm tabelas próprias
        if table_name.lower() == "produto":
            self.current_prerequisites = []
            info_lbl = QLabel("Cadastro direto cria 'Outros' · Categorias específicas:")
            info_lbl.setObjectName("subtitle")
            self.prereq_chips_layout.addWidget(info_lbl)
            for sub_table, sub_label in PRODUTO_SPECIALIZATION_LINKS:
                chip = QPushButton(f"→ {sub_label}")
                chip.setObjectName("prereqOk")
                chip.setCursor(Qt.PointingHandCursor)
                chip.setToolTip(
                    f"Cadastre produtos de '{sub_label}' diretamente em '{sub_table}' (o Produto é criado junto)."
                )
                chip.clicked.connect(
                    lambda _checked=False, t=sub_table: self.select_table_by_name(t)
                )
                self.prereq_chips_layout.addWidget(chip)
            return

        try:
            self.current_prerequisites = self.db.check_prerequisites(table_name)
        except Exception:
            self.current_prerequisites = []

        if not self.current_prerequisites:
            ok_chip = QPushButton("✓ Tabela base — sem pré-requisitos")
            ok_chip.setObjectName("prereqOk")
            ok_chip.setEnabled(False)
            self.prereq_chips_layout.addWidget(ok_chip)
            return

        for status in self.current_prerequisites:
            spec = status.spec
            if spec.required:
                if status.satisfied:
                    text = f"✓ {spec.label} ({status.count})"
                    obj_name = "prereqOk"
                else:
                    text = f"✕ {spec.label} (0) — cadastrar"
                    obj_name = "prereqMissing"
            else:
                if status.satisfied:
                    text = f"✓ {spec.label} ({status.count}) · opcional"
                    obj_name = "prereqOk"
                else:
                    text = f"○ {spec.label} (0) · opcional"
                    obj_name = "prereqOptional"

            chip = QPushButton(text)
            chip.setObjectName(obj_name)
            chip.setCursor(Qt.PointingHandCursor)

            tooltip_parts = []
            if spec.reason:
                tooltip_parts.append(spec.reason)
            tooltip_parts.append(f"Tabela: {spec.table} · Registros compatíveis: {status.count}")
            tooltip_parts.append(f"Clique para abrir a tabela '{spec.table}'.")
            chip.setToolTip("\n".join(tooltip_parts))

            target_tbl = spec.table
            chip.clicked.connect(lambda _checked=False, t=target_tbl: self.select_table_by_name(t))
            self.prereq_chips_layout.addWidget(chip)

    # =========================================================================
    # Carregamento e Exibição de Dados da Tabela
    # =========================================================================

    def reload_current_table(self) -> None:
        if self.db.is_connected and self.current_table:
            self.db.invalidate_fk_cache()
            self._refresh_sidebar_counts()
            self.load_table_data(self.current_table, resize_columns=False)

    def _sync_sidebar_counts_from_cache(self) -> None:
        """Atualiza instantaneamente os números na barra lateral usando o cache em memória (0 queries)."""
        updated_tables: List[Tuple[str, int]] = []
        for tname, old_cnt in self.all_tables:
            cached = self.db.get_cached_table_count(tname)
            updated_tables.append((tname, cached if cached is not None else old_cnt))
        self.all_tables = updated_tables

        count_map = dict(self.all_tables)
        for i in range(self.table_list.count()):
            it = self.table_list.item(i)
            tname = it.data(Qt.UserRole)
            if tname in count_map:
                it.setText(f"{tname}   ({count_map[tname]})")

    def _refresh_sidebar_counts(self) -> None:
        """Atualiza contagens exatas de todas as tabelas em 1 única consulta SQL."""
        if not self.db.is_connected:
            return
        try:
            self.all_tables = self.db.list_tables()
            self.tables_count_badge.setText(str(len(self.all_tables)))
            self._sync_sidebar_counts_from_cache()
        except Exception:
            pass

    def _populate_table_row(
        self,
        r_idx: int,
        schema: TableSchema,
        row: Tuple[Any, ...],
        null_color: QColor,
        italic_font: QFont,
    ) -> None:
        row_dict = {col.name: row[c_idx] for c_idx, col in enumerate(schema.columns)}
        for c_idx, val in enumerate(row):
            display_text, is_null = _format_cell_display(val)
            item = QTableWidgetItem(display_text)
            if c_idx == 0:
                item.setData(Qt.UserRole, row_dict)
            if is_null:
                item.setFont(italic_font)
                item.setForeground(null_color)
                item.setData(Qt.UserRole + 1, True)
            self.data_table.setItem(r_idx, c_idx, item)

    def _update_active_table_header(self) -> None:
        if not self.current_schema:
            return
        schema = self.current_schema
        pk_text = ", ".join(schema.pk_columns) if schema.pk_columns else "Sem PK"
        enum_cols = [c.name for c in schema.columns if c.is_enum]
        enum_info = f" · ENUMs: {', '.join(enum_cols)}" if enum_cols else ""
        self.active_table_title.setText(schema.name)
        self.active_table_meta.setText(
            f"{self.data_table.rowCount()} registro(s) · {len(schema.columns)} coluna(s) · PK: {pk_text}{enum_info}"
        )

    def load_table_data(self, table_name: str, resize_columns: bool = True) -> None:
        try:
            schema, rows = self.db.fetch_rows(table_name)
        except Exception as exc:
            QMessageBox.critical(
                self,
                f"Erro ao carregar '{table_name}'",
                format_pg_error(exc),
            )
            return

        changed_table = self.current_table != table_name
        self.current_table = table_name
        self.current_schema = schema

        self._render_prerequisites_bar(table_name)

        self.data_table.setUpdatesEnabled(False)
        self.data_table.setSortingEnabled(False)
        self.data_table.clear()
        self.data_table.setColumnCount(len(schema.columns))
        self.data_table.setRowCount(len(rows))

        for c_idx, col in enumerate(schema.columns):
            header_label = f"🔑 {col.name}" if col.is_pk else col.name
            if not col.is_nullable and not col.is_serial and not col.is_pk:
                header_label += " *"
            h_item = QTableWidgetItem(header_label)
            tooltip_lines = [f"Coluna: {col.name}", f"Tipo: {col.friendly_type}"]
            if col.domain_required:
                tooltip_lines.append("Obrigatório: Sim (regra de negócio)")
            else:
                tooltip_lines.append(
                    "Obrigatório: Não" if col.is_nullable else "Obrigatório: Sim"
                )
            if col.is_enum:
                tooltip_lines.append(f"Valores ENUM: {', '.join(col.enum_values)}")
            if col.fk_table:
                tooltip_lines.append(f"Chave Estrangeira → {col.fk_table}({col.fk_column})")
            h_item.setToolTip("\n".join(tooltip_lines))
            self.data_table.setHorizontalHeaderItem(c_idx, h_item)

        null_color = QColor("#64748b") if self.dark_mode else QColor("#94a3b8")
        italic_font = QFont()
        italic_font.setItalic(True)

        for r_idx, row in enumerate(rows):
            self._populate_table_row(r_idx, schema, row, null_color, italic_font)

        if resize_columns or changed_table:
            self.data_table.resizeColumnsToContents()
            for c_idx in range(len(schema.columns)):
                w = self.data_table.columnWidth(c_idx)
                self.data_table.setColumnWidth(c_idx, max(95, min(w + 22, 320)))

        self.data_table.setSortingEnabled(True)
        self.data_table.setUpdatesEnabled(True)
        self._update_active_table_header()
        self._filter_table_rows()
        self._update_crud_buttons()
        self.statusBar().showMessage(
            f"Tabela '{table_name}' carregada com {len(rows)} registro(s)."
        )

    def _filter_table_rows(self) -> None:
        query = self.row_search_input.text().strip().lower()
        visible = 0
        for r in range(self.data_table.rowCount()):
            if not query:
                self.data_table.setRowHidden(r, False)
                visible += 1
                continue
            matched = False
            for c in range(self.data_table.columnCount()):
                item = self.data_table.item(r, c)
                if item and query in item.text().lower():
                    matched = True
                    break
            self.data_table.setRowHidden(r, not matched)
            if matched:
                visible += 1

        if self.current_table and query:
            self.statusBar().showMessage(
                f"Filtro ativo em '{self.current_table}': {visible} de "
                f"{self.data_table.rowCount()} registro(s) exibido(s)."
            )

    def _get_selected_row_indices(self) -> List[int]:
        selection_model = self.data_table.selectionModel()
        if not selection_model:
            return []
        return sorted({idx.row() for idx in selection_model.selectedRows()})

    def _get_row_record(self, row_index: int) -> Optional[Dict[str, Any]]:
        item = self.data_table.item(row_index, 0)
        if item is None:
            return None
        return item.data(Qt.UserRole)

    def _update_crud_buttons(self) -> None:
        has_table = self.db.is_connected and self.current_schema is not None
        selected = self._get_selected_row_indices()
        has_pk = bool(self.current_schema and self.current_schema.pk_columns)
        insert_blocked = bool(
            self.current_schema and is_direct_insert_blocked(self.current_schema.name)
        )

        self.add_btn.setEnabled(has_table and not insert_blocked)
        if insert_blocked:
            self.add_btn.setToolTip(
                "Não é possível cadastrar Pessoa isoladamente. Use Voluntário, Criança ou Membro Familiar."
            )
        else:
            self.add_btn.setToolTip("Adicionar novo registro (Ctrl+N)")

        self.refresh_rows_btn.setEnabled(has_table)
        self.edit_btn.setEnabled(has_table and has_pk and len(selected) == 1)
        self.delete_btn.setEnabled(has_table and has_pk and len(selected) >= 1)

    # =========================================================================
    # Operações CRUD (com guarda de pré-requisitos e transações compostas)
    # =========================================================================

    def _check_missing_required_prereqs(self) -> bool:
        """Verifica pré-requisitos já carregados em memória (0 round-trips extras)."""
        if not self.current_table:
            return False
        missing = [
            p for p in self.current_prerequisites if p.spec.required and not p.satisfied
        ]
        if not missing:
            return True

        lines = [
            f"Para adicionar um registro em '{self.current_table}', cadastre primeiro os pré-requisitos obrigatórios abaixo:\n"
        ]
        for p in missing:
            reason_suffix = f" — {p.spec.reason}" if p.spec.reason else ""
            lines.append(f"• {p.spec.label} (tabela '{p.spec.table}'){reason_suffix}")

        box = QMessageBox(self)
        box.setIcon(QMessageBox.Warning)
        box.setWindowTitle("Pré-requisitos pendentes")
        box.setText("\n".join(lines))

        first_missing_table = missing[0].spec.table
        go_btn = box.addButton(f"Ir para '{first_missing_table}'", QMessageBox.AcceptRole)
        box.addButton("Fechar", QMessageBox.RejectRole)
        box.exec_()

        if box.clickedButton() == go_btn:
            self.select_table_by_name(first_missing_table)
        return False

    def _append_row_to_ui(self, row: Tuple[Any, ...]) -> None:
        """Insere instantaneamente a linha retornada pelo PostgreSQL na QTableWidget (0 queries)."""
        if self.current_schema is None:
            return
        null_color = QColor("#64748b") if self.dark_mode else QColor("#94a3b8")
        italic_font = QFont()
        italic_font.setItalic(True)

        self.data_table.setUpdatesEnabled(False)
        self.data_table.setSortingEnabled(False)
        new_idx = self.data_table.rowCount()
        self.data_table.insertRow(new_idx)
        self._populate_table_row(new_idx, self.current_schema, row, null_color, italic_font)
        self.data_table.setSortingEnabled(True)
        self.data_table.setUpdatesEnabled(True)
        self._update_active_table_header()
        self._filter_table_rows()
        self._update_crud_buttons()

    def _replace_row_in_ui(self, row_idx: int, row: Tuple[Any, ...]) -> None:
        """Atualiza instantaneamente a linha editada na QTableWidget (0 queries)."""
        if self.current_schema is None:
            return
        null_color = QColor("#64748b") if self.dark_mode else QColor("#94a3b8")
        italic_font = QFont()
        italic_font.setItalic(True)

        self.data_table.setUpdatesEnabled(False)
        self.data_table.setSortingEnabled(False)
        self._populate_table_row(row_idx, self.current_schema, row, null_color, italic_font)
        self.data_table.setSortingEnabled(True)
        self.data_table.setUpdatesEnabled(True)
        self._filter_table_rows()
        self._update_crud_buttons()

    def _remove_rows_from_ui(self, row_indices: List[int]) -> None:
        """Remove instantaneamente as linhas excluídas da QTableWidget (0 queries)."""
        self.data_table.setUpdatesEnabled(False)
        self.data_table.setSortingEnabled(False)
        for r_idx in sorted(row_indices, reverse=True):
            self.data_table.removeRow(r_idx)
        self.data_table.setSortingEnabled(True)
        self.data_table.setUpdatesEnabled(True)
        self._update_active_table_header()
        self._update_crud_buttons()

    def add_record(self, prefill: Optional[Dict[str, Any]] = None) -> None:
        if not self.db.is_connected or self.current_schema is None:
            return

        if is_direct_insert_blocked(self.current_schema.name):
            QMessageBox.information(
                self,
                "Cadastro direto não permitido",
                "Não é possível cadastrar uma Pessoa isoladamente.\n\n"
                "Cadastre diretamente em 'voluntario', 'crianca' ou 'membrofamiliar' — "
                "os dados de Pessoa são preenchidos e salvos automaticamente na mesma tela.",
            )
            return

        if not self._check_missing_required_prereqs():
            return

        dlg = RecordDialog(
            self.db,
            self.current_schema,
            initial_values=prefill,
            is_edit=False,
            parent=self,
        )
        if dlg.exec_() == RecordDialog.Accepted:
            tkey = self.current_schema.name.lower()
            try:
                saved_row: Optional[Tuple[Any, ...]] = None
                if tkey == "voluntario":
                    saved_row = self.db.save_voluntario_with_pessoa(
                        self.current_schema.name,
                        dlg.result_pessoa,
                        dlg.result_data,
                        is_edit=False,
                    )
                    msg = f"Voluntário '{dlg.result_pessoa.get('nome', '')}' cadastrado com sucesso."
                elif tkey == "crianca":
                    saved_row = self.db.save_crianca_with_familia(
                        self.current_schema.name,
                        dlg.result_pessoa,
                        dlg.result_data,
                        dlg.result_familia,
                        is_edit=False,
                    )
                    msg = (
                        f"Criança '{dlg.result_pessoa.get('nome', '')}' cadastrada com "
                        f"{len(dlg.result_familia)} membro(s) familiar(es)."
                    )
                elif tkey == "membrofamiliar":
                    saved_row = self.db.save_membrofamiliar_with_criancas(
                        self.current_schema.name,
                        dlg.result_pessoa,
                        dlg.result_data,
                        dlg.result_membro_criancas,
                        is_edit=False,
                    )
                    msg = (
                        f"Membro Familiar '{dlg.result_pessoa.get('nome', '')}' cadastrado com "
                        f"{len(dlg.result_membro_criancas)} criança(s) vinculada(s)."
                    )
                elif get_produto_tipo_for_table(tkey) is not None:
                    tipo_prod = dlg.result_produto.get(
                        "tipo_produto", get_produto_tipo_for_table(tkey)
                    )
                    saved_row = self.db.save_produto_specialization(
                        self.current_schema.name,
                        tipo_prod,
                        dlg.result_produto,
                        dlg.result_data,
                        prod_id=None,
                    )
                    msg = (
                        f"Produto '{dlg.result_produto.get('descricao', '')}' "
                        f"cadastrado em '{self.current_schema.name}'."
                    )
                elif tkey == "doacao":
                    doacao_id, saved_row = self.db.save_doacao_with_details(
                        self.current_schema.name,
                        dlg.result_data,
                        valor_dinheiro=dlg.result_doacao_valor,
                        produtos=dlg.result_doacao_produtos,
                        original_pk=None,
                    )
                    tipo_d = str(dlg.result_data.get("tipo_doacao", ""))
                    if tipo_d.lower() == "dinheiro":
                        msg = f"Doação #{doacao_id} em dinheiro (R$ {dlg.result_doacao_valor}) cadastrada."
                    else:
                        msg = (
                            f"Doação #{doacao_id} de produtos cadastrada com "
                            f"{len(dlg.result_doacao_produtos)} item(ns)."
                        )
                elif tkey == "repasse":
                    rep_id, saved_row = self.db.save_repasse_with_produtos(
                        self.current_schema.name,
                        dlg.result_data,
                        dlg.result_repasse_produtos,
                        original_pk=None,
                    )
                    msg = (
                        f"Repasse #{rep_id} registrado com "
                        f"{len(dlg.result_repasse_produtos)} produto(s)."
                    )
                elif tkey == "evento":
                    ev_id, saved_row = self.db.save_evento_with_relations(
                        self.current_schema.name,
                        dlg.result_data,
                        dlg.result_evento_voluntarios,
                        dlg.result_evento_pauta,
                        dlg.result_evento_despesas,
                        original_pk=None,
                    )
                    msg = (
                        f"Evento #{ev_id} criado com {len(dlg.result_evento_voluntarios)} voluntário(s), "
                        f"{len(dlg.result_evento_pauta)} criança(s) na pauta e "
                        f"{len(dlg.result_evento_despesas)} despesa(s)."
                    )
                else:
                    saved_row = self.db.insert_row(self.current_schema.name, dlg.result_data)
                    msg = f"Registro adicionado com sucesso na tabela '{self.current_schema.name}'."

                if saved_row is not None:
                    self._append_row_to_ui(saved_row)
                    self._sync_sidebar_counts_from_cache()
                else:
                    self.reload_current_table()
                self.statusBar().showMessage(msg)
            except Exception as exc:
                QMessageBox.critical(
                    self,
                    "Erro ao adicionar registro",
                    format_pg_error(exc),
                )

    def edit_selected_record(self) -> None:
        if not self.db.is_connected or self.current_schema is None:
            return
        if not self.current_schema.pk_columns:
            QMessageBox.warning(
                self,
                "Edição indisponível",
                "Esta tabela não possui chave primária definida.",
            )
            return

        selected = self._get_selected_row_indices()
        if len(selected) != 1:
            return

        row_idx = selected[0]
        record = self._get_row_record(row_idx)
        if record is None:
            return

        original_pk = {pk: record[pk] for pk in self.current_schema.pk_columns}

        dlg = RecordDialog(
            self.db,
            self.current_schema,
            initial_values=record,
            is_edit=True,
            parent=self,
        )
        if dlg.exec_() == RecordDialog.Accepted:
            tkey = self.current_schema.name.lower()
            try:
                saved_row: Optional[Tuple[Any, ...]] = None
                multi_table_counts_changed = False
                if tkey == "voluntario":
                    saved_row = self.db.save_voluntario_with_pessoa(
                        self.current_schema.name,
                        dlg.result_pessoa,
                        dlg.result_data,
                        is_edit=True,
                    )
                    msg = f"Voluntário '{dlg.result_pessoa.get('nome', '')}' atualizado com sucesso."
                elif tkey == "crianca":
                    saved_row = self.db.save_crianca_with_familia(
                        self.current_schema.name,
                        dlg.result_pessoa,
                        dlg.result_data,
                        dlg.result_familia,
                        is_edit=True,
                    )
                    multi_table_counts_changed = True
                    msg = (
                        f"Criança '{dlg.result_pessoa.get('nome', '')}' atualizada com "
                        f"{len(dlg.result_familia)} membro(s) familiar(es)."
                    )
                elif tkey == "membrofamiliar":
                    saved_row = self.db.save_membrofamiliar_with_criancas(
                        self.current_schema.name,
                        dlg.result_pessoa,
                        dlg.result_data,
                        dlg.result_membro_criancas,
                        is_edit=True,
                    )
                    multi_table_counts_changed = True
                    msg = (
                        f"Membro Familiar '{dlg.result_pessoa.get('nome', '')}' atualizado com "
                        f"{len(dlg.result_membro_criancas)} criança(s) vinculada(s)."
                    )
                elif get_produto_tipo_for_table(tkey) is not None:
                    tipo_prod = dlg.result_produto.get(
                        "tipo_produto", get_produto_tipo_for_table(tkey)
                    )
                    saved_row = self.db.save_produto_specialization(
                        self.current_schema.name,
                        tipo_prod,
                        dlg.result_produto,
                        dlg.result_data,
                        prod_id=int(original_pk["id_produto"]),
                    )
                    msg = (
                        f"Produto '{dlg.result_produto.get('descricao', '')}' "
                        f"atualizado em '{self.current_schema.name}'."
                    )
                elif tkey == "doacao":
                    doacao_id, saved_row = self.db.save_doacao_with_details(
                        self.current_schema.name,
                        dlg.result_data,
                        valor_dinheiro=dlg.result_doacao_valor,
                        produtos=dlg.result_doacao_produtos,
                        original_pk=original_pk,
                    )
                    multi_table_counts_changed = True
                    tipo_d = str(dlg.result_data.get("tipo_doacao", ""))
                    if tipo_d.lower() == "dinheiro":
                        msg = f"Doação #{doacao_id} atualizada (Dinheiro: R$ {dlg.result_doacao_valor})."
                    else:
                        msg = (
                            f"Doação #{doacao_id} atualizada ({len(dlg.result_doacao_produtos)} produto(s))."
                        )
                elif tkey == "repasse":
                    rep_id, saved_row = self.db.save_repasse_with_produtos(
                        self.current_schema.name,
                        dlg.result_data,
                        dlg.result_repasse_produtos,
                        original_pk=original_pk,
                    )
                    multi_table_counts_changed = True
                    msg = (
                        f"Repasse #{rep_id} atualizado com "
                        f"{len(dlg.result_repasse_produtos)} produto(s)."
                    )
                elif tkey == "evento":
                    ev_id, saved_row = self.db.save_evento_with_relations(
                        self.current_schema.name,
                        dlg.result_data,
                        dlg.result_evento_voluntarios,
                        dlg.result_evento_pauta,
                        dlg.result_evento_despesas,
                        original_pk=original_pk,
                    )
                    multi_table_counts_changed = True
                    msg = (
                        f"Evento #{ev_id} atualizado ({len(dlg.result_evento_voluntarios)} voluntário(s), "
                        f"{len(dlg.result_evento_pauta)} na pauta, {len(dlg.result_evento_despesas)} despesa(s))."
                    )
                else:
                    saved_row = self.db.update_row(
                        self.current_schema.name, original_pk, dlg.result_data
                    )
                    msg = f"Registro atualizado em '{self.current_schema.name}'."

                if saved_row is not None:
                    self._replace_row_in_ui(row_idx, saved_row)
                    if multi_table_counts_changed:
                        self._refresh_sidebar_counts()
                else:
                    self.reload_current_table()
                self.statusBar().showMessage(msg)
            except Exception as exc:
                QMessageBox.critical(
                    self,
                    "Erro ao modificar registro",
                    format_pg_error(exc),
                )

    def duplicate_selected_record(self) -> None:
        if not self.db.is_connected or self.current_schema is None:
            return
        if is_direct_insert_blocked(self.current_schema.name):
            return
        selected = self._get_selected_row_indices()
        if len(selected) != 1:
            return
        record = self._get_row_record(selected[0])
        if record is None:
            return
        prefill = {
            col.name: (None if col.is_serial else record.get(col.name))
            for col in self.current_schema.columns
        }
        self.add_record(prefill=prefill)

    def delete_selected_records(self) -> None:
        if not self.db.is_connected or self.current_schema is None:
            return
        if not self.current_schema.pk_columns:
            QMessageBox.warning(
                self,
                "Exclusão indisponível",
                "Esta tabela não possui chave primária definida.",
            )
            return

        selected = self._get_selected_row_indices()
        if not selected:
            return

        pk_rows: List[Dict[str, Any]] = []
        preview_lines: List[str] = []
        for r_idx in selected:
            record = self._get_row_record(r_idx)
            if record is not None:
                pk_dict = {pk: record[pk] for pk in self.current_schema.pk_columns}
                pk_rows.append(pk_dict)
                if len(preview_lines) < 5:
                    pk_str = ", ".join(f"{k}={v}" for k, v in pk_dict.items())
                    preview_lines.append(f"• {pk_str}")

        if len(pk_rows) > 5:
            preview_lines.append(f"... e mais {len(pk_rows) - 5} registro(s).")

        extra_note = ""
        if get_pessoa_tipo_for_table(self.current_schema.name) is not None:
            extra_note = "\n\nObs.: o registro correspondente na tabela 'pessoa' também será excluído."
        elif get_produto_tipo_for_table(self.current_schema.name) is not None:
            extra_note = "\n\nObs.: o registro correspondente na tabela 'produto' também será excluído."

        reply = QMessageBox.question(
            self,
            "Confirmar exclusão",
            f"Deseja realmente excluir {len(pk_rows)} registro(s) da tabela "
            f"'{self.current_schema.name}'?\n\n" + "\n".join(preview_lines) + extra_note,
            QMessageBox.Yes | QMessageBox.No,
            QMessageBox.No,
        )
        if reply != QMessageBox.Yes:
            return

        try:
            tkey = self.current_schema.name.lower()
            deleted = self.db.delete_rows(self.current_schema.name, pk_rows)
            # Remove imediatamente da tela (0 round-trips de SELECT)
            self._remove_rows_from_ui(selected)

            # Tabelas com ON DELETE CASCADE atualizam contagens em 1 consulta única; demais atualizam em memória
            cascade_parents = {
                "frente",
                "pessoa",
                "voluntario",
                "crianca",
                "membrofamiliar",
                "produto",
                "alimento",
                "vestuario",
                "brinquedo",
                "limpeza",
                "evento",
                "doacao",
                "doacaoproduto",
                "repasse",
            }
            if tkey in cascade_parents:
                self._refresh_sidebar_counts()
            else:
                self._sync_sidebar_counts_from_cache()

            self.statusBar().showMessage(
                f"{deleted} registro(s) excluído(s) de '{self.current_schema.name}'."
            )
        except Exception as exc:
            QMessageBox.critical(
                self,
                "Erro ao excluir registro(s)",
                format_pg_error(exc),
            )

    # =========================================================================
    # Menu de Contexto
    # =========================================================================

    def _show_table_context_menu(self, pos) -> None:
        if not self.db.is_connected or self.current_schema is None:
            return
        menu = QMenu(self)
        selected = self._get_selected_row_indices()
        has_pk = bool(self.current_schema.pk_columns)
        insert_blocked = is_direct_insert_blocked(self.current_schema.name)

        if not insert_blocked:
            act_add = menu.addAction("+ Adicionar novo registro")
            act_add.triggered.connect(lambda: self.add_record())

        if len(selected) == 1:
            act_edit = menu.addAction("✎ Editar registro")
            act_edit.setEnabled(has_pk)
            act_edit.triggered.connect(self.edit_selected_record)

            if (
                not insert_blocked
                and get_pessoa_tipo_for_table(self.current_schema.name) is None
                and get_produto_tipo_for_table(self.current_schema.name) is None
            ):
                act_dup = menu.addAction("⧉ Duplicar registro")
                act_dup.triggered.connect(self.duplicate_selected_record)

            clicked_item = self.data_table.itemAt(pos)
            if clicked_item is not None:
                act_copy = menu.addAction("Copiar valor da célula")
                act_copy.triggered.connect(
                    lambda: QApplication.clipboard().setText(clicked_item.text())
                )

        if selected:
            menu.addSeparator()
            act_del = menu.addAction(f"🗑 Excluir ({len(selected)})")
            act_del.setEnabled(has_pk)
            act_del.triggered.connect(self.delete_selected_records)

        menu.exec_(self.data_table.viewport().mapToGlobal(pos))

    def closeEvent(self, event) -> None:
        self.db.disconnect()
        super().closeEvent(event)
