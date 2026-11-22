"""
Diálogos PyQt5 para cadastro de novos registros, visualização de detalhes
(incluindo arquivos BYTEA e imagens) e consulta SQL livre.
"""

from datetime import date, datetime
from decimal import Decimal
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from PyQt5.QtCore import QDate, QDateTime, Qt
from PyQt5.QtGui import QFont, QKeySequence, QPixmap
from PyQt5.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDateEdit,
    QDateTimeEdit,
    QDialog,
    QDialogButtonBox,
    QDoubleSpinBox,
    QFileDialog,
    QFormLayout,
    QFrame,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPlainTextEdit,
    QPushButton,
    QScrollArea,
    QShortcut,
    QSpinBox,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from db import DatabaseManager, format_pg_error
from schema import ColumnSpec, TableSpec


def format_byte_size(num_bytes: Optional[int]) -> str:
    if num_bytes is None:
        return "—"
    if num_bytes < 1024:
        return f"{num_bytes} B"
    if num_bytes < 1024 * 1024:
        return f"{num_bytes / 1024:.1f} KB"
    return f"{num_bytes / (1024 * 1024):.2f} MB"


def format_cell_value(col: ColumnSpec, value: Any) -> str:
    if value is None:
        return "—"
    if col.sql_type == "bytea":
        if isinstance(value, int):
            return f"Arquivo ({format_byte_size(value)})"
        if isinstance(value, (bytes, bytearray, memoryview)):
            return f"Arquivo ({format_byte_size(len(value))})"
        return str(value)
    if col.sql_type == "boolean":
        return "Sim" if value else "Não"
    if isinstance(value, datetime):
        return value.strftime("%d/%m/%Y %H:%M")
    if isinstance(value, date):
        return value.strftime("%d/%m/%Y")
    if isinstance(value, Decimal):
        return f"{value:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")
    return str(value)


class OptionalSpinBox(QWidget):
    """QSpinBox com checkbox para permitir deixar campos inteiros opcionais como NULL."""

    def __init__(self, default: Optional[int] = None, parent: Optional[QWidget] = None):
        super().__init__(parent)
        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(8)

        self.checkbox = QCheckBox("Informar")
        self.spin = QSpinBox()
        self.spin.setRange(-2147483647, 2147483647)

        if default is not None:
            self.checkbox.setChecked(True)
            self.spin.setValue(int(default))
            self.spin.setEnabled(True)
        else:
            self.checkbox.setChecked(False)
            self.spin.setEnabled(False)

        self.checkbox.toggled.connect(self.spin.setEnabled)

        layout.addWidget(self.checkbox)
        layout.addWidget(self.spin, 1)

    def value(self) -> Optional[int]:
        if not self.checkbox.isChecked():
            return None
        return self.spin.value()


class OptionalDateEdit(QWidget):
    """QDateEdit com checkbox para campos DATE opcionais."""

    def __init__(self, required: bool = False, parent: Optional[QWidget] = None):
        super().__init__(parent)
        self.required = required
        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(8)

        self.date_edit = QDateEdit(QDate.currentDate())
        self.date_edit.setCalendarPopup(True)
        self.date_edit.setDisplayFormat("dd/MM/yyyy")

        if not required:
            self.checkbox = QCheckBox("Informar")
            self.checkbox.setChecked(False)
            self.date_edit.setEnabled(False)
            self.checkbox.toggled.connect(self.date_edit.setEnabled)
            layout.addWidget(self.checkbox)
        else:
            self.checkbox = None

        layout.addWidget(self.date_edit, 1)

    def value(self) -> Optional[date]:
        if self.checkbox is not None and not self.checkbox.isChecked():
            return None
        return self.date_edit.date().toPyDate()


