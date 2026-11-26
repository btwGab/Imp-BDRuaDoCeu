"""Formulário dinâmico CRUD com especializações de Pessoa e relações integradas."""

from __future__ import annotations

import datetime
from decimal import Decimal, InvalidOperation
from typing import Any, Callable, Dict, List, Optional, Tuple

from PyQt5.QtCore import QDate, QDateTime, Qt, QTime
from PyQt5.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDateEdit,
    QDateTimeEdit,
    QDialog,
    QDialogButtonBox,
    QFileDialog,
    QFormLayout,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QSpinBox,
    QStackedWidget,
    QTabWidget,
    QTimeEdit,
    QVBoxLayout,
    QWidget,
)

from db import ColumnInfo, DatabaseManager, TableSchema
from domain_rules import (
    get_fk_filter,
    get_pessoa_tipo_for_table,
    get_produto_tipo_for_table,
)


def _format_size(num_bytes: int) -> str:
    size = float(num_bytes)
    for unit in ("B", "KB", "MB", "GB"):
        if size < 1024.0 or unit == "GB":
            return f"{size:.1f} {unit}" if unit != "B" else f"{int(size)} B"
        size /= 1024.0
    return f"{num_bytes} B"


def _make_scroll_area(content: QWidget, allow_hscroll: bool = False) -> QScrollArea:
    content.setObjectName("scrollContent")
    scroll = QScrollArea()
    scroll.setWidgetResizable(True)
    scroll.setFrameShape(QFrame.NoFrame)
    if not allow_hscroll:
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
    scroll.setWidget(content)
    return scroll


def _build_field_label(table_name: str, col: ColumnInfo) -> QWidget:
    wrapper = QWidget()
    wrapper.setMaximumWidth(230)
    v = QVBoxLayout(wrapper)
    v.setContentsMargins(0, 0, 8, 0)
    v.setSpacing(1)

    is_req = not col.is_nullable and not col.is_serial
    req_mark = " *" if is_req else ""
    pk_mark = "🔑 " if col.is_pk else ""
    name_lbl = QLabel(f"{pk_mark}{col.name}{req_mark}")
    name_lbl.setObjectName("fieldLabelRequired" if is_req else "fieldLabel")
    name_lbl.setAlignment(Qt.AlignRight | Qt.AlignVCenter)

    meta_parts = [col.friendly_type]
    if col.fk_table:
        fk_filter = get_fk_filter(table_name, col.name)
        if fk_filter:
            meta_parts.append(f"FK → {col.fk_table} [{fk_filter.value}]")
        else:
            meta_parts.append(f"FK → {col.fk_table}.{col.fk_column}")
    if col.domain_required:
        meta_parts.append("Obrigatório")

    meta_lbl = QLabel(" · ".join(meta_parts))
    meta_lbl.setObjectName("subtitle")
    meta_lbl.setStyleSheet("font-size: 11px;")
    meta_lbl.setWordWrap(True)
    meta_lbl.setAlignment(Qt.AlignRight | Qt.AlignVCenter)

    v.addWidget(name_lbl)
    v.addWidget(meta_lbl)
    return wrapper


# =========================================================================
# Widgets especializados para o formulário dinâmico de registros
# =========================================================================


class _BaseFieldEditor(QWidget):
    def __init__(self, col: ColumnInfo, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self.col = col
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)

    def get_value(self) -> Any:
        raise NotImplementedError


class _EnumFieldEditor(_BaseFieldEditor):
    """Dropdown exclusivo (QComboBox não editável) para colunas ENUM."""

    def __init__(
        self,
        col: ColumnInfo,
        initial: Any,
        is_edit: bool,
        parent: Optional[QWidget] = None,
    ) -> None:
        super().__init__(col, parent)
        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)

        self.combo = QComboBox()
        self.combo.setEditable(False)
        self.combo.setSizeAdjustPolicy(QComboBox.AdjustToMinimumContentsLengthWithIcon)
        self.combo.setMinimumContentsLength(16)
        self.combo.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)

        if col.is_nullable:
            self.combo.addItem("(Vazio / NULL)", None)

        for val in col.enum_values:
            self.combo.addItem(val, val)

        if is_edit or initial is not None:
            self._select_value(initial)
        else:
            default_selected = False
            if col.default:
                for val in col.enum_values:
                    if f"'{val}'" in col.default:
                        self._select_value(val)
                        default_selected = True
                        break
            if not default_selected and not col.is_nullable and self.combo.count() > 0:
                self.combo.setCurrentIndex(0)

        layout.addWidget(self.combo)

    def _select_value(self, value: Any) -> None:
        for idx in range(self.combo.count()):
            if self.combo.itemData(idx) == value:
                self.combo.setCurrentIndex(idx)
                return

    def get_value(self) -> Any:
        val = self.combo.currentData()
        if val is None and not self.col.is_nullable:
            raise ValueError(f"Selecione uma opção para o campo '{self.col.name}'.")
        return val


class _ForeignKeyFieldEditor(_BaseFieldEditor):
    """Dropdown para colunas com Chave Estrangeira (FK) com validação estrita se obrigatório."""

    def __init__(
        self,
        col: ColumnInfo,
        options: List[Tuple[Any, str]],
        initial: Any,
        filter_hint: str = "",
        parent: Optional[QWidget] = None,
    ) -> None:
        super().__init__(col, parent)
        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)

        self.combo = QComboBox()
        self.combo.setEditable(True)
        self.combo.setInsertPolicy(QComboBox.NoInsert)
        self.combo.setSizeAdjustPolicy(QComboBox.AdjustToMinimumContentsLengthWithIcon)
        self.combo.setMinimumContentsLength(16)
        self.combo.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)

        if col.is_nullable:
            self.combo.addItem("(Vazio / NULL)", None)
        else:
            placeholder = (
                f"— Selecione {col.fk_table} ({filter_hint}) —"
                if filter_hint
                else f"— Selecione {col.fk_table} —"
            )
            self.combo.addItem(placeholder, None)

        for val, display in options:
            self.combo.addItem(display, val)

        if initial is not None:
            found = False
            for idx in range(self.combo.count()):
                if self.combo.itemData(idx) == initial:
                    self.combo.setCurrentIndex(idx)
                    found = True
                    break
            if not found:
                self.combo.addItem(str(initial), initial)
                self.combo.setCurrentIndex(self.combo.count() - 1)
        elif not col.is_nullable and len(options) == 1:
            self.combo.setCurrentIndex(1)
        else:
            self.combo.setCurrentIndex(0)

        if not options and initial is None:
            self.combo.lineEdit().setPlaceholderText(
                f"Nenhum registro disponível em '{col.fk_table}'"
                + (f" ({filter_hint})" if filter_hint else "")
            )

        layout.addWidget(self.combo)

    def get_value(self) -> Any:
        text = self.combo.currentText().strip()
        idx = self.combo.findText(text)
        if idx >= 0:
            data = self.combo.itemData(idx)
            if data is None:
                if not self.col.is_nullable:
                    raise ValueError(
                        f"O campo '{self.col.name}' é obrigatório. Selecione um registro de '{self.col.fk_table}'."
                    )
                return None
            return data

        if not text or text.startswith("— Selecione") or text == "(Vazio / NULL)":
            if not self.col.is_nullable:
                raise ValueError(
                    f"O campo '{self.col.name}' é obrigatório. Selecione um registro de '{self.col.fk_table}'."
                )
            return None

        raw = text.split(" — ", 1)[0].strip()
        if self.col.udt_name in ("int2", "int4", "int8"):
            try:
                return int(raw)
            except ValueError as exc:
                raise ValueError(
                    f"O campo '{self.col.name}' espera um valor válido de '{self.col.fk_table}'."
                ) from exc
        return raw


class _BoolFieldEditor(_BaseFieldEditor):
    def __init__(
        self,
        col: ColumnInfo,
        initial: Any,
        is_edit: bool,
        parent: Optional[QWidget] = None,
    ) -> None:
        super().__init__(col, parent)
        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)

        self.combo = QComboBox()
        self.combo.setSizeAdjustPolicy(QComboBox.AdjustToMinimumContentsLengthWithIcon)
        self.combo.setMinimumContentsLength(16)
        self.combo.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        self.combo.addItem("Não (False)", False)
        self.combo.addItem("Sim (True)", True)
        if col.is_nullable:
            self.combo.addItem("(Vazio / NULL)", None)

        if is_edit or initial is not None:
            target = initial
        elif col.default and "true" in col.default.lower():
            target = True
        elif col.default and "false" in col.default.lower():
            target = False
        elif col.is_nullable:
            target = None
        else:
            target = False

        for idx in range(self.combo.count()):
            if self.combo.itemData(idx) is target:
                self.combo.setCurrentIndex(idx)
                break

        layout.addWidget(self.combo)

    def get_value(self) -> Any:
        return self.combo.currentData()


class _NullableDateEditor(_BaseFieldEditor):
    def __init__(
        self,
        col: ColumnInfo,
        initial: Any,
        is_edit: bool,
        parent: Optional[QWidget] = None,
    ) -> None:
        super().__init__(col, parent)
        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(8)

        self.chk: Optional[QCheckBox] = None
        if col.is_nullable:
            self.chk = QCheckBox("Definir")
            layout.addWidget(self.chk)

        self.edit = QDateEdit()
        self.edit.setCalendarPopup(True)
        self.edit.setDisplayFormat("yyyy-MM-dd")

        if isinstance(initial, datetime.datetime):
            self.edit.setDate(QDate(initial.year, initial.month, initial.day))
            has_val = True
        elif isinstance(initial, datetime.date):
            self.edit.setDate(QDate(initial.year, initial.month, initial.day))
            has_val = True
        else:
            self.edit.setDate(QDate.currentDate())
            has_val = not col.is_nullable

        if self.chk is not None:
            self.chk.setChecked(has_val)
            self.edit.setEnabled(has_val)
            self.chk.toggled.connect(self.edit.setEnabled)

        layout.addWidget(self.edit, 1)

    def get_value(self) -> Any:
        if self.chk is not None and not self.chk.isChecked():
            return None
        qd = self.edit.date()
        return datetime.date(qd.year(), qd.month(), qd.day())


class _NullableTimeEditor(_BaseFieldEditor):
    def __init__(
        self,
        col: ColumnInfo,
        initial: Any,
        is_edit: bool,
        parent: Optional[QWidget] = None,
    ) -> None:
        super().__init__(col, parent)
        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(8)

        self.chk: Optional[QCheckBox] = None
        if col.is_nullable:
            self.chk = QCheckBox("Definir")
            layout.addWidget(self.chk)

        self.edit = QTimeEdit()
        self.edit.setDisplayFormat("HH:mm:ss")

        if isinstance(initial, datetime.time):
            self.edit.setTime(QTime(initial.hour, initial.minute, initial.second))
            has_val = True
        else:
            self.edit.setTime(QTime(9, 0, 0))
            has_val = not col.is_nullable

        if self.chk is not None:
            self.chk.setChecked(has_val)
            self.edit.setEnabled(has_val)
            self.chk.toggled.connect(self.edit.setEnabled)

        layout.addWidget(self.edit, 1)

    def get_value(self) -> Any:
        if self.chk is not None and not self.chk.isChecked():
            return None
        qt = self.edit.time()
        return datetime.time(qt.hour(), qt.minute(), qt.second())


class _NullableDateTimeEditor(_BaseFieldEditor):
    def __init__(
        self,
        col: ColumnInfo,
        initial: Any,
        is_edit: bool,
        parent: Optional[QWidget] = None,
    ) -> None:
        super().__init__(col, parent)
        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(8)

        self.chk: Optional[QCheckBox] = None
        if col.is_nullable:
            self.chk = QCheckBox("Definir")
            layout.addWidget(self.chk)

        self.edit = QDateTimeEdit()
        self.edit.setCalendarPopup(True)
        self.edit.setDisplayFormat("yyyy-MM-dd HH:mm:ss")

        if isinstance(initial, datetime.datetime):
            self.edit.setDateTime(
                QDateTime(
                    QDate(initial.year, initial.month, initial.day),
                    QTime(initial.hour, initial.minute, initial.second),
                )
            )
            has_val = True
        else:
            self.edit.setDateTime(QDateTime.currentDateTime())
            has_val = not col.is_nullable

        if self.chk is not None:
            self.chk.setChecked(has_val)
            self.edit.setEnabled(has_val)
            self.chk.toggled.connect(self.edit.setEnabled)

        layout.addWidget(self.edit, 1)

    def get_value(self) -> Any:
        if self.chk is not None and not self.chk.isChecked():
            return None
        qdt = self.edit.dateTime()
        qd = qdt.date()
        qt = qdt.time()
        return datetime.datetime(
            qd.year(), qd.month(), qd.day(), qt.hour(), qt.minute(), qt.second()
        )