class OptionalDateTimeEdit(QWidget):
    """QDateTimeEdit com checkbox para campos TIMESTAMP opcionais."""

    def __init__(self, required: bool = False, parent: Optional[QWidget] = None):
        super().__init__(parent)
        self.required = required
        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(8)

        self.dt_edit = QDateTimeEdit(QDateTime.currentDateTime())
        self.dt_edit.setCalendarPopup(True)
        self.dt_edit.setDisplayFormat("dd/MM/yyyy HH:mm:ss")

        if not required:
            self.checkbox = QCheckBox("Informar")
            self.checkbox.setChecked(False)
            self.dt_edit.setEnabled(False)
            self.checkbox.toggled.connect(self.dt_edit.setEnabled)
            layout.addWidget(self.checkbox)
        else:
            self.checkbox = None

        layout.addWidget(self.dt_edit, 1)

    def value(self) -> Optional[datetime]:
        if self.checkbox is not None and not self.checkbox.isChecked():
            return None
        return self.dt_edit.dateTime().toPyDateTime()


class BinaryFilePicker(QWidget):
    """Seletor de arquivo para colunas BYTEA (imagens, documentos, comprovantes)."""

    def __init__(self, is_image: bool = False, parent: Optional[QWidget] = None):
        super().__init__(parent)
        self.is_image = is_image
        self._data: Optional[bytes] = None

        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(0, 0, 0, 0)
        main_layout.setSpacing(6)

        row = QHBoxLayout()
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(6)

        self.path_edit = QLineEdit()
        self.path_edit.setReadOnly(True)
        self.path_edit.setPlaceholderText("Nenhum arquivo selecionado")

        self.btn_browse = QPushButton("Escolher arquivo...")
        self.btn_browse.clicked.connect(self._choose_file)

        self.btn_clear = QPushButton("Limpar")
        self.btn_clear.setEnabled(False)
        self.btn_clear.clicked.connect(self._clear)

        row.addWidget(self.path_edit, 1)
        row.addWidget(self.btn_browse)
        row.addWidget(self.btn_clear)
        main_layout.addLayout(row)

        self.preview_label = QLabel()
        self.preview_label.setVisible(False)
        self.preview_label.setAlignment(Qt.AlignLeft | Qt.AlignVCenter)
        main_layout.addWidget(self.preview_label)

    def _choose_file(self):
        file_filter = (
            "Imagens (*.png *.jpg *.jpeg *.bmp *.gif *.webp);;Todos os arquivos (*.*)"
            if self.is_image
            else "Todos os arquivos (*.*);;PDF (*.pdf);;Imagens (*.png *.jpg *.jpeg)"
        )
        file_path, _ = QFileDialog.getOpenFileName(
            self, "Selecionar Arquivo", "", file_filter
        )
        if not file_path:
            return
        try:
            raw = Path(file_path).read_bytes()
        except OSError as exc:
            QMessageBox.critical(self, "Erro ao ler arquivo", str(exc))
            return

        self._data = raw
        name = Path(file_path).name
        self.path_edit.setText(f"{name} ({format_byte_size(len(raw))})")
        self.btn_clear.setEnabled(True)

        pix = QPixmap()
        if pix.loadFromData(raw):
            scaled = pix.scaled(180, 120, Qt.KeepAspectRatio, Qt.SmoothTransformation)
            self.preview_label.setPixmap(scaled)
            self.preview_label.setVisible(True)
        else:
            self.preview_label.clear()
            self.preview_label.setVisible(False)

    def _clear(self):
        self._data = None
        self.path_edit.clear()
        self.btn_clear.setEnabled(False)
        self.preview_label.clear()
        self.preview_label.setVisible(False)

    def value(self) -> Optional[bytes]:
        return self._data