class _ByteaFieldEditor(_BaseFieldEditor):
    """Seletor/exportador compacto de arquivos binários (BYTEA)."""

    def __init__(
        self,
        col: ColumnInfo,
        initial: Any,
        parent: Optional[QWidget] = None,
    ) -> None:
        super().__init__(col, parent)
        if isinstance(initial, memoryview):
            self._data: Optional[bytes] = bytes(initial)
        elif isinstance(initial, (bytes, bytearray)):
            self._data = bytes(initial)
        else:
            self._data = None

        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(6)

        self.info_label = QLabel()
        self.info_label.setObjectName("subtitle")
        self.info_label.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
        self.info_label.setMinimumWidth(80)

        self.pick_btn = QPushButton("Carregar")
        self.pick_btn.setStyleSheet("padding: 5px 10px;")
        self.pick_btn.clicked.connect(self._load_file)

        self.save_btn = QPushButton("Exportar")
        self.save_btn.setStyleSheet("padding: 5px 10px;")
        self.save_btn.clicked.connect(self._save_file)

        self.clear_btn = QPushButton("Limpar")
        self.clear_btn.setStyleSheet("padding: 5px 10px;")
        self.clear_btn.clicked.connect(self._clear)

        layout.addWidget(self.info_label, 1)
        layout.addWidget(self.pick_btn)
        layout.addWidget(self.save_btn)
        layout.addWidget(self.clear_btn)

        self._refresh_label()

    def _refresh_label(self) -> None:
        if self._data is not None:
            self.info_label.setText(f"Binário ({_format_size(len(self._data))})")
            self.save_btn.setEnabled(True)
            self.clear_btn.setEnabled(True)
        else:
            self.info_label.setText("Nenhum (NULL)")
            self.save_btn.setEnabled(False)
            self.clear_btn.setEnabled(False)

    def _load_file(self) -> None:
        path, _ = QFileDialog.getOpenFileName(
            self, f"Selecionar arquivo para '{self.col.name}'", "", "Todos os arquivos (*)"
        )
        if path:
            try:
                with open(path, "rb") as f:
                    self._data = f.read()
                self._refresh_label()
            except OSError as exc:
                QMessageBox.warning(self, "Erro ao ler arquivo", str(exc))

    def _save_file(self) -> None:
        if self._data is None:
            return
        path, _ = QFileDialog.getSaveFileName(
            self, f"Exportar '{self.col.name}'", f"{self.col.name}.bin", "Todos os arquivos (*)"
        )
        if path:
            try:
                with open(path, "wb") as f:
                    f.write(self._data)
                QMessageBox.information(self, "Exportado", f"Arquivo salvo em:\n{path}")
            except OSError as exc:
                QMessageBox.warning(self, "Erro ao salvar arquivo", str(exc))

    def _clear(self) -> None:
        self._data = None
        self._refresh_label()

    def get_value(self) -> Any:
        if self._data is None and not self.col.is_nullable:
            raise ValueError(f"O campo '{self.col.name}' exige um arquivo.")
        return self._data


class _TextNumericFieldEditor(_BaseFieldEditor):
    def __init__(
        self,
        col: ColumnInfo,
        initial: Any,
        is_edit: bool,
        read_only: bool = False,
        parent: Optional[QWidget] = None,
    ) -> None:
        super().__init__(col, parent)
        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)

        self.edit = QLineEdit()

        if col.is_serial:
            self.edit.setEnabled(False)
            if is_edit and initial is not None:
                self.edit.setText(str(initial))
            else:
                self.edit.setPlaceholderText("(Gerado automaticamente)")
        else:
            if col.max_length:
                self.edit.setMaxLength(col.max_length)

            if col.udt_name in ("int2", "int4", "int8"):
                self.edit.setPlaceholderText("Número inteiro (ex: 10)")
            elif col.udt_name in ("numeric", "float4", "float8"):
                self.edit.setPlaceholderText("Número decimal (ex: 150.50)")
            elif col.udt_name == "bpchar" and col.max_length == 1:
                self.edit.setPlaceholderText("1 caractere (ex: M ou F)")
            else:
                self.edit.setPlaceholderText(
                    "Obrigatório" if not col.is_nullable else "Opcional (vazio = NULL)"
                )

            if initial is not None:
                val_str = str(initial)
                if col.udt_name == "bpchar":
                    val_str = val_str.strip()
                self.edit.setText(val_str)
            elif not is_edit and col.default is not None:
                cleaned_def = col.default.split("::", 1)[0].strip().strip("'")
                if col.udt_name in ("int2", "int4", "int8") and cleaned_def.lstrip("-").isdigit():
                    self.edit.setText(cleaned_def)

            if read_only:
                self.edit.setEnabled(False)

        layout.addWidget(self.edit)

    def get_value(self) -> Any:
        text = self.edit.text().strip()
        if text == "":
            if not self.col.is_nullable:
                raise ValueError(f"O campo '{self.col.name}' é obrigatório.")
            return None

        if self.col.udt_name in ("int2", "int4", "int8"):
            try:
                return int(text)
            except ValueError as exc:
                raise ValueError(
                    f"O campo '{self.col.name}' deve ser um número inteiro."
                ) from exc

        if self.col.udt_name == "numeric":
            try:
                return Decimal(text.replace(",", "."))
            except InvalidOperation as exc:
                raise ValueError(
                    f"O campo '{self.col.name}' deve ser um valor decimal válido (ex: 120.50)."
                ) from exc

        if self.col.udt_name in ("float4", "float8"):
            try:
                return float(text.replace(",", "."))
            except ValueError as exc:
                raise ValueError(
                    f"O campo '{self.col.name}' deve ser um número válido."
                ) from exc

        return text


def _create_editor_for_column(
    db: DatabaseManager,
    table_name: str,
    col: ColumnInfo,
    initial: Any,
    is_edit: bool,
    read_only: bool = False,
    parent: Optional[QWidget] = None,
) -> _BaseFieldEditor:
    if col.is_serial:
        return _TextNumericFieldEditor(col, initial, is_edit, read_only=True, parent=parent)

    if col.is_enum:
        ed = _EnumFieldEditor(col, initial, is_edit, parent=parent)
        if read_only:
            ed.combo.setEnabled(False)
        return ed

    if col.fk_table and col.fk_column:
        fk_filter = get_fk_filter(table_name, col.name)
        options = db.fetch_fk_options(
            col.fk_table,
            col.fk_column,
            filter_col=fk_filter.column if fk_filter else None,
            filter_val=fk_filter.value if fk_filter else None,
        )
        ed = _ForeignKeyFieldEditor(
            col,
            options,
            initial,
            filter_hint=fk_filter.value if fk_filter else "",
            parent=parent,
        )
        if read_only:
            ed.combo.setEnabled(False)
        return ed

    if col.udt_name == "bool":
        return _BoolFieldEditor(col, initial, is_edit, parent=parent)

    if col.udt_name == "date":
        return _NullableDateEditor(col, initial, is_edit, parent=parent)

    if col.udt_name in ("time", "timetz"):
        return _NullableTimeEditor(col, initial, is_edit, parent=parent)

    if col.udt_name in ("timestamp", "timestamptz"):
        return _NullableDateTimeEditor(col, initial, is_edit, parent=parent)

    if col.udt_name == "bytea":
        return _ByteaFieldEditor(col, initial, parent=parent)

    return _TextNumericFieldEditor(col, initial, is_edit, read_only=read_only, parent=parent)


# =========================================================================
# Seção Reutilizável de Dados Pessoais (Pessoa) para Especializações
# =========================================================================


def _fallback_pessoa_schema() -> TableSchema:
    return TableSchema(
        name="pessoa",
        schema="public",
        pk_columns=["cpf"],
        columns=[
            ColumnInfo("cpf", "character varying", "varchar", False, None, None, None, None, is_pk=True),
            ColumnInfo("nome", "character varying", "varchar", False, None, None, None, None),
            ColumnInfo("data_nascimento", "date", "date", True, None, None, None, None),
            ColumnInfo("sexo", "character", "bpchar", True, None, 1, None, None),
            ColumnInfo("tipo_pessoa", "USER-DEFINED", "tipo_pessoa_enum", False, None, None, None, None),
            ColumnInfo("cidade", "character varying", "varchar", True, None, None, None, None),
            ColumnInfo("estado", "character varying", "varchar", True, None, None, None, None),
            ColumnInfo("bairro", "character varying", "varchar", True, None, None, None, None),
            ColumnInfo("rua", "character varying", "varchar", True, None, None, None, None),
            ColumnInfo("numero", "integer", "int4", True, None, None, None, None),
            ColumnInfo("cep", "character varying", "varchar", True, None, None, None, None),
        ],
    )


class PessoaFormSection(QWidget):
    """Aba de dados pessoais (tabela Pessoa) embutida em Voluntário, Criança e Membro Familiar."""

    def __init__(
        self,
        db: DatabaseManager,
        fixed_tipo: str,
        initial_pessoa: Optional[Dict[str, Any]] = None,
        is_edit: bool = False,
        parent: Optional[QWidget] = None,
    ) -> None:
        super().__init__(parent)
        self.db = db
        self.fixed_tipo = fixed_tipo
        self.is_edit = is_edit
        self.editors: Dict[str, _BaseFieldEditor] = {}

        pessoa_tbl = db.resolve_table_name("pessoa") or "pessoa"
        try:
            self.pessoa_schema = db.get_table_schema(pessoa_tbl)
        except Exception:
            self.pessoa_schema = _fallback_pessoa_schema()

        initial = initial_pessoa or {}

        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)

        container = QWidget()
        form = QFormLayout(container)
        form.setSpacing(10)
        form.setContentsMargins(10, 12, 14, 12)
        form.setLabelAlignment(Qt.AlignRight | Qt.AlignVCenter)
        form.setFieldGrowthPolicy(QFormLayout.ExpandingFieldsGrow)

        tipo_banner = QLabel(f"Tipo de Pessoa definido automaticamente: {fixed_tipo}")
        tipo_banner.setObjectName("badge")
        form.addRow(QLabel(""), tipo_banner)

        for col in self.pessoa_schema.columns:
            if col.name.lower() == "tipo_pessoa":
                continue
            read_only = is_edit and col.name.lower() == "cpf"
            editor = _create_editor_for_column(
                db,
                self.pessoa_schema.name,
                col,
                initial.get(col.name),
                is_edit=is_edit,
                read_only=read_only,
                parent=container,
            )
            self.editors[col.name] = editor
            form.addRow(_build_field_label(self.pessoa_schema.name, col), editor)

        root.addWidget(_make_scroll_area(container), 1)

    def collect_and_validate(self) -> Dict[str, Any]:
        data: Dict[str, Any] = {}
        for col in self.pessoa_schema.columns:
            if col.name.lower() == "tipo_pessoa":
                data[col.name] = self.fixed_tipo
                continue
            data[col.name] = self.editors[col.name].get_value()
        return data


def _fallback_produto_schema() -> TableSchema:
    return TableSchema(
        name="produto",
        schema="public",
        pk_columns=["id"],
        columns=[
            ColumnInfo("id", "integer", "int4", False, "nextval('produto_id_seq')", None, None, None, is_pk=True, is_serial=True),
            ColumnInfo("descricao", "character varying", "varchar", False, None, None, None, None),
            ColumnInfo("qtd_estoque", "integer", "int4", True, "0", None, None, None),
            ColumnInfo("tipo_produto", "USER-DEFINED", "tipo_produto_enum", False, None, None, None, None),
        ],
    )


class ProdutoFormSection(QWidget):
    """Aba de dados do Produto embutida em Alimento, Vestuário, Brinquedo e Limpeza."""

    def __init__(
        self,
        db: DatabaseManager,
        fixed_tipo: str,
        initial_produto: Optional[Dict[str, Any]] = None,
        is_edit: bool = False,
        parent: Optional[QWidget] = None,
    ) -> None:
        super().__init__(parent)
        self.db = db
        self.fixed_tipo = fixed_tipo
        self.is_edit = is_edit
        self.editors: Dict[str, _BaseFieldEditor] = {}

        prod_tbl = db.resolve_table_name("produto") or "produto"
        try:
            self.produto_schema = db.get_table_schema(prod_tbl)
        except Exception:
            self.produto_schema = _fallback_produto_schema()

        initial = initial_produto or {}

        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)

        container = QWidget()
        form = QFormLayout(container)
        form.setSpacing(10)
        form.setContentsMargins(10, 12, 14, 12)
        form.setLabelAlignment(Qt.AlignRight | Qt.AlignVCenter)
        form.setFieldGrowthPolicy(QFormLayout.ExpandingFieldsGrow)

        tipo_banner = QLabel(f"Tipo de Produto definido automaticamente: {fixed_tipo}")
        tipo_banner.setObjectName("badge")
        form.addRow(QLabel(""), tipo_banner)

        for col in self.produto_schema.columns:
            if col.name.lower() == "tipo_produto":
                continue
            editor = _create_editor_for_column(
                db,
                self.produto_schema.name,
                col,
                initial.get(col.name),
                is_edit=is_edit,
                read_only=col.is_serial,
                parent=container,
            )
            self.editors[col.name] = editor
            form.addRow(_build_field_label(self.produto_schema.name, col), editor)

        root.addWidget(_make_scroll_area(container), 1)

    def collect_and_validate(self) -> Dict[str, Any]:
        data: Dict[str, Any] = {}
        for col in self.produto_schema.columns:
            if col.is_serial:
                continue
            if col.name.lower() == "tipo_produto":
                data[col.name] = self.fixed_tipo
                continue
            data[col.name] = self.editors[col.name].get_value()
        return data


# =========================================================================
# Seções de Vínculos Multi-Relação
# =========================================================================


class _NewMembroFamiliarCard(QFrame):
    """Cartão inline para criar um NOVO Membro Familiar (Pessoa + MembroFamiliar + Familia) na aba da Criança."""

    def __init__(
        self,
        relacao_options: List[Tuple[Any, str]],
        on_remove: Callable[[QFrame], None],
        responsavel: bool = False,
        parent: Optional[QWidget] = None,
    ) -> None:
        super().__init__(parent)
        self.setObjectName("relationRow")
        self.mode = "new"

        layout = QVBoxLayout(self)
        layout.setContentsMargins(12, 10, 12, 10)
        layout.setSpacing(8)

        # Cabeçalho do card
        head = QHBoxLayout()
        badge = QLabel("Novo Membro Familiar")
        badge.setObjectName("badge")
        self.resp_chk = QCheckBox("Responsável legal")
        self.resp_chk.setChecked(responsavel)

        remove_btn = QPushButton("✕")
        remove_btn.setObjectName("smallDangerBtn")
        remove_btn.setFixedWidth(34)
        remove_btn.setToolTip("Remover membro familiar")
        remove_btn.clicked.connect(lambda: on_remove(self))

        head.addWidget(badge)
        head.addStretch()
        head.addWidget(self.resp_chk)
        head.addWidget(remove_btn)
        layout.addLayout(head)

        # Linha 1: CPF *, Nome *, Relação *
        row1 = QHBoxLayout()
        row1.setSpacing(8)
        self.cpf_edit = QLineEdit()
        self.cpf_edit.setPlaceholderText("CPF *")

        self.nome_edit = QLineEdit()
        self.nome_edit.setPlaceholderText("Nome completo *")

        self.rel_combo = QComboBox()
        self.rel_combo.setSizeAdjustPolicy(QComboBox.AdjustToMinimumContentsLengthWithIcon)
        self.rel_combo.setMinimumContentsLength(12)
        self.rel_combo.addItem("— Relação * —", None)
        for val, display in relacao_options:
            self.rel_combo.addItem(display, val)

        row1.addWidget(self.cpf_edit, 2)
        row1.addWidget(self.nome_edit, 3)
        row1.addWidget(self.rel_combo, 2)
        layout.addLayout(row1)

        # Linha 2: Telefone, E-mail, Profissão, Escolaridade
        row2 = QHBoxLayout()
        row2.setSpacing(8)
        self.tel_edit = QLineEdit()
        self.tel_edit.setPlaceholderText("Telefone")

        self.email_edit = QLineEdit()
        self.email_edit.setPlaceholderText("E-mail")

        self.prof_edit = QLineEdit()
        self.prof_edit.setPlaceholderText("Profissão")

        self.esc_edit = QLineEdit()
        self.esc_edit.setPlaceholderText("Escolaridade")

        row2.addWidget(self.tel_edit, 2)
        row2.addWidget(self.email_edit, 2)
        row2.addWidget(self.prof_edit, 2)
        row2.addWidget(self.esc_edit, 2)
        layout.addLayout(row2)

        # Linha 3: Sexo, Data de nascimento, Mesmo endereço da criança
        row3 = QHBoxLayout()
        row3.setSpacing(8)
        self.sexo_edit = QLineEdit()
        self.sexo_edit.setMaxLength(1)
        self.sexo_edit.setPlaceholderText("Sexo (M/F)")
        self.sexo_edit.setMaximumWidth(95)

        self.nasc_chk = QCheckBox("Nasc.:")
        self.nasc_edit = QDateEdit()
        self.nasc_edit.setCalendarPopup(True)
        self.nasc_edit.setDisplayFormat("yyyy-MM-dd")
        self.nasc_edit.setDate(QDate(1990, 1, 1))
        self.nasc_edit.setEnabled(False)
        self.nasc_chk.toggled.connect(self.nasc_edit.setEnabled)

        self.same_addr_chk = QCheckBox("Usar mesmo endereço da criança")
        self.same_addr_chk.setChecked(True)

        row3.addWidget(self.sexo_edit)
        row3.addWidget(self.nasc_chk)
        row3.addWidget(self.nasc_edit)
        row3.addSpacing(8)
        row3.addWidget(self.same_addr_chk, 1)
        layout.addLayout(row3)

        # Linha 4 (Endereço próprio opcional)
        self.addr_widget = QWidget()
        addr_layout = QHBoxLayout(self.addr_widget)
        addr_layout.setContentsMargins(0, 0, 0, 0)
        addr_layout.setSpacing(6)

        self.cidade_edit = QLineEdit()
        self.cidade_edit.setPlaceholderText("Cidade")
        self.estado_edit = QLineEdit()
        self.estado_edit.setPlaceholderText("UF")
        self.estado_edit.setMaximumWidth(55)
        self.bairro_edit = QLineEdit()
        self.bairro_edit.setPlaceholderText("Bairro")
        self.rua_edit = QLineEdit()
        self.rua_edit.setPlaceholderText("Rua")
        self.num_edit = QLineEdit()
        self.num_edit.setPlaceholderText("Nº")
        self.num_edit.setMaximumWidth(68)
        self.cep_edit = QLineEdit()
        self.cep_edit.setPlaceholderText("CEP")
        self.cep_edit.setMaximumWidth(95)

        addr_layout.addWidget(self.cidade_edit, 2)
        addr_layout.addWidget(self.estado_edit)
        addr_layout.addWidget(self.bairro_edit, 2)
        addr_layout.addWidget(self.rua_edit, 2)
        addr_layout.addWidget(self.num_edit)
        addr_layout.addWidget(self.cep_edit)

        self.addr_widget.setVisible(False)
        self.same_addr_chk.toggled.connect(lambda checked: self.addr_widget.setVisible(not checked))
        layout.addWidget(self.addr_widget)

    def collect(self, index: int, crianca_pessoa: Dict[str, Any]) -> Dict[str, Any]:
        cpf = self.cpf_edit.text().strip()
        nome = self.nome_edit.text().strip()
        rel_id = self.rel_combo.currentData()

        if not cpf:
            raise ValueError(f"Membro Familiar #{index}: informe o CPF.")
        if not nome:
            raise ValueError(f"Membro Familiar #{index}: informe o Nome.")
        if rel_id is None:
            raise ValueError(f"Membro Familiar #{index}: selecione o tipo de Relação.")

        data_nasc = None
        if self.nasc_chk.isChecked():
            qd = self.nasc_edit.date()
            data_nasc = datetime.date(qd.year(), qd.month(), qd.day())

        if self.same_addr_chk.isChecked():
            cidade = crianca_pessoa.get("cidade")
            estado = crianca_pessoa.get("estado")
            bairro = crianca_pessoa.get("bairro")
            rua = crianca_pessoa.get("rua")
            numero = crianca_pessoa.get("numero")
            cep = crianca_pessoa.get("cep")
        else:
            cidade = self.cidade_edit.text().strip() or None
            estado = self.estado_edit.text().strip() or None
            bairro = self.bairro_edit.text().strip() or None
            rua = self.rua_edit.text().strip() or None
            num_str = self.num_edit.text().strip()
            numero = None
            if num_str:
                try:
                    numero = int(num_str)
                except ValueError as exc:
                    raise ValueError(
                        f"Membro Familiar #{index}: o número do endereço deve ser inteiro."
                    ) from exc
            cep = self.cep_edit.text().strip() or None

        pessoa_data = {
            "cpf": cpf,
            "nome": nome,
            "data_nascimento": data_nasc,
            "sexo": self.sexo_edit.text().strip() or None,
            "tipo_pessoa": "Membro Familiar",
            "cidade": cidade,
            "estado": estado,
            "bairro": bairro,
            "rua": rua,
            "numero": numero,
            "cep": cep,
        }
        membro_data = {
            "telefone": self.tel_edit.text().strip() or None,
            "e_mail": self.email_edit.text().strip() or None,
            "profissao": self.prof_edit.text().strip() or None,
            "escolaridade": self.esc_edit.text().strip() or None,
        }
        return {
            "mode": "new",
            "cpf_membrofamiliar": cpf,
            "pessoa_data": pessoa_data,
            "membro_data": membro_data,
            "relacao": rel_id,
            "responsavel": self.resp_chk.isChecked(),
        }


class _ExistingMembroFamiliarCard(QFrame):
    """Cartão compacto para vincular um Membro Familiar já cadastrado à Criança."""

    def __init__(
        self,
        membro_options: List[Tuple[Any, str]],
        relacao_options: List[Tuple[Any, str]],
        on_remove: Callable[[QFrame], None],
        cpf_membro: Any = None,
        relacao: Any = None,
        responsavel: bool = False,
        parent: Optional[QWidget] = None,
    ) -> None:
        super().__init__(parent)
        self.setObjectName("relationRow")
        self.mode = "existing"

        row_layout = QHBoxLayout(self)
        row_layout.setContentsMargins(10, 8, 10, 8)
        row_layout.setSpacing(8)

        self.membro_combo = QComboBox()
        self.membro_combo.setSizeAdjustPolicy(QComboBox.AdjustToMinimumContentsLengthWithIcon)
        self.membro_combo.setMinimumContentsLength(14)
        self.membro_combo.addItem("— Membro Familiar existente * —", None)
        for val, display in membro_options:
            self.membro_combo.addItem(display, val)
        if cpf_membro is not None:
            for i in range(self.membro_combo.count()):
                if self.membro_combo.itemData(i) == cpf_membro:
                    self.membro_combo.setCurrentIndex(i)
                    break

        self.rel_combo = QComboBox()
        self.rel_combo.setSizeAdjustPolicy(QComboBox.AdjustToMinimumContentsLengthWithIcon)
        self.rel_combo.setMinimumContentsLength(10)
        self.rel_combo.addItem("— Relação * —", None)
        for val, display in relacao_options:
            self.rel_combo.addItem(display, val)
        if relacao is not None:
            for i in range(self.rel_combo.count()):
                if self.rel_combo.itemData(i) == relacao:
                    self.rel_combo.setCurrentIndex(i)
                    break

        self.resp_chk = QCheckBox("Responsável")
        self.resp_chk.setChecked(responsavel)

        remove_btn = QPushButton("✕")
        remove_btn.setObjectName("smallDangerBtn")
        remove_btn.setFixedWidth(34)
        remove_btn.setToolTip("Remover vínculo familiar")
        remove_btn.clicked.connect(lambda: on_remove(self))

        row_layout.addWidget(self.membro_combo, 3)
        row_layout.addWidget(self.rel_combo, 2)
        row_layout.addWidget(self.resp_chk)
        row_layout.addWidget(remove_btn)

    def collect(self, index: int, _crianca_pessoa: Dict[str, Any]) -> Dict[str, Any]:
        cpf_m = self.membro_combo.currentData()
        rel_id = self.rel_combo.currentData()
        if cpf_m is None:
            raise ValueError(f"Membro Familiar #{index}: selecione um Membro Familiar.")
        if rel_id is None:
            raise ValueError(f"Membro Familiar #{index}: selecione o tipo de Relação.")
        return {
            "mode": "existing",
            "cpf_membrofamiliar": cpf_m,
            "relacao": rel_id,
            "responsavel": self.resp_chk.isChecked(),
        }