class ForeignKeySelector(QWidget):
    """ComboBox conectado à tabela referenciada pela chave estrangeira."""

    def __init__(
        self,
        col: ColumnSpec,
        db: DatabaseManager,
        parent: Optional[QWidget] = None,
    ):
        super().__init__(parent)
        self.col = col
        self.db = db

        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(0, 0, 0, 0)
        main_layout.setSpacing(4)

        row = QHBoxLayout()
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(6)

        self.combo = QComboBox()
        self.btn_reload = QPushButton("↻")
        self.btn_reload.setFixedWidth(34)
        self.btn_reload.setToolTip(f"Recarregar opções de {col.fk.ref_table}")
        self.btn_reload.clicked.connect(self.load_options)

        row.addWidget(self.combo, 1)
        row.addWidget(self.btn_reload)
        main_layout.addLayout(row)

        self.hint_label = QLabel()
        self.hint_label.setObjectName("fkHintLabel")
        self.hint_label.setVisible(False)
        main_layout.addWidget(self.hint_label)

        self.load_options()

    def load_options(self):
        current_val = self.combo.currentData()
        self.combo.clear()
        self.hint_label.setVisible(False)

        if not self.col.required:
            self.combo.addItem("(Nenhum)", None)
        else:
            self.combo.addItem("— Selecione —", None)

        try:
            options = self.db.fetch_fk_options(self.col.fk.lookup_sql)
        except Exception as exc:
            self.hint_label.setText(
                f"Não foi possível carregar {self.col.fk.ref_table}: {exc}"
            )
            self.hint_label.setVisible(True)
            return

        if not options:
            self.hint_label.setText(
                f"Nenhum registro encontrado em '{self.col.fk.ref_table}'. Cadastre lá primeiro."
            )
            self.hint_label.setVisible(True)
        else:
            for val, label in options:
                self.combo.addItem(label, val)

        if current_val is not None:
            idx = self.combo.findData(current_val)
            if idx >= 0:
                self.combo.setCurrentIndex(idx)

    def value(self) -> Any:
        return self.combo.currentData()