class CriancaFamiliaSection(QWidget):
    """Permite criar novos Membros Familiares e/ou vincular existentes dentro do cadastro da Criança."""

    def __init__(
        self,
        membro_options: List[Tuple[Any, str]],
        relacao_options: List[Tuple[Any, str]],
        initial_rows: Optional[List[Dict[str, Any]]] = None,
        on_count_changed: Optional[Callable[[int], None]] = None,
        parent: Optional[QWidget] = None,
    ) -> None:
        super().__init__(parent)
        self.membro_options = membro_options
        self.relacao_options = relacao_options
        self.on_count_changed = on_count_changed
        self._cards: List[QFrame] = []

        root = QVBoxLayout(self)
        root.setContentsMargins(10, 10, 10, 10)
        root.setSpacing(10)

        header_row = QHBoxLayout()
        header_row.setSpacing(8)
        info = QLabel(
            "Obrigatório informar pelo menos 1 Membro Familiar. "
            "Você pode criar novos Membros Familiares aqui mesmo ou vincular já cadastrados."
        )
        info.setObjectName("subtitle")
        info.setWordWrap(True)

        self.add_new_btn = QPushButton("+ Novo Membro")
        self.add_new_btn.setObjectName("primaryBtn")
        self.add_new_btn.clicked.connect(lambda: self.add_new_membro_card())

        self.add_existing_btn = QPushButton("+ Vincular Existente")
        self.add_existing_btn.setEnabled(bool(membro_options))
        if not membro_options:
            self.add_existing_btn.setToolTip("Ainda não há Membros Familiares cadastrados no banco.")
        self.add_existing_btn.clicked.connect(lambda: self.add_existing_membro_card())

        header_row.addWidget(info, 1)
        header_row.addWidget(self.add_new_btn)
        header_row.addWidget(self.add_existing_btn)
        root.addLayout(header_row)

        if not relacao_options:
            warn = QFrame()
            warn.setObjectName("warningBanner")
            wl = QHBoxLayout(warn)
            wl.setContentsMargins(10, 8, 10, 8)
            lbl = QLabel(
                "Atenção: não há tipos de relação cadastrados em 'relacao'. "
                "Cadastre pelo menos um tipo (ex: Mãe, Pai) antes de salvar."
            )
            lbl.setObjectName("warningText")
            lbl.setWordWrap(True)
            wl.addWidget(lbl)
            root.addWidget(warn)

        self.list_container = QWidget()
        self.list_layout = QVBoxLayout(self.list_container)
        self.list_layout.setContentsMargins(2, 2, 2, 2)
        self.list_layout.setSpacing(10)
        self.list_layout.addStretch()

        root.addWidget(_make_scroll_area(self.list_container), 1)

        if initial_rows:
            for item in initial_rows:
                self.add_existing_membro_card(
                    cpf_membro=item.get("cpf_membrofamiliar"),
                    relacao=item.get("relacao"),
                    responsavel=bool(item.get("responsavel", False)),
                )
        else:
            # Ao criar Criança, já abre com 1 cartão de Novo Membro Familiar pronto para preencher
            self.add_new_membro_card(responsavel=True)

    @property
    def count(self) -> int:
        return len(self._cards)

    def add_new_membro_card(self, responsavel: bool = False) -> _NewMembroFamiliarCard:
        card = _NewMembroFamiliarCard(
            relacao_options=self.relacao_options,
            on_remove=self._remove_card,
            responsavel=responsavel,
        )
        self._cards.append(card)
        self.list_layout.insertWidget(self.list_layout.count() - 1, card)
        self._notify()
        return card

    def add_existing_membro_card(
        self,
        cpf_membro: Any = None,
        relacao: Any = None,
        responsavel: bool = False,
    ) -> _ExistingMembroFamiliarCard:
        card = _ExistingMembroFamiliarCard(
            membro_options=self.membro_options,
            relacao_options=self.relacao_options,
            on_remove=self._remove_card,
            cpf_membro=cpf_membro,
            relacao=relacao,
            responsavel=responsavel,
        )
        self._cards.append(card)
        self.list_layout.insertWidget(self.list_layout.count() - 1, card)
        self._notify()
        return card

    def _remove_card(self, card: QFrame) -> None:
        self._cards = [c for c in self._cards if c is not card]
        card.setParent(None)
        card.deleteLater()
        self._notify()

    def _notify(self) -> None:
        if self.on_count_changed:
            self.on_count_changed(len(self._cards))

    def collect_and_validate(self, crianca_pessoa: Dict[str, Any]) -> List[Dict[str, Any]]:
        if not self._cards:
            raise ValueError(
                "É obrigatório informar pelo menos 1 Membro Familiar na aba 'Membros Familiares'."
            )
        crianca_cpf = str(crianca_pessoa.get("cpf", "")).strip()
        results: List[Dict[str, Any]] = []
        seen_cpfs = set()
        for idx, card in enumerate(self._cards, start=1):
            entry = card.collect(idx, crianca_pessoa)
            cpf_m = str(entry["cpf_membrofamiliar"]).strip()
            if crianca_cpf and cpf_m == crianca_cpf:
                raise ValueError(
                    f"Membro Familiar #{idx}: o CPF do membro familiar não pode ser igual ao CPF da criança."
                )
            if cpf_m in seen_cpfs:
                raise ValueError(
                    f"Membro Familiar #{idx}: o CPF '{cpf_m}' foi informado mais de uma vez."
                )
            seen_cpfs.add(cpf_m)
            results.append(entry)
        return results


class MembroCriancasSection(QWidget):
    """Gerencia o vínculo obrigatório (>= 1 Criança) ao criar/editar Membro Familiar separadamente."""

    def __init__(
        self,
        crianca_options: List[Tuple[Any, str]],
        relacao_options: List[Tuple[Any, str]],
        initial_rows: Optional[List[Dict[str, Any]]] = None,
        on_count_changed: Optional[Callable[[int], None]] = None,
        parent: Optional[QWidget] = None,
    ) -> None:
        super().__init__(parent)
        self.crianca_options = crianca_options
        self.relacao_options = relacao_options
        self.on_count_changed = on_count_changed
        self._rows: List[Tuple[QFrame, QComboBox, QComboBox, QCheckBox]] = []

        root = QVBoxLayout(self)
        root.setContentsMargins(10, 10, 10, 10)
        root.setSpacing(10)

        header_row = QHBoxLayout()
        info = QLabel(
            "Não pode existir Membro Familiar sem vínculo com pelo menos 1 Criança. "
            "Selecione uma ou mais crianças abaixo."
        )
        info.setObjectName("subtitle")
        info.setWordWrap(True)

        self.add_btn = QPushButton("+ Vincular Criança")
        self.add_btn.setObjectName("primaryBtn")
        self.add_btn.clicked.connect(lambda: self.add_row())

        header_row.addWidget(info, 1)
        header_row.addWidget(self.add_btn)
        root.addLayout(header_row)

        if not crianca_options or not relacao_options:
            warn = QFrame()
            warn.setObjectName("warningBanner")
            wl = QHBoxLayout(warn)
            wl.setContentsMargins(10, 8, 10, 8)
            missing = []
            if not crianca_options:
                missing.append("crianca")
            if not relacao_options:
                missing.append("relacao")
            lbl = QLabel(
                f"Atenção: não há registros disponíveis em {', '.join(missing)}. "
                "Cadastre esses pré-requisitos antes de salvar."
            )
            lbl.setObjectName("warningText")
            lbl.setWordWrap(True)
            wl.addWidget(lbl)
            root.addWidget(warn)

        self.list_container = QWidget()
        self.list_layout = QVBoxLayout(self.list_container)
        self.list_layout.setContentsMargins(2, 2, 2, 2)
        self.list_layout.setSpacing(8)
        self.list_layout.addStretch()

        root.addWidget(_make_scroll_area(self.list_container), 1)

        if initial_rows:
            for item in initial_rows:
                self.add_row(
                    cpf_crianca=item.get("cpf_crianca"),
                    relacao=item.get("relacao"),
                    responsavel=bool(item.get("responsavel", False)),
                )
        else:
            self.add_row(responsavel=True)

    @property
    def count(self) -> int:
        return len(self._rows)

    def add_row(
        self,
        cpf_crianca: Any = None,
        relacao: Any = None,
        responsavel: bool = False,
    ) -> None:
        card = QFrame()
        card.setObjectName("relationRow")
        row_layout = QHBoxLayout(card)
        row_layout.setContentsMargins(10, 8, 10, 8)
        row_layout.setSpacing(8)

        crianca_combo = QComboBox()
        crianca_combo.setSizeAdjustPolicy(QComboBox.AdjustToMinimumContentsLengthWithIcon)
        crianca_combo.setMinimumContentsLength(14)
        crianca_combo.addItem("— Selecione a Criança * —", None)
        for val, display in self.crianca_options:
            crianca_combo.addItem(display, val)
        if cpf_crianca is not None:
            for i in range(crianca_combo.count()):
                if crianca_combo.itemData(i) == cpf_crianca:
                    crianca_combo.setCurrentIndex(i)
                    break

        rel_combo = QComboBox()
        rel_combo.setSizeAdjustPolicy(QComboBox.AdjustToMinimumContentsLengthWithIcon)
        rel_combo.setMinimumContentsLength(10)
        rel_combo.addItem("— Relação * —", None)
        for val, display in self.relacao_options:
            rel_combo.addItem(display, val)
        if relacao is not None:
            for i in range(rel_combo.count()):
                if rel_combo.itemData(i) == relacao:
                    rel_combo.setCurrentIndex(i)
                    break

        resp_chk = QCheckBox("Responsável")
        resp_chk.setChecked(responsavel)

        remove_btn = QPushButton("✕")
        remove_btn.setObjectName("smallDangerBtn")
        remove_btn.setFixedWidth(34)
        remove_btn.setToolTip("Remover vínculo com criança")
        remove_btn.clicked.connect(lambda: self._remove_row(card))

        row_layout.addWidget(crianca_combo, 3)
        row_layout.addWidget(rel_combo, 2)
        row_layout.addWidget(resp_chk)
        row_layout.addWidget(remove_btn)

        self._rows.append((card, crianca_combo, rel_combo, resp_chk))
        self.list_layout.insertWidget(self.list_layout.count() - 1, card)
        self._notify()

    def _remove_row(self, card: QFrame) -> None:
        self._rows = [r for r in self._rows if r[0] is not card]
        card.setParent(None)
        card.deleteLater()
        self._notify()

    def _notify(self) -> None:
        if self.on_count_changed:
            self.on_count_changed(len(self._rows))

    def collect_and_validate(self, membro_cpf: str) -> List[Dict[str, Any]]:
        if not self._rows:
            raise ValueError(
                "Não pode existir Membro Familiar sem vínculo com pelo menos 1 Criança."
            )
        results: List[Dict[str, Any]] = []
        seen = set()
        for idx, (_, cri_combo, rel_combo, resp_chk) in enumerate(self._rows, start=1):
            cpf_c = cri_combo.currentData()
            rel_id = rel_combo.currentData()
            if cpf_c is None:
                raise ValueError(f"Criança Vinculada #{idx}: selecione uma Criança.")
            if rel_id is None:
                raise ValueError(f"Criança Vinculada #{idx}: selecione o tipo de Relação.")
            if membro_cpf and str(cpf_c).strip() == membro_cpf.strip():
                raise ValueError(
                    f"Criança Vinculada #{idx}: o CPF do Membro Familiar não pode ser igual ao da Criança."
                )
            if cpf_c in seen:
                raise ValueError(
                    f"Criança Vinculada #{idx}: a criança '{cpf_c}' foi adicionada mais de uma vez."
                )
            seen.add(cpf_c)
            results.append(
                {
                    "cpf_crianca": cpf_c,
                    "relacao": rel_id,
                    "responsavel": resp_chk.isChecked(),
                }
            )
        return results


class EventoVoluntariosSection(QWidget):
    """Gerencia 0, 1 ou mais Voluntários escalados no Evento (EscalacaoEvento)."""

    def __init__(
        self,
        voluntario_options: List[Tuple[Any, str]],
        initial_rows: Optional[List[Dict[str, Any]]] = None,
        on_count_changed: Optional[Callable[[int], None]] = None,
        parent: Optional[QWidget] = None,
    ) -> None:
        super().__init__(parent)
        self.voluntario_options = voluntario_options
        self.on_count_changed = on_count_changed
        self._rows: List[Tuple[QFrame, QComboBox]] = []

        root = QVBoxLayout(self)
        root.setContentsMargins(10, 10, 10, 10)
        root.setSpacing(10)

        header_row = QHBoxLayout()
        info = QLabel(
            "Associe 1 ou mais voluntários escalados para este evento "
            "(salvos automaticamente na tabela 'escalacaoevento')."
        )
        info.setObjectName("subtitle")
        info.setWordWrap(True)

        self.add_btn = QPushButton("+ Adicionar Voluntário")
        self.add_btn.setObjectName("primaryBtn")
        self.add_btn.clicked.connect(lambda: self.add_row())

        header_row.addWidget(info, 1)
        header_row.addWidget(self.add_btn)
        root.addLayout(header_row)

        if not voluntario_options:
            warn = QFrame()
            warn.setObjectName("warningBanner")
            wl = QHBoxLayout(warn)
            wl.setContentsMargins(10, 8, 10, 8)
            lbl = QLabel("Nenhum voluntário cadastrado ainda. Cadastre em 'voluntario' para escalar aqui.")
            lbl.setObjectName("warningText")
            lbl.setWordWrap(True)
            wl.addWidget(lbl)
            root.addWidget(warn)

        self.list_container = QWidget()
        self.list_layout = QVBoxLayout(self.list_container)
        self.list_layout.setContentsMargins(2, 2, 2, 2)
        self.list_layout.setSpacing(8)
        self.list_layout.addStretch()

        root.addWidget(_make_scroll_area(self.list_container), 1)

        if initial_rows:
            for item in initial_rows:
                self.add_row(cpf_pessoa=item.get("cpf_pessoa"))

    def add_row(self, cpf_pessoa: Any = None) -> None:
        card = QFrame()
        card.setObjectName("relationRow")
        row_layout = QHBoxLayout(card)
        row_layout.setContentsMargins(10, 8, 10, 8)
        row_layout.setSpacing(8)

        vol_combo = QComboBox()
        vol_combo.addItem("— Selecione o Voluntário —", None)
        for val, display in self.voluntario_options:
            vol_combo.addItem(display, val)
        if cpf_pessoa is not None:
            for i in range(vol_combo.count()):
                if vol_combo.itemData(i) == cpf_pessoa:
                    vol_combo.setCurrentIndex(i)
                    break

        remove_btn = QPushButton("✕")
        remove_btn.setObjectName("smallDangerBtn")
        remove_btn.setFixedWidth(34)
        remove_btn.setToolTip("Remover voluntário")
        remove_btn.clicked.connect(lambda: self._remove_row(card))

        row_layout.addWidget(vol_combo, 1)
        row_layout.addWidget(remove_btn)

        self._rows.append((card, vol_combo))
        self.list_layout.insertWidget(self.list_layout.count() - 1, card)
        self._notify()

    def _remove_row(self, card: QFrame) -> None:
        self._rows = [r for r in self._rows if r[0] is not card]
        card.setParent(None)
        card.deleteLater()
        self._notify()

    def _notify(self) -> None:
        if self.on_count_changed:
            self.on_count_changed(len(self._rows))

    def collect_and_validate(self) -> List[str]:
        results: List[str] = []
        seen = set()
        for idx, (_, combo) in enumerate(self._rows, start=1):
            cpf = combo.currentData()
            if cpf is None:
                raise ValueError(f"Voluntários #{idx}: selecione um voluntário ou remova a linha.")
            if cpf in seen:
                raise ValueError(f"Voluntários #{idx}: o voluntário '{cpf}' está duplicado.")
            seen.add(cpf)
            results.append(cpf)
        return results


class EventoPautaSection(QWidget):
    """Gerencia 0, 1 ou mais Crianças na Pauta do Evento (Pauta + comportamento ENUM)."""

    def __init__(
        self,
        crianca_options: List[Tuple[Any, str]],
        comportamento_enum: List[str],
        initial_rows: Optional[List[Dict[str, Any]]] = None,
        on_count_changed: Optional[Callable[[int], None]] = None,
        parent: Optional[QWidget] = None,
    ) -> None:
        super().__init__(parent)
        self.crianca_options = crianca_options
        self.comportamento_enum = comportamento_enum
        self.on_count_changed = on_count_changed
        self._rows: List[Tuple[QFrame, QComboBox, QComboBox]] = []

        root = QVBoxLayout(self)
        root.setContentsMargins(10, 10, 10, 10)
        root.setSpacing(10)

        header_row = QHBoxLayout()
        info = QLabel(
            "Inclua 1 ou mais crianças na pauta deste evento com avaliação de comportamento "
            "(salvas automaticamente na tabela 'pauta')."
        )
        info.setObjectName("subtitle")
        info.setWordWrap(True)

        self.add_btn = QPushButton("+ Adicionar Criança na Pauta")
        self.add_btn.setObjectName("primaryBtn")
        self.add_btn.clicked.connect(lambda: self.add_row())

        header_row.addWidget(info, 1)
        header_row.addWidget(self.add_btn)
        root.addLayout(header_row)

        if not crianca_options:
            warn = QFrame()
            warn.setObjectName("warningBanner")
            wl = QHBoxLayout(warn)
            wl.setContentsMargins(10, 8, 10, 8)
            lbl = QLabel("Nenhuma criança cadastrada ainda. Cadastre em 'crianca' para incluir na pauta.")
            lbl.setObjectName("warningText")
            lbl.setWordWrap(True)
            wl.addWidget(lbl)
            root.addWidget(warn)

        self.list_container = QWidget()
        self.list_layout = QVBoxLayout(self.list_container)
        self.list_layout.setContentsMargins(2, 2, 2, 2)
        self.list_layout.setSpacing(8)
        self.list_layout.addStretch()

        root.addWidget(_make_scroll_area(self.list_container), 1)

        if initial_rows:
            for item in initial_rows:
                self.add_row(
                    cpf_pessoa=item.get("cpf_pessoa"),
                    comportamento=item.get("comportamento"),
                )

    def add_row(self, cpf_pessoa: Any = None, comportamento: Any = None) -> None:
        card = QFrame()
        card.setObjectName("relationRow")
        row_layout = QHBoxLayout(card)
        row_layout.setContentsMargins(10, 8, 10, 8)
        row_layout.setSpacing(8)

        crianca_combo = QComboBox()
        crianca_combo.addItem("— Selecione a Criança —", None)
        for val, display in self.crianca_options:
            crianca_combo.addItem(display, val)
        if cpf_pessoa is not None:
            for i in range(crianca_combo.count()):
                if crianca_combo.itemData(i) == cpf_pessoa:
                    crianca_combo.setCurrentIndex(i)
                    break

        comp_combo = QComboBox()
        comp_combo.addItem("Comportamento (Vazio)", None)
        for ev in self.comportamento_enum:
            comp_combo.addItem(ev, ev)
        if comportamento is not None:
            for i in range(comp_combo.count()):
                if comp_combo.itemData(i) == comportamento:
                    comp_combo.setCurrentIndex(i)
                    break

        remove_btn = QPushButton("✕")
        remove_btn.setObjectName("smallDangerBtn")
        remove_btn.setFixedWidth(34)
        remove_btn.setToolTip("Remover criança da pauta")
        remove_btn.clicked.connect(lambda: self._remove_row(card))

        row_layout.addWidget(crianca_combo, 3)
        row_layout.addWidget(comp_combo, 2)
        row_layout.addWidget(remove_btn)

        self._rows.append((card, crianca_combo, comp_combo))
        self.list_layout.insertWidget(self.list_layout.count() - 1, card)
        self._notify()

    def _remove_row(self, card: QFrame) -> None:
        self._rows = [r for r in self._rows if r[0] is not card]
        card.setParent(None)
        card.deleteLater()
        self._notify()

    def _notify(self) -> None:
        if self.on_count_changed:
            self.on_count_changed(len(self._rows))

    def collect_and_validate(self) -> List[Dict[str, Any]]:
        results: List[Dict[str, Any]] = []
        seen = set()
        for idx, (_, crianca_combo, comp_combo) in enumerate(self._rows, start=1):
            cpf = crianca_combo.currentData()
            if cpf is None:
                raise ValueError(f"Pauta #{idx}: selecione uma criança ou remova a linha.")
            if cpf in seen:
                raise ValueError(f"Pauta #{idx}: a criança '{cpf}' está duplicada na pauta.")
            seen.add(cpf)
            results.append(
                {
                    "cpf_pessoa": cpf,
                    "comportamento": comp_combo.currentData(),
                }
            )
        return results


class EventoDespesasSection(QWidget):
    """Gerencia 0, 1 ou mais Despesas associadas diretamente ao Evento."""

    def __init__(
        self,
        categoria_options: List[Tuple[Any, str]],
        initial_rows: Optional[List[Dict[str, Any]]] = None,
        on_count_changed: Optional[Callable[[int], None]] = None,
        parent: Optional[QWidget] = None,
    ) -> None:
        super().__init__(parent)
        self.categoria_options = categoria_options
        self.on_count_changed = on_count_changed
        self._rows: List[Tuple[QFrame, Optional[int], QDateTimeEdit, QLineEdit, QComboBox, QLineEdit]] = []

        root = QVBoxLayout(self)
        root.setContentsMargins(10, 10, 10, 10)
        root.setSpacing(10)

        header_row = QHBoxLayout()
        info = QLabel(
            "Adicione 1 ou mais despesas relacionadas a este evento. "
            "A Frente do evento será vinculada automaticamente em cada despesa."
        )
        info.setObjectName("subtitle")
        info.setWordWrap(True)

        self.add_btn = QPushButton("+ Adicionar Despesa")
        self.add_btn.setObjectName("primaryBtn")
        self.add_btn.clicked.connect(lambda: self.add_row())

        header_row.addWidget(info, 1)
        header_row.addWidget(self.add_btn)
        root.addLayout(header_row)

        if not categoria_options:
            warn = QFrame()
            warn.setObjectName("warningBanner")
            wl = QHBoxLayout(warn)
            wl.setContentsMargins(10, 8, 10, 8)
            lbl = QLabel(
                "Nenhuma Categoria de Despesa cadastrada ainda. "
                "Cadastre em 'categoriadespesa' antes de lançar despesas no evento."
            )
            lbl.setObjectName("warningText")
            lbl.setWordWrap(True)
            wl.addWidget(lbl)
            root.addWidget(warn)

        self.list_container = QWidget()
        self.list_layout = QVBoxLayout(self.list_container)
        self.list_layout.setContentsMargins(2, 2, 2, 2)
        self.list_layout.setSpacing(8)
        self.list_layout.addStretch()

        root.addWidget(_make_scroll_area(self.list_container), 1)

        if initial_rows:
            for item in initial_rows:
                self.add_row(
                    despesa_id=item.get("id"),
                    data=item.get("data"),
                    valor=item.get("valor"),
                    id_categoria=item.get("id_categoriadespesa"),
                    descricao=item.get("descricao"),
                )

    def add_row(
        self,
        despesa_id: Optional[int] = None,
        data: Any = None,
        valor: Any = None,
        id_categoria: Any = None,
        descricao: Any = None,
    ) -> None:
        card = QFrame()
        card.setObjectName("relationRow")
        card_layout = QVBoxLayout(card)
        card_layout.setContentsMargins(10, 8, 10, 8)
        card_layout.setSpacing(6)

        top_line = QHBoxLayout()
        top_line.setSpacing(8)

        dt_edit = QDateTimeEdit()
        dt_edit.setCalendarPopup(True)
        dt_edit.setDisplayFormat("yyyy-MM-dd HH:mm:ss")
        if isinstance(data, datetime.datetime):
            dt_edit.setDateTime(
                QDateTime(
                    QDate(data.year, data.month, data.day),
                    QTime(data.hour, data.minute, data.second),
                )
            )
        else:
            dt_edit.setDateTime(QDateTime.currentDateTime())

        valor_edit = QLineEdit()
        valor_edit.setPlaceholderText("Valor R$ (ex: 120.50) *")
        if valor is not None:
            valor_edit.setText(str(valor))

        cat_combo = QComboBox()
        cat_combo.addItem("— Categoria * —", None)
        for val, display in self.categoria_options:
            cat_combo.addItem(display, val)
        if id_categoria is not None:
            for i in range(cat_combo.count()):
                if cat_combo.itemData(i) == id_categoria:
                    cat_combo.setCurrentIndex(i)
                    break

        remove_btn = QPushButton("✕")
        remove_btn.setObjectName("smallDangerBtn")
        remove_btn.setFixedWidth(34)
        remove_btn.setToolTip("Remover despesa")
        remove_btn.clicked.connect(lambda: self._remove_row(card))

        top_line.addWidget(dt_edit, 2)
        top_line.addWidget(valor_edit, 2)
        top_line.addWidget(cat_combo, 2)
        top_line.addWidget(remove_btn)

        desc_edit = QLineEdit()
        desc_edit.setPlaceholderText("Descrição da despesa (opcional)")
        if descricao is not None:
            desc_edit.setText(str(descricao))

        card_layout.addLayout(top_line)
        card_layout.addWidget(desc_edit)

        self._rows.append((card, despesa_id, dt_edit, valor_edit, cat_combo, desc_edit))
        self.list_layout.insertWidget(self.list_layout.count() - 1, card)
        self._notify()

    def _remove_row(self, card: QFrame) -> None:
        self._rows = [r for r in self._rows if r[0] is not card]
        card.setParent(None)
        card.deleteLater()
        self._notify()

    def _notify(self) -> None:
        if self.on_count_changed:
            self.on_count_changed(len(self._rows))

    def collect_and_validate(self) -> List[Dict[str, Any]]:
        results: List[Dict[str, Any]] = []
        for idx, (_, desp_id, dt_edit, valor_edit, cat_combo, desc_edit) in enumerate(
            self._rows, start=1
        ):
            raw_val = valor_edit.text().strip()
            if not raw_val:
                raise ValueError(f"Despesa #{idx}: informe o valor.")
            try:
                dec_val = Decimal(raw_val.replace(",", "."))
            except InvalidOperation as exc:
                raise ValueError(f"Despesa #{idx}: valor inválido ('{raw_val}').") from exc
            if dec_val < 0:
                raise ValueError(f"Despesa #{idx}: o valor não pode ser negativo.")

            cat_id = cat_combo.currentData()
            if cat_id is None:
                raise ValueError(f"Despesa #{idx}: selecione a categoria da despesa.")

            qdt = dt_edit.dateTime()
            qd = qdt.date()
            qt = qdt.time()
            dt_py = datetime.datetime(
                qd.year(), qd.month(), qd.day(), qt.hour(), qt.minute(), qt.second()
            )
            desc = desc_edit.text().strip() or None
            results.append(
                {
                    "id": desp_id,
                    "data": dt_py,
                    "valor": dec_val,
                    "id_categoriadespesa": cat_id,
                    "descricao": desc,
                }
            )
        return results