class AddRecordDialog(QDialog):
    """Formulário dinâmico para inserir um novo registro em qualquer entidade do banco."""

    def __init__(
        self,
        table: TableSpec,
        db: DatabaseManager,
        parent: Optional[QWidget] = None,
    ):
        super().__init__(parent)
        self.table = table
        self.db = db
        self.inserted_pk: Optional[Tuple[Any, ...]] = None
        self._widgets: Dict[str, Tuple[ColumnSpec, QWidget]] = {}

        self.setWindowTitle(f"Adicionar Novo — {table.title}")
        self.setMinimumWidth(560)
        self.resize(600, min(680, 190 + len(table.insertable_columns) * 54))

        root = QVBoxLayout(self)
        root.setContentsMargins(18, 18, 18, 18)
        root.setSpacing(12)

        header_title = QLabel(f"Novo registro em {table.title}")
        header_title.setObjectName("dialogTitle")
        header_sub = QLabel(
            f"Tabela: {table.name}  •  Campos marcados com * são obrigatórios."
        )
        header_sub.setObjectName("dialogSubtitle")
        root.addWidget(header_title)
        root.addWidget(header_sub)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.NoFrame)

        form_container = QWidget()
        form_layout = QFormLayout(form_container)
        form_layout.setContentsMargins(4, 6, 12, 6)
        form_layout.setSpacing(12)
        form_layout.setLabelAlignment(Qt.AlignRight | Qt.AlignVCenter)

        for col in table.insertable_columns:
            label_text = f"{col.label} *" if col.required else col.label
            label = QLabel(label_text)
            if col.required:
                font = label.font()
                font.setBold(True)
                label.setFont(font)

            widget = self._create_field_widget(col)
            self._widgets[col.name] = (col, widget)
            form_layout.addRow(label, widget)

        scroll.setWidget(form_container)
        root.addWidget(scroll, 1)

        buttons = QDialogButtonBox()
        self.btn_save = buttons.addButton("Salvar Registro", QDialogButtonBox.AcceptRole)
        self.btn_save.setObjectName("primaryButton")
        btn_cancel = buttons.addButton("Cancelar", QDialogButtonBox.RejectRole)
        btn_cancel.clicked.connect(self.reject)
        self.btn_save.clicked.connect(self._on_save)
        root.addWidget(buttons)

    def _create_field_widget(self, col: ColumnSpec) -> QWidget:
        if col.fk is not None:
            return ForeignKeySelector(col, self.db, self)

        if col.choices is not None:
            combo = QComboBox()
            if not col.required:
                combo.addItem("(Não informado)", None)
            else:
                combo.addItem("— Selecione —", None)
            for val, text in col.choices:
                combo.addItem(text, val)
            return combo

        if col.sql_type == "boolean":
            cb = QCheckBox("Sim")
            cb.setChecked(bool(col.default))
            return cb

        if col.sql_type == "int":
            if col.required:
                spin = QSpinBox()
                spin.setRange(-2147483647, 2147483647)
                if col.default is not None:
                    spin.setValue(int(col.default))
                return spin
            return OptionalSpinBox(default=col.default if isinstance(col.default, int) else None, parent=self)

        if col.sql_type == "numeric":
            dspin = QDoubleSpinBox()
            dspin.setDecimals(2)
            dspin.setRange(0.0, 99999999.99)
            dspin.setPrefix("R$ ")
            dspin.setSingleStep(10.0)
            return dspin

        if col.sql_type == "date":
            return OptionalDateEdit(required=col.required, parent=self)

        if col.sql_type == "timestamp":
            return OptionalDateTimeEdit(required=col.required, parent=self)

        if col.sql_type == "bytea":
            return BinaryFilePicker(is_image=(col.name == "imagem"), parent=self)

        if col.sql_type == "text":
            edit = QPlainTextEdit()
            edit.setFixedHeight(80)
            if col.placeholder:
                edit.setPlaceholderText(col.placeholder)
            return edit

        # varchar / char
        line = QLineEdit()
        if col.max_length:
            line.setMaxLength(col.max_length)
        if col.placeholder:
            line.setPlaceholderText(col.placeholder)
        return line

    def _extract_value(self, col: ColumnSpec, widget: QWidget) -> Any:
        if isinstance(widget, ForeignKeySelector):
            return widget.value()
        if isinstance(widget, QComboBox):
            return widget.currentData()
        if isinstance(widget, QCheckBox):
            return widget.isChecked()
        if isinstance(widget, OptionalSpinBox):
            return widget.value()
        if isinstance(widget, QSpinBox):
            return widget.value()
        if isinstance(widget, QDoubleSpinBox):
            return Decimal(f"{widget.value():.2f}")
        if isinstance(widget, OptionalDateEdit):
            return widget.value()
        if isinstance(widget, OptionalDateTimeEdit):
            return widget.value()
        if isinstance(widget, BinaryFilePicker):
            return widget.value()
        if isinstance(widget, QPlainTextEdit):
            txt = widget.toPlainText().strip()
            return txt if txt else None
        if isinstance(widget, QLineEdit):
            txt = widget.text().strip()
            return txt if txt else None
        return None

    def _on_save(self):
        payload: Dict[str, Any] = {}
        missing: List[str] = []

        for col_name, (col, widget) in self._widgets.items():
            val = self._extract_value(col, widget)
            if col.required and val is None:
                missing.append(col.label)
            payload[col_name] = val

        if missing:
            QMessageBox.warning(
                self,
                "Campos obrigatórios",
                "Preencha os seguintes campos obrigatórios antes de salvar:\n\n• "
                + "\n• ".join(missing),
            )
            return

        try:
            self.inserted_pk = self.db.insert_row(self.table, payload)
        except Exception as exc:
            QMessageBox.critical(
                self,
                "Erro ao inserir registro",
                format_pg_error(exc),
            )
            return

        self.accept()