class DoacaoDinheiroSection(QWidget):
    """Aba dinâmica de atributos para DoacaoDinheiro (valor)."""

    def __init__(
        self,
        initial_valor: Any = None,
        parent: Optional[QWidget] = None,
    ) -> None:
        super().__init__(parent)
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)

        container = QWidget()
        form = QFormLayout(container)
        form.setSpacing(12)
        form.setContentsMargins(14, 16, 16, 16)
        form.setLabelAlignment(Qt.AlignRight | Qt.AlignVCenter)
        form.setFieldGrowthPolicy(QFormLayout.ExpandingFieldsGrow)

        info = QLabel(
            "Os dados abaixo serão salvos automaticamente na tabela 'doacaodinheiro' "
            "vinculados ao ID desta doação."
        )
        info.setObjectName("subtitle")
        info.setWordWrap(True)
        form.addRow(QLabel(""), info)

        lbl_wrap = QWidget()
        lbl_wrap.setMaximumWidth(230)
        lv = QVBoxLayout(lbl_wrap)
        lv.setContentsMargins(0, 0, 8, 0)
        lv.setSpacing(1)
        lbl_name = QLabel("valor *")
        lbl_name.setObjectName("fieldLabelRequired")
        lbl_name.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
        lbl_meta = QLabel("NUMERIC(10,2) · Obrigatório")
        lbl_meta.setObjectName("subtitle")
        lbl_meta.setStyleSheet("font-size: 11px;")
        lbl_meta.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
        lv.addWidget(lbl_name)
        lv.addWidget(lbl_meta)

        self.valor_edit = QLineEdit()
        self.valor_edit.setPlaceholderText("Valor doado em R$ (ex: 250.00 ou 250,00)")
        if initial_valor is not None:
            self.valor_edit.setText(str(initial_valor))

        form.addRow(lbl_wrap, self.valor_edit)
        root.addWidget(_make_scroll_area(container), 1)

    def collect_and_validate(self) -> Decimal:
        raw = self.valor_edit.text().strip()
        if not raw:
            raise ValueError("Informe o valor da doação em dinheiro na aba 'Doação em Dinheiro'.")
        try:
            val = Decimal(raw.replace(",", "."))
        except InvalidOperation as exc:
            raise ValueError(
                f"Valor inválido ('{raw}'). Informe um número decimal válido (ex: 150.50)."
            ) from exc
        if val <= 0:
            raise ValueError("O valor da doação em dinheiro deve ser maior que zero.")
        return val


class DoacaoProdutosSection(QWidget):
    """Aba dinâmica para adicionar 1 ou mais produtos e quantidades (DoacaoProduto + ComposicaoDoacaoProduto)."""

    def __init__(
        self,
        produto_options: List[Tuple[Any, str]],
        initial_rows: Optional[List[Dict[str, Any]]] = None,
        on_count_changed: Optional[Callable[[int], None]] = None,
        parent: Optional[QWidget] = None,
    ) -> None:
        super().__init__(parent)
        self.produto_options = produto_options
        self.on_count_changed = on_count_changed
        self._rows: List[Tuple[QFrame, QComboBox, QSpinBox]] = []

        root = QVBoxLayout(self)
        root.setContentsMargins(10, 10, 10, 10)
        root.setSpacing(10)

        header_row = QHBoxLayout()
        info = QLabel(
            "Adicione 1 ou mais produtos e a quantidade doada de cada um. "
            "Os registros em 'doacaoproduto' e 'composicaodoacaoproduto' serão criados automaticamente."
        )
        info.setObjectName("subtitle")
        info.setWordWrap(True)

        self.add_btn = QPushButton("+ Adicionar Produto")
        self.add_btn.setObjectName("primaryBtn")
        self.add_btn.clicked.connect(lambda: self.add_row())

        header_row.addWidget(info, 1)
        header_row.addWidget(self.add_btn)
        root.addLayout(header_row)

        if not produto_options:
            warn = QFrame()
            warn.setObjectName("warningBanner")
            wl = QHBoxLayout(warn)
            wl.setContentsMargins(10, 8, 10, 8)
            lbl = QLabel(
                "Atenção: não há produtos cadastrados ainda. "
                "Cadastre produtos em Alimento, Vestuário, Brinquedo, Limpeza ou Produto antes de salvar."
            )
            lbl.setObjectName("warningText")
            lbl.setWordWrap(True)
            wl.addWidget(lbl)
            root.addWidget(warn)

        self.list_container = QWidget()
        self.list_layout = QVBoxLayout(self.list_container)
        self.list_layout.setContentsMargins(2, 2, 2, 2)
        self.list_layout.setSpacing(8)
        self.list_layout.addStretch()

        root.addWidget(_make_scroll_area(self.list_container), 1)

        if initial_rows:
            for item in initial_rows:
                self.add_row(
                    id_produto=item.get("id_produto"),
                    qtd=int(item.get("qtd", 1)),
                )
        else:
            self.add_row()

    @property
    def count(self) -> int:
        return len(self._rows)

    def add_row(self, id_produto: Any = None, qtd: int = 1) -> None:
        card = QFrame()
        card.setObjectName("relationRow")
        row_layout = QHBoxLayout(card)
        row_layout.setContentsMargins(10, 8, 10, 8)
        row_layout.setSpacing(8)

        prod_combo = QComboBox()
        prod_combo.setEditable(True)
        prod_combo.setInsertPolicy(QComboBox.NoInsert)
        prod_combo.setSizeAdjustPolicy(QComboBox.AdjustToMinimumContentsLengthWithIcon)
        prod_combo.setMinimumContentsLength(16)
        prod_combo.addItem("— Selecione o Produto * —", None)
        for val, display in self.produto_options:
            prod_combo.addItem(display, val)
        if id_produto is not None:
            for i in range(prod_combo.count()):
                if prod_combo.itemData(i) == id_produto:
                    prod_combo.setCurrentIndex(i)
                    break

        qtd_lbl = QLabel("Qtd:")
        qtd_lbl.setObjectName("subtitle")

        qtd_spin = QSpinBox()
        qtd_spin.setRange(1, 1_000_000)
        qtd_spin.setValue(max(1, int(qtd)))
        qtd_spin.setMinimumWidth(90)

        remove_btn = QPushButton("✕")
        remove_btn.setObjectName("smallDangerBtn")
        remove_btn.setFixedWidth(34)
        remove_btn.setToolTip("Remover produto da doação")
        remove_btn.clicked.connect(lambda: self._remove_row(card))

        row_layout.addWidget(prod_combo, 1)
        row_layout.addWidget(qtd_lbl)
        row_layout.addWidget(qtd_spin)
        row_layout.addWidget(remove_btn)

        self._rows.append((card, prod_combo, qtd_spin))
        self.list_layout.insertWidget(self.list_layout.count() - 1, card)
        self._notify()

    def _remove_row(self, card: QFrame) -> None:
        self._rows = [r for r in self._rows if r[0] is not card]
        card.setParent(None)
        card.deleteLater()
        self._notify()

    def _notify(self) -> None:
        if self.on_count_changed:
            self.on_count_changed(len(self._rows))

    def collect_and_validate(self) -> List[Dict[str, Any]]:
        if not self._rows:
            raise ValueError(
                "Adicione pelo menos 1 produto na aba 'Produtos Doados'."
            )
        results: List[Dict[str, Any]] = []
        seen_ids = set()
        for idx, (_, prod_combo, qtd_spin) in enumerate(self._rows, start=1):
            text = prod_combo.currentText().strip()
            match_idx = prod_combo.findText(text)
            prod_id = prod_combo.itemData(match_idx) if match_idx >= 0 else None
            if prod_id is None:
                raise ValueError(f"Produto #{idx}: selecione um produto válido da lista.")
            if prod_id in seen_ids:
                raise ValueError(
                    f"Produto #{idx}: o produto selecionado já foi adicionado (ajuste a quantidade na mesma linha)."
                )
            qtd = int(qtd_spin.value())
            if qtd <= 0:
                raise ValueError(f"Produto #{idx}: a quantidade doada deve ser maior que zero.")
            seen_ids.add(prod_id)
            results.append({"id_produto": prod_id, "qtd": qtd})
        return results


class RepasseProdutosSection(QWidget):
    """Aba para adicionar 1 ou mais produtos ao Repasse com validação de saldo disponível."""

    def __init__(
        self,
        produtos_com_saldo: List[Dict[str, Any]],
        initial_rows: Optional[List[Dict[str, Any]]] = None,
        on_count_changed: Optional[Callable[[int], None]] = None,
        parent: Optional[QWidget] = None,
    ) -> None:
        super().__init__(parent)
        self.produtos_com_saldo = produtos_com_saldo
        self.saldo_by_id: Dict[int, Dict[str, Any]] = {
            int(p["id"]): p for p in produtos_com_saldo
        }
        self.on_count_changed = on_count_changed
        self._rows: List[Tuple[QFrame, QComboBox, QLabel, QSpinBox]] = []

        root = QVBoxLayout(self)
        root.setContentsMargins(10, 10, 10, 10)
        root.setSpacing(10)

        header_row = QHBoxLayout()
        info = QLabel(
            "Adicione 1 ou mais produtos para o repasse. A quantidade de cada produto deve ser "
            "menor ou igual ao saldo disponível (Estoque base + Doações - Repasses)."
        )
        info.setObjectName("subtitle")
        info.setWordWrap(True)

        self.add_btn = QPushButton("+ Adicionar Produto")
        self.add_btn.setObjectName("primaryBtn")
        self.add_btn.clicked.connect(lambda: self.add_row())

        header_row.addWidget(info, 1)
        header_row.addWidget(self.add_btn)
        root.addLayout(header_row)

        if not produtos_com_saldo:
            warn = QFrame()
            warn.setObjectName("warningBanner")
            wl = QHBoxLayout(warn)
            wl.setContentsMargins(10, 8, 10, 8)
            lbl = QLabel(
                "Atenção: não há produtos cadastrados ainda. "
                "Cadastre produtos antes de registrar um repasse."
            )
            lbl.setObjectName("warningText")
            lbl.setWordWrap(True)
            wl.addWidget(lbl)
            root.addWidget(warn)

        self.list_container = QWidget()
        self.list_layout = QVBoxLayout(self.list_container)
        self.list_layout.setContentsMargins(2, 2, 2, 2)
        self.list_layout.setSpacing(8)
        self.list_layout.addStretch()

        root.addWidget(_make_scroll_area(self.list_container), 1)

        if initial_rows:
            for item in initial_rows:
                self.add_row(
                    id_produto=item.get("id_produto"),
                    qtd=int(item.get("qtd", 1)),
                )
        else:
            self.add_row()

    @property
    def count(self) -> int:
        return len(self._rows)

    def _update_saldo_badge(self, prod_combo: QComboBox, badge: QLabel) -> None:
        text = prod_combo.currentText().strip()
        match_idx = prod_combo.findText(text)
        pid = prod_combo.itemData(match_idx) if match_idx >= 0 else None
        if pid is None or int(pid) not in self.saldo_by_id:
            badge.setText("Disp: —")
            badge.setToolTip("Selecione um produto para ver o saldo disponível.")
            return
        info = self.saldo_by_id[int(pid)]
        disp = info["saldo_disponivel"]
        badge.setText(f"Disp: {disp}")
        badge.setToolTip(
            f"Base (Produto): {info['qtd_base']}\n"
            f"+ Doações: {info['total_doado']}\n"
            f"- Repasses: {info['total_repassado']}\n"
            f"= Disponível: {disp}"
        )

    def add_row(self, id_produto: Any = None, qtd: int = 1) -> None:
        card = QFrame()
        card.setObjectName("relationRow")
        row_layout = QHBoxLayout(card)
        row_layout.setContentsMargins(10, 8, 10, 8)
        row_layout.setSpacing(8)

        prod_combo = QComboBox()
        prod_combo.setEditable(True)
        prod_combo.setInsertPolicy(QComboBox.NoInsert)
        prod_combo.setSizeAdjustPolicy(QComboBox.AdjustToMinimumContentsLengthWithIcon)
        prod_combo.setMinimumContentsLength(16)
        prod_combo.addItem("— Selecione o Produto * —", None)
        for p in self.produtos_com_saldo:
            label = f"{p['id']} — {p['descricao']}  (Disp: {p['saldo_disponivel']})"
            prod_combo.addItem(label, p["id"])
        if id_produto is not None:
            for i in range(prod_combo.count()):
                if prod_combo.itemData(i) == id_produto:
                    prod_combo.setCurrentIndex(i)
                    break

        saldo_badge = QLabel("Disp: —")
        saldo_badge.setObjectName("badge")
        saldo_badge.setMinimumWidth(78)
        saldo_badge.setAlignment(Qt.AlignCenter)

        prod_combo.currentIndexChanged.connect(
            lambda _i, c=prod_combo, b=saldo_badge: self._update_saldo_badge(c, b)
        )
        self._update_saldo_badge(prod_combo, saldo_badge)

        qtd_lbl = QLabel("Qtd:")
        qtd_lbl.setObjectName("subtitle")

        qtd_spin = QSpinBox()
        qtd_spin.setRange(1, 1_000_000)
        qtd_spin.setValue(max(1, int(qtd)))
        qtd_spin.setMinimumWidth(90)

        remove_btn = QPushButton("✕")
        remove_btn.setObjectName("smallDangerBtn")
        remove_btn.setFixedWidth(34)
        remove_btn.setToolTip("Remover produto do repasse")
        remove_btn.clicked.connect(lambda: self._remove_row(card))

        row_layout.addWidget(prod_combo, 1)
        row_layout.addWidget(saldo_badge)
        row_layout.addWidget(qtd_lbl)
        row_layout.addWidget(qtd_spin)
        row_layout.addWidget(remove_btn)

        self._rows.append((card, prod_combo, saldo_badge, qtd_spin))
        self.list_layout.insertWidget(self.list_layout.count() - 1, card)
        self._notify()

    def _remove_row(self, card: QFrame) -> None:
        self._rows = [r for r in self._rows if r[0] is not card]
        card.setParent(None)
        card.deleteLater()
        self._notify()

    def _notify(self) -> None:
        if self.on_count_changed:
            self.on_count_changed(len(self._rows))

    def collect_and_validate(self) -> List[Dict[str, Any]]:
        if not self._rows:
            raise ValueError(
                "Adicione pelo menos 1 produto na aba 'Produtos Repassados'."
            )
        results: List[Dict[str, Any]] = []
        seen_ids = set()
        for idx, (_, prod_combo, _badge, qtd_spin) in enumerate(self._rows, start=1):
            text = prod_combo.currentText().strip()
            match_idx = prod_combo.findText(text)
            prod_id = prod_combo.itemData(match_idx) if match_idx >= 0 else None
            if prod_id is None:
                raise ValueError(f"Produto #{idx}: selecione um produto válido da lista.")
            pid = int(prod_id)
            if pid in seen_ids:
                raise ValueError(
                    f"Produto #{idx}: o produto selecionado já foi adicionado (ajuste a quantidade na mesma linha)."
                )
            qtd = int(qtd_spin.value())
            if qtd <= 0:
                raise ValueError(f"Produto #{idx}: a quantidade deve ser maior que zero.")

            info = self.saldo_by_id.get(pid)
            if info is not None:
                disp = int(info["saldo_disponivel"])
                if disp <= 0:
                    raise ValueError(
                        f"Produto #{idx} ('{info['descricao']}'): sem saldo disponível para repasse "
                        f"(Disponível: {disp} = Base {info['qtd_base']} + Doações {info['total_doado']} "
                        f"- Repasses {info['total_repassado']})."
                    )
                if qtd > disp:
                    raise ValueError(
                        f"Produto #{idx} ('{info['descricao']}'): quantidade solicitada ({qtd}) excede "
                        f"o saldo disponível ({disp} = Base {info['qtd_base']} + Doações {info['total_doado']} "
                        f"- Repasses {info['total_repassado']})."
                    )

            seen_ids.add(pid)
            results.append({"id_produto": pid, "qtd": qtd})
        return results


# =========================================================================
# Diálogo Dinâmico Principal de Registro (RecordDialog)
# =========================================================================