class RowDetailDialog(QDialog):
    """Exibe todos os detalhes de uma linha, com pré-visualização e exportação de arquivos BYTEA."""

    def __init__(
        self,
        table: TableSpec,
        row_data: Dict[str, Any],
        parent: Optional[QWidget] = None,
    ):
        super().__init__(parent)
        self.setWindowTitle(f"Detalhes — {table.title}")
        self.setMinimumWidth(520)
        self.resize(580, 520)

        root = QVBoxLayout(self)
        root.setContentsMargins(18, 18, 18, 18)
        root.setSpacing(12)

        title = QLabel(f"Detalhes do registro ({table.title})")
        title.setObjectName("dialogTitle")
        root.addWidget(title)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.NoFrame)

        container = QWidget()
        form = QFormLayout(container)
        form.setContentsMargins(4, 4, 12, 4)
        form.setSpacing(10)
        form.setLabelAlignment(Qt.AlignRight | Qt.AlignTop)

        for col in table.columns:
            lbl = QLabel(f"{col.label}:")
            font = lbl.font()
            font.setBold(True)
            lbl.setFont(font)

            val = row_data.get(col.name)
            if col.sql_type == "bytea":
                form.addRow(lbl, self._build_binary_view(col, val))
            else:
                text = format_cell_value(col, val)
                val_lbl = QLabel(text)
                val_lbl.setWordWrap(True)
                val_lbl.setTextInteractionFlags(Qt.TextSelectableByMouse)
                form.addRow(lbl, val_lbl)

        scroll.setWidget(container)
        root.addWidget(scroll, 1)

        buttons = QDialogButtonBox(QDialogButtonBox.Close)
        buttons.button(QDialogButtonBox.Close).setText("Fechar")
        buttons.rejected.connect(self.reject)
        buttons.accepted.connect(self.accept)
        root.addWidget(buttons)

    def _build_binary_view(self, col: ColumnSpec, raw: Optional[bytes]) -> QWidget:
        wrapper = QWidget()
        layout = QVBoxLayout(wrapper)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(6)

        if not raw:
            layout.addWidget(QLabel("— (Sem arquivo)"))
            return wrapper

        info_row = QHBoxLayout()
        info_row.setContentsMargins(0, 0, 0, 0)
        info_row.addWidget(QLabel(f"Arquivo armazenado ({format_byte_size(len(raw))})"))
        btn_save = QPushButton("Salvar arquivo...")
        btn_save.clicked.connect(lambda: self._save_binary(col.name, raw))
        info_row.addWidget(btn_save)
        info_row.addStretch(1)
        layout.addLayout(info_row)

        pix = QPixmap()
        if pix.loadFromData(raw):
            img_lbl = QLabel()
            img_lbl.setPixmap(
                pix.scaled(320, 220, Qt.KeepAspectRatio, Qt.SmoothTransformation)
            )
            layout.addWidget(img_lbl)

        return wrapper

    def _save_binary(self, default_stem: str, raw: bytes):
        path, _ = QFileDialog.getSaveFileName(
            self, "Salvar Arquivo", f"{default_stem}.bin", "Todos os arquivos (*.*)"
        )
        if not path:
            return
        try:
            Path(path).write_bytes(raw)
            QMessageBox.information(self, "Salvo", f"Arquivo salvo em:\n{path}")
        except OSError as exc:
            QMessageBox.critical(self, "Erro ao salvar", str(exc))


class SqlConsoleDialog(QDialog):
    """Console para executar consultas SELECT personalizadas no banco."""

    SAMPLE_QUERIES = [
        ("Selecionar consulta de exemplo...", ""),
        (
            "Voluntários com Nome e Frente",
            "SELECT v.cpf_pessoa, p.nome, v.e_mail, v.telefone, v.lider, f.nome AS frente\n"
            "FROM voluntario v\n"
            "JOIN pessoa p ON p.cpf = v.cpf_pessoa\n"
            "LEFT JOIN frente f ON f.id = v.id_frente\n"
            "ORDER BY p.nome;",
        ),
        (
            "Crianças e seus Responsáveis",
            "SELECT c.cpf_pessoa AS cpf_crianca, pc.nome AS crianca, "
            "f.tipo_relacao, f.responsavel, pm.nome AS familiar, mf.telefone\n"
            "FROM crianca c\n"
            "JOIN pessoa pc ON pc.cpf = c.cpf_pessoa\n"
            "LEFT JOIN familia f ON f.cpf_crianca = c.cpf_pessoa\n"
            "LEFT JOIN membrofamiliar mf ON mf.cpf_pessoa = f.cpf_membrofamiliar\n"
            "LEFT JOIN pessoa pm ON pm.cpf = mf.cpf_pessoa\n"
            "ORDER BY pc.nome;",
        ),
        (
            "Despesas por Categoria e Frente",
            "SELECT d.id, d.data, d.valor, cd.categoria, f.nome AS frente, e.nome AS evento, d.descricao\n"
            "FROM despesa d\n"
            "LEFT JOIN categoriadespesa cd ON cd.id = d.id_categoriadespesa\n"
            "LEFT JOIN frente f ON f.id = d.id_frente\n"
            "LEFT JOIN evento e ON e.id = d.id_evento\n"
            "ORDER BY d.data DESC;",
        ),
        (
            "Resumo de Estoque por Tipo de Produto",
            "SELECT COALESCE(tipo_produto, 'Não definido') AS tipo, "
            "COUNT(*) AS itens, SUM(COALESCE(qtd_estoque, 0)) AS total_estoque\n"
            "FROM produto\n"
            "GROUP BY tipo_produto\n"
            "ORDER BY total_estoque DESC;",
        ),
    ]

    def __init__(self, db: DatabaseManager, parent: Optional[QWidget] = None):
        super().__init__(parent)
        self.db = db
        self.setWindowTitle("Consulta SQL Livre (Somente Leitura)")
        self.resize(860, 600)

        root = QVBoxLayout(self)
        root.setContentsMargins(16, 16, 16, 16)
        root.setSpacing(10)

        top_bar = QHBoxLayout()
        top_bar.addWidget(QLabel("Exemplos:"))
        self.sample_combo = QComboBox()
        for title, sql_str in self.SAMPLE_QUERIES:
            self.sample_combo.addItem(title, sql_str)
        self.sample_combo.currentIndexChanged.connect(self._apply_sample)
        top_bar.addWidget(self.sample_combo, 1)

        self.btn_run = QPushButton("Executar SELECT (Ctrl+Enter)")
        self.btn_run.setObjectName("primaryButton")
        self.btn_run.clicked.connect(self._execute)
        top_bar.addWidget(self.btn_run)
        root.addLayout(top_bar)

        self.editor = QPlainTextEdit()
        self.editor.setFixedHeight(150)
        self.editor.setFont(QFont("Consolas", 10))
        self.editor.setPlaceholderText("Digite uma consulta SELECT ou WITH ...")
        root.addWidget(self.editor)

        self.status_lbl = QLabel("Pronto para executar consultas SELECT.")
        self.status_lbl.setObjectName("dialogSubtitle")
        root.addWidget(self.status_lbl)

        self.table = QTableWidget()
        self.table.setEditTriggers(QTableWidget.NoEditTriggers)
        self.table.setAlternatingRowColors(True)
        self.table.setSelectionBehavior(QTableWidget.SelectRows)
        root.addWidget(self.table, 1)

        shortcut = QShortcut(QKeySequence("Ctrl+Return"), self)
        shortcut.activated.connect(self._execute)

    def _apply_sample(self):
        sql_str = self.sample_combo.currentData()
        if sql_str:
            self.editor.setPlainText(sql_str)

    def _execute(self):
        raw_sql = self.editor.toPlainText().strip()
        if not raw_sql:
            return
        try:
            headers, rows = self.db.run_select_query(raw_sql)
        except Exception as exc:
            QMessageBox.critical(self, "Erro na consulta SQL", format_pg_error(exc))
            return

        self.table.clear()
        self.table.setColumnCount(len(headers))
        self.table.setHorizontalHeaderLabels(headers)
        self.table.setRowCount(len(rows))

        for r_idx, row in enumerate(rows):
            for c_idx, val in enumerate(row):
                if isinstance(val, (bytes, bytearray, memoryview)):
                    display = f"Arquivo ({format_byte_size(len(val))})"
                elif val is None:
                    display = "—"
                else:
                    display = str(val)
                item = QTableWidgetItem(display)
                self.table.setItem(r_idx, c_idx, item)

        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeToContents)
        self.table.horizontalHeader().setStretchLastSection(True)
        self.status_lbl.setText(f"{len(rows)} registro(s) retornado(s).")