class RecordDialog(QDialog):
    """Diálogo dinâmico para adicionar/editar registros, com especializações de Pessoa e relações."""

    def __init__(
        self,
        db: DatabaseManager,
        schema: TableSchema,
        initial_values: Optional[Dict[str, Any]] = None,
        is_edit: bool = False,
        parent: Optional[QWidget] = None,
    ) -> None:
        super().__init__(parent)
        self.db = db
        self.schema = schema
        self.initial_values = initial_values or {}
        self.is_edit = is_edit
        self.editors: Dict[str, _BaseFieldEditor] = {}
        self.tabs: Optional[QTabWidget] = None

        # Seções especializadas
        self.pessoa_section: Optional[PessoaFormSection] = None
        self.produto_section: Optional[ProdutoFormSection] = None
        self.familia_section: Optional[CriancaFamiliaSection] = None
        self.membro_criancas_section: Optional[MembroCriancasSection] = None
        self.voluntarios_section: Optional[EventoVoluntariosSection] = None
        self.pauta_section: Optional[EventoPautaSection] = None
        self.despesas_section: Optional[EventoDespesasSection] = None
        self.doacao_stack: Optional[QStackedWidget] = None
        self.doacao_dinheiro_section: Optional[DoacaoDinheiroSection] = None
        self.doacao_produtos_section: Optional[DoacaoProdutosSection] = None
        self.repasse_produtos_section: Optional[RepasseProdutosSection] = None

        # Resultados coletados no Save
        self.result_data: Dict[str, Any] = {}
        self.result_pessoa: Dict[str, Any] = {}
        self.result_produto: Dict[str, Any] = {}
        self.result_familia: List[Dict[str, Any]] = []
        self.result_membro_criancas: List[Dict[str, Any]] = []
        self.result_evento_voluntarios: List[str] = []
        self.result_evento_pauta: List[Dict[str, Any]] = []
        self.result_evento_despesas: List[Dict[str, Any]] = []
        self.result_doacao_valor: Any = None
        self.result_doacao_produtos: List[Dict[str, Any]] = []
        self.result_repasse_produtos: List[Dict[str, Any]] = []

        self._table_key = schema.name.lower()
        self._pessoa_tipo = get_pessoa_tipo_for_table(schema.name)
        self._produto_tipo = get_produto_tipo_for_table(schema.name)
        has_tabs = (
            self._pessoa_tipo is not None
            or self._produto_tipo is not None
            or self._table_key in ("evento", "doacao", "repasse")
        )

        action_label = "Editar registro" if is_edit else "Adicionar registro"
        self.setWindowTitle(f"{action_label} — {schema.name}")
        self.setMinimumWidth(820 if has_tabs else 680)
        self.resize(
            900 if has_tabs else 740,
            680 if (self._pessoa_tipo is not None or self._table_key == "evento")
            else (520 if (self._produto_tipo is not None or self._table_key in ("doacao", "repasse"))
                  else min(740, 240 + len(schema.columns) * 52)),
        )
        self.setModal(True)

        self._build_ui()

    def _build_ui(self) -> None:
        root = QVBoxLayout(self)
        root.setSpacing(12)
        root.setContentsMargins(20, 18, 20, 18)

        header = QLabel(
            f"{'Editar registro' if self.is_edit else 'Novo registro'} em '{self.schema.name}'"
        )
        header.setObjectName("tableTitle")

        hint_text = (
            "Campos marcados com * são obrigatórios. Atributos ENUM e chaves estrangeiras utilizam lista suspensa."
        )
        if self._table_key == "voluntario":
            hint_text = "Preencha os Dados Pessoais (Pessoa) e os Dados do Voluntário nas abas abaixo."
        elif self._table_key == "crianca":
            hint_text = (
                "Preencha os Dados Pessoais, Dados da Criança e informe pelo menos 1 Membro Familiar "
                "(você pode criar novos membros familiares direto na aba)."
            )
        elif self._table_key == "membrofamiliar":
            hint_text = (
                "Preencha os Dados Pessoais, Dados do Membro Familiar e vincule pelo menos 1 Criança."
            )
        elif self._produto_tipo is not None:
            hint_text = (
                f"Preencha os Dados do Produto (criado automaticamente como '{self._produto_tipo}') "
                f"e os atributos específicos de '{self.schema.name}' nas abas abaixo."
            )
        elif self._table_key == "produto":
            if self.is_edit:
                hint_text = "Edite a descrição ou quantidade em estoque do produto."
            else:
                hint_text = (
                    "O cadastro direto em 'produto' cria itens da categoria 'Outros'. "
                    "Para Alimento, Vestuário, Brinquedo ou Limpeza, cadastre na respectiva tabela."
                )
        elif self._table_key == "evento":
            hint_text += " Use as abas abaixo para associar voluntários, crianças na pauta e despesas."
        elif self._table_key == "doacao":
            hint_text = (
                "Escolha o tipo da doação ('Dinheiro' ou 'Produto'): a segunda aba muda automaticamente "
                "para informar o valor ou os produtos doados com suas quantidades."
            )
        elif self._table_key == "repasse":
            hint_text = (
                "Selecione a criança destinatária e adicione 1 ou mais produtos na segunda aba. "
                "A quantidade repassada não pode ultrapassar o saldo disponível de cada produto."
            )

        hint = QLabel(hint_text)
        hint.setObjectName("subtitle")
        hint.setWordWrap(True)
        root.addWidget(header)
        root.addWidget(hint)

        # Formulário das colunas específicas da tabela
        form_container = QWidget()
        form = QFormLayout(form_container)
        form.setSpacing(10)
        form.setContentsMargins(10, 12, 14, 12)
        form.setLabelAlignment(Qt.AlignRight | Qt.AlignVCenter)
        form.setFieldGrowthPolicy(QFormLayout.ExpandingFieldsGrow)

        for col in self.schema.columns:
            # Em especializações de Pessoa/Produto, a PK FK vem da aba principal
            if self._pessoa_tipo is not None and col.name.lower() == "cpf_pessoa":
                continue
            if self._produto_tipo is not None and col.name.lower() == "id_produto":
                continue

            initial_val = self.initial_values.get(col.name)
            read_only = False
            if self._table_key == "pessoa" and self.is_edit and col.name.lower() in ("cpf", "tipo_pessoa"):
                read_only = True
            elif self._table_key == "produto" and col.name.lower() == "tipo_produto":
                # Cadastro direto em Produto trava em 'Outros'; edição preserva o tipo existente
                read_only = True
                if not self.is_edit:
                    initial_val = next(
                        (v for v in col.enum_values if v.lower() == "outros"),
                        "Outros",
                    )

            editor = _create_editor_for_column(
                self.db,
                self.schema.name,
                col,
                initial_val,
                is_edit=self.is_edit,
                read_only=read_only,
                parent=form_container,
            )
            self.editors[col.name] = editor
            form.addRow(_build_field_label(self.schema.name, col), editor)

        form_scroll = _make_scroll_area(form_container)

        # Montagem com abas para Especializações de Pessoa, Produto e Evento
        if self._pessoa_tipo is not None:
            self.tabs = QTabWidget()

            initial_pessoa: Dict[str, Any] = {}
            if self.is_edit and self.initial_values.get("cpf_pessoa"):
                initial_pessoa = self.db.fetch_pessoa_by_cpf(self.initial_values["cpf_pessoa"])

            self.pessoa_section = PessoaFormSection(
                db=self.db,
                fixed_tipo=self._pessoa_tipo,
                initial_pessoa=initial_pessoa,
                is_edit=self.is_edit,
            )
            self.tabs.addTab(self.pessoa_section, "Dados Pessoais *")

            if self._table_key == "voluntario":
                self.tabs.addTab(form_scroll, "Dados do Voluntário *")

            elif self._table_key == "crianca":
                self.tabs.addTab(form_scroll, "Dados da Criança *")

                membro_opts = self.db.fetch_fk_options("membrofamiliar", "cpf_pessoa")
                relacao_opts = self.db.fetch_fk_options("relacao", "id")
                initial_fam: List[Dict[str, Any]] = []
                if self.is_edit and self.initial_values.get("cpf_pessoa"):
                    initial_fam = self.db.fetch_crianca_familia(self.initial_values["cpf_pessoa"])

                self.familia_section = CriancaFamiliaSection(
                    membro_options=membro_opts,
                    relacao_options=relacao_opts,
                    initial_rows=initial_fam,
                    on_count_changed=lambda n: self.tabs.setTabText(
                        2, f"Membros Familiares ({n}) *"
                    ),
                )
                self.tabs.addTab(
                    self.familia_section,
                    f"Membros Familiares ({self.familia_section.count}) *",
                )

            elif self._table_key == "membrofamiliar":
                self.tabs.addTab(form_scroll, "Dados do Membro Familiar")

                crianca_opts = self.db.fetch_fk_options("crianca", "cpf_pessoa")
                relacao_opts = self.db.fetch_fk_options("relacao", "id")
                initial_criancas: List[Dict[str, Any]] = []
                if self.is_edit and self.initial_values.get("cpf_pessoa"):
                    initial_criancas = self.db.fetch_membro_criancas(
                        self.initial_values["cpf_pessoa"]
                    )

                self.membro_criancas_section = MembroCriancasSection(
                    crianca_options=crianca_opts,
                    relacao_options=relacao_opts,
                    initial_rows=initial_criancas,
                    on_count_changed=lambda n: self.tabs.setTabText(
                        2, f"Crianças Vinculadas ({n}) *"
                    ),
                )
                self.tabs.addTab(
                    self.membro_criancas_section,
                    f"Crianças Vinculadas ({self.membro_criancas_section.count}) *",
                )

            root.addWidget(self.tabs, 1)

        elif self._produto_tipo is not None:
            self.tabs = QTabWidget()

            initial_produto: Dict[str, Any] = {}
            if self.is_edit and self.initial_values.get("id_produto") is not None:
                initial_produto = self.db.fetch_produto_by_id(
                    int(self.initial_values["id_produto"])
                )

            # Resolve capitalização exata do valor ENUM no PostgreSQL
            enum_vals = self.db.get_enum_values("tipo_produto_enum")
            resolved_tipo = next(
                (v for v in enum_vals if v.lower() == self._produto_tipo.lower()),
                self._produto_tipo,
            )

            self.produto_section = ProdutoFormSection(
                db=self.db,
                fixed_tipo=resolved_tipo,
                initial_produto=initial_produto,
                is_edit=self.is_edit,
            )
            self.tabs.addTab(self.produto_section, "Dados do Produto *")

            sub_titles = {
                "alimento": "Dados de Alimento",
                "vestuario": "Dados de Vestuário",
                "brinquedo": "Dados de Brinquedo",
                "limpeza": "Dados de Limpeza",
            }
            self.tabs.addTab(form_scroll, sub_titles.get(self._table_key, f"Dados de {self.schema.name}"))
            root.addWidget(self.tabs, 1)

        elif self._table_key == "evento":
            self.tabs = QTabWidget()
            self.tabs.addTab(form_scroll, "Dados do Evento")

            vol_opts = self.db.fetch_fk_options("voluntario", "cpf_pessoa")
            crianca_opts = self.db.fetch_fk_options("crianca", "cpf_pessoa")
            cat_opts = self.db.fetch_fk_options("categoriadespesa", "id")
            comp_enum = self.db.get_enum_values("comportamento_enum")

            relations = {"voluntarios": [], "pauta": [], "despesas": []}
            if self.is_edit and self.initial_values.get("id") is not None:
                relations = self.db.fetch_evento_relations(int(self.initial_values["id"]))

            self.voluntarios_section = EventoVoluntariosSection(
                voluntario_options=vol_opts,
                initial_rows=relations["voluntarios"],
                on_count_changed=lambda n: self.tabs.setTabText(1, f"Voluntários ({n})"),
            )
            self.pauta_section = EventoPautaSection(
                crianca_options=crianca_opts,
                comportamento_enum=comp_enum,
                initial_rows=relations["pauta"],
                on_count_changed=lambda n: self.tabs.setTabText(2, f"Pauta ({n})"),
            )
            self.despesas_section = EventoDespesasSection(
                categoria_options=cat_opts,
                initial_rows=relations["despesas"],
                on_count_changed=lambda n: self.tabs.setTabText(3, f"Despesas ({n})"),
            )

            self.tabs.addTab(
                self.voluntarios_section, f"Voluntários ({len(self.voluntarios_section._rows)})"
            )
            self.tabs.addTab(
                self.pauta_section, f"Pauta ({len(self.pauta_section._rows)})"
            )
            self.tabs.addTab(
                self.despesas_section, f"Despesas ({len(self.despesas_section._rows)})"
            )
            root.addWidget(self.tabs, 1)

        elif self._table_key == "doacao":
            self.tabs = QTabWidget()
            self.tabs.addTab(form_scroll, "Dados da Doação *")

            prod_opts = self.db.fetch_fk_options("produto", "id")
            details: Dict[str, Any] = {"valor": None, "produtos": []}
            if self.is_edit and self.initial_values.get("id") is not None:
                details = self.db.fetch_doacao_details(int(self.initial_values["id"]))

            self.doacao_dinheiro_section = DoacaoDinheiroSection(
                initial_valor=details.get("valor"),
            )
            self.doacao_produtos_section = DoacaoProdutosSection(
                produto_options=prod_opts,
                initial_rows=details.get("produtos"),
                on_count_changed=lambda _n: self._sync_doacao_tipo_tab(),
            )

            self.doacao_stack = QStackedWidget()
            self.doacao_stack.addWidget(self.doacao_dinheiro_section)
            self.doacao_stack.addWidget(self.doacao_produtos_section)
            self.tabs.addTab(self.doacao_stack, "Doação em Dinheiro *")

            tipo_editor = self.editors.get("tipo_doacao")
            if isinstance(tipo_editor, _EnumFieldEditor):
                tipo_editor.combo.currentIndexChanged.connect(
                    lambda _idx: self._sync_doacao_tipo_tab()
                )

            self._sync_doacao_tipo_tab()
            root.addWidget(self.tabs, 1)

        elif self._table_key == "repasse":
            self.tabs = QTabWidget()
            self.tabs.addTab(form_scroll, "Dados do Repasse *")

            rep_id = (
                int(self.initial_values["id"])
                if self.is_edit and self.initial_values.get("id") is not None
                else None
            )
            produtos_saldo = self.db.fetch_produtos_com_saldo(exclude_repasse_id=rep_id)
            initial_prods = (
                self.db.fetch_repasse_produtos(rep_id) if rep_id is not None else []
            )

            self.repasse_produtos_section = RepasseProdutosSection(
                produtos_com_saldo=produtos_saldo,
                initial_rows=initial_prods,
                on_count_changed=lambda n: self.tabs.setTabText(
                    1, f"Produtos Repassados ({n}) *"
                ),
            )
            self.tabs.addTab(
                self.repasse_produtos_section,
                f"Produtos Repassados ({self.repasse_produtos_section.count}) *",
            )
            root.addWidget(self.tabs, 1)
        else:
            root.addWidget(form_scroll, 1)

        buttons = QDialogButtonBox(QDialogButtonBox.Cancel | QDialogButtonBox.Save)
        buttons.button(QDialogButtonBox.Cancel).setText("Cancelar")
        save_btn = buttons.button(QDialogButtonBox.Save)
        save_btn.setText("Salvar alterações" if self.is_edit else "Adicionar")
        save_btn.setObjectName("primaryBtn")
        buttons.accepted.connect(self._on_save)
        buttons.rejected.connect(self.reject)
        root.addWidget(buttons)

    def _sync_doacao_tipo_tab(self) -> None:
        """Alterna dinamicamente a aba de detalhes da Doação entre Dinheiro e Produto."""
        if (
            self.tabs is None
            or self.doacao_stack is None
            or self.doacao_produtos_section is None
        ):
            return
        tipo_editor = self.editors.get("tipo_doacao")
        tipo_val = ""
        if isinstance(tipo_editor, _EnumFieldEditor):
            tipo_val = str(tipo_editor.combo.currentData() or "").lower()

        if tipo_val == "produto":
            self.doacao_stack.setCurrentIndex(1)
            self.tabs.setTabText(1, f"Produtos Doados ({self.doacao_produtos_section.count}) *")
        else:
            self.doacao_stack.setCurrentIndex(0)
            self.tabs.setTabText(1, "Doação em Dinheiro *")

    def _on_save(self) -> None:
        collected: Dict[str, Any] = {}
        pessoa_data: Dict[str, Any] = {}
        produto_data: Dict[str, Any] = {}

        # 1. Valida Dados Pessoais / Dados do Produto (aba 0) se for especialização
        if self.pessoa_section is not None:
            try:
                pessoa_data = self.pessoa_section.collect_and_validate()
            except ValueError as exc:
                if self.tabs is not None:
                    self.tabs.setCurrentIndex(0)
                QMessageBox.warning(self, "Validação — Dados Pessoais", str(exc))
                return

        if self.produto_section is not None:
            try:
                produto_data = self.produto_section.collect_and_validate()
            except ValueError as exc:
                if self.tabs is not None:
                    self.tabs.setCurrentIndex(0)
                QMessageBox.warning(self, "Validação — Dados do Produto", str(exc))
                return

        # 2. Valida campos específicos da entidade
        try:
            for col in self.schema.columns:
                if col.is_serial:
                    continue
                if self._pessoa_tipo is not None and col.name.lower() == "cpf_pessoa":
                    continue
                if self._produto_tipo is not None and col.name.lower() == "id_produto":
                    continue
                editor = self.editors[col.name]
                collected[col.name] = editor.get_value()
        except ValueError as exc:
            if self.tabs is not None:
                is_spec = self._pessoa_tipo is not None or self._produto_tipo is not None
                self.tabs.setCurrentIndex(1 if is_spec else 0)
            QMessageBox.warning(self, "Validação", str(exc))
            return

        # 3. Valida abas de vínculos
        try:
            if self.familia_section is not None:
                self.result_familia = self.familia_section.collect_and_validate(pessoa_data)

            if self.membro_criancas_section is not None:
                self.result_membro_criancas = self.membro_criancas_section.collect_and_validate(
                    str(pessoa_data.get("cpf", ""))
                )

            if self.voluntarios_section is not None:
                self.result_evento_voluntarios = self.voluntarios_section.collect_and_validate()

            if self.pauta_section is not None:
                self.result_evento_pauta = self.pauta_section.collect_and_validate()

            if self.despesas_section is not None:
                self.result_evento_despesas = self.despesas_section.collect_and_validate()

            if self._table_key == "doacao":
                tipo_doacao = str(collected.get("tipo_doacao", "")).lower()
                if tipo_doacao == "produto":
                    assert self.doacao_produtos_section is not None
                    self.result_doacao_produtos = self.doacao_produtos_section.collect_and_validate()
                    self.result_doacao_valor = None
                else:
                    assert self.doacao_dinheiro_section is not None
                    self.result_doacao_valor = self.doacao_dinheiro_section.collect_and_validate()
                    self.result_doacao_produtos = []

            if self.repasse_produtos_section is not None:
                self.result_repasse_produtos = (
                    self.repasse_produtos_section.collect_and_validate()
                )

        except ValueError as exc:
            if self.tabs is not None:
                if self.familia_section is not None or self.membro_criancas_section is not None:
                    self.tabs.setCurrentIndex(2)
                elif self._table_key in ("doacao", "repasse"):
                    self.tabs.setCurrentIndex(1)
            QMessageBox.warning(self, "Validação — Vínculos", str(exc))
            return

        self.result_pessoa = pessoa_data
        self.result_produto = produto_data
        self.result_data = collected
        self.accept()
