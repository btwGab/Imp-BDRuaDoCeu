"""Diálogos de conexão ao Aiven PostgreSQL e formulário dinâmico CRUD com relações integradas."""

from __future__ import annotations

import datetime
from decimal import Decimal, InvalidOperation
from typing import Any, Callable, Dict, List, Optional, Tuple

from PyQt5.QtCore import QDate, QDateTime, QSettings, Qt, QTime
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
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QSpinBox,
    QTabWidget,
    QTimeEdit,
    QVBoxLayout,
    QWidget,
)

from db import ColumnInfo, ConnectionConfig, DatabaseManager, TableSchema, format_pg_error
from domain_rules import get_fk_filter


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


class ConnectionDialog(QDialog):
    """Diálogo de configuração e teste de conexão com o banco PostgreSQL do Aiven."""

    def __init__(
        self,
        db: DatabaseManager,
        initial_config: Optional[ConnectionConfig] = None,
        parent: Optional[QWidget] = None,
    ) -> None:
        super().__init__(parent)
        self.db = db
        self.settings = QSettings("AivenPGManager", "BancoDadosApp")
        self.result_config: Optional[ConnectionConfig] = None

        self.setWindowTitle("Conectar ao PostgreSQL (Aiven)")
        self.setMinimumWidth(540)
        self.setModal(True)

        self._build_ui()
        self._load_initial_values(initial_config)

    def _build_ui(self) -> None:
        root = QVBoxLayout(self)
        root.setSpacing(14)
        root.setContentsMargins(20, 20, 20, 20)

        title = QLabel("Conexão Aiven PostgreSQL")
        title.setObjectName("tableTitle")
        subtitle = QLabel(
            "Cole a Service URI fornecida pelo console do Aiven ou preencha os parâmetros manualmente."
        )
        subtitle.setObjectName("subtitle")
        subtitle.setWordWrap(True)
        root.addWidget(title)
        root.addWidget(subtitle)

        uri_group = QGroupBox("Preenchimento rápido por Service URI")
        uri_layout = QHBoxLayout(uri_group)
        uri_layout.setContentsMargins(12, 12, 12, 12)
        self.uri_input = QLineEdit()
        self.uri_input.setPlaceholderText(
            "postgres://avnadmin:senha@servico.aivencloud.com:12345/defaultdb?sslmode=require"
        )
        self.parse_uri_btn = QPushButton("Preencher campos")
        self.parse_uri_btn.clicked.connect(self._apply_uri)
        uri_layout.addWidget(self.uri_input, 1)
        uri_layout.addWidget(self.parse_uri_btn)
        root.addWidget(uri_group)

        params_group = QGroupBox("Parâmetros da Conexão")
        form = QFormLayout(params_group)
        form.setSpacing(10)
        form.setContentsMargins(14, 16, 14, 14)

        self.host_input = QLineEdit()
        self.host_input.setPlaceholderText("ex: pg-xxxx.aivencloud.com")
        form.addRow("Host:", self.host_input)

        self.port_input = QSpinBox()
        self.port_input.setRange(1, 65535)
        self.port_input.setValue(5432)
        form.addRow("Porta:", self.port_input)

        self.db_input = QLineEdit()
        self.db_input.setPlaceholderText("defaultdb")
        form.addRow("Banco de Dados:", self.db_input)

        self.user_input = QLineEdit()
        self.user_input.setPlaceholderText("avnadmin")
        form.addRow("Usuário:", self.user_input)

        pass_row = QHBoxLayout()
        pass_row.setSpacing(6)
        self.password_input = QLineEdit()
        self.password_input.setEchoMode(QLineEdit.Password)
        self.password_input.setPlaceholderText("Senha do banco")
        self.toggle_pass_btn = QPushButton("Mostrar")
        self.toggle_pass_btn.setCheckable(True)
        self.toggle_pass_btn.setFixedWidth(82)
        self.toggle_pass_btn.toggled.connect(self._toggle_password)
        pass_row.addWidget(self.password_input, 1)
        pass_row.addWidget(self.toggle_pass_btn)
        form.addRow("Senha:", pass_row)

        self.sslmode_combo = QComboBox()
        self.sslmode_combo.addItems(
            ["require", "verify-ca", "verify-full", "prefer", "allow", "disable"]
        )
        form.addRow("SSL Mode:", self.sslmode_combo)

        cert_row = QHBoxLayout()
        cert_row.setSpacing(6)
        self.cert_input = QLineEdit()
        self.cert_input.setPlaceholderText("Opcional (ca.pem do Aiven para verify-ca/verify-full)")
        self.cert_btn = QPushButton("Procurar...")
        self.cert_btn.clicked.connect(self._pick_cert_file)
        cert_row.addWidget(self.cert_input, 1)
        cert_row.addWidget(self.cert_btn)
        form.addRow("Certificado CA:", cert_row)

        root.addWidget(params_group)

        opts_row = QHBoxLayout()
        self.remember_chk = QCheckBox("Lembrar parâmetros de conexão")
        self.remember_chk.setChecked(True)
        self.remember_pass_chk = QCheckBox("Salvar senha localmente")
        self.remember_pass_chk.setChecked(False)
        opts_row.addWidget(self.remember_chk)
        opts_row.addWidget(self.remember_pass_chk)
        opts_row.addStretch()
        root.addLayout(opts_row)

        btn_row = QHBoxLayout()
        self.test_btn = QPushButton("Testar Conexão")
        self.test_btn.clicked.connect(self._test_connection)

        self.cancel_btn = QPushButton("Cancelar")
        self.cancel_btn.clicked.connect(self.reject)

        self.connect_btn = QPushButton("Conectar")
        self.connect_btn.setObjectName("primaryBtn")
        self.connect_btn.setDefault(True)
        self.connect_btn.clicked.connect(self._do_connect)

        btn_row.addWidget(self.test_btn)
        btn_row.addStretch()
        btn_row.addWidget(self.cancel_btn)
        btn_row.addWidget(self.connect_btn)
        root.addLayout(btn_row)

    def _toggle_password(self, checked: bool) -> None:
        self.password_input.setEchoMode(
            QLineEdit.Normal if checked else QLineEdit.Password
        )
        self.toggle_pass_btn.setText("Ocultar" if checked else "Mostrar")

    def _pick_cert_file(self) -> None:
        path, _ = QFileDialog.getOpenFileName(
            self,
            "Selecionar Certificado CA do Aiven",
            "",
            "Certificados (*.pem *.crt *.cer);;Todos os arquivos (*)",
        )
        if path:
            self.cert_input.setText(path)

    def _apply_uri(self) -> None:
        raw = self.uri_input.text().strip()
        if not raw:
            QMessageBox.information(
                self, "Service URI vazia", "Cole a Service URI do Aiven no campo acima."
            )
            return
        try:
            cfg = ConnectionConfig.from_uri(raw)
        except ValueError as exc:
            QMessageBox.warning(self, "URI inválida", str(exc))
            return
        self._populate_fields(cfg)

    def _populate_fields(self, cfg: ConnectionConfig) -> None:
        self.host_input.setText(cfg.host)
        self.port_input.setValue(cfg.port or 5432)
        self.db_input.setText(cfg.dbname or "defaultdb")
        self.user_input.setText(cfg.user or "avnadmin")
        self.password_input.setText(cfg.password)
        idx = self.sslmode_combo.findText(cfg.sslmode or "require")
        self.sslmode_combo.setCurrentIndex(idx if idx >= 0 else 0)
        self.cert_input.setText(cfg.sslrootcert)

    def _load_initial_values(self, initial_config: Optional[ConnectionConfig]) -> None:
        if initial_config and initial_config.host:
            self._populate_fields(initial_config)
            return

        saved_host = self.settings.value("conn/host", "", type=str)
        if saved_host:
            cfg = ConnectionConfig(
                host=saved_host,
                port=self.settings.value("conn/port", 5432, type=int),
                dbname=self.settings.value("conn/dbname", "defaultdb", type=str),
                user=self.settings.value("conn/user", "avnadmin", type=str),
                password=self.settings.value("conn/password", "", type=str),
                sslmode=self.settings.value("conn/sslmode", "require", type=str),
                sslrootcert=self.settings.value("conn/sslrootcert", "", type=str),
            )
            self._populate_fields(cfg)
            self.remember_pass_chk.setChecked(bool(cfg.password))
        else:
            self.db_input.setText("defaultdb")
            self.user_input.setText("avnadmin")

    def _build_config(self) -> Optional[ConnectionConfig]:
        if not self.host_input.text().strip() and self.uri_input.text().strip():
            try:
                cfg = ConnectionConfig.from_uri(self.uri_input.text())
                self._populate_fields(cfg)
            except ValueError as exc:
                QMessageBox.warning(self, "URI inválida", str(exc))
                return None

        host = self.host_input.text().strip()
        dbname = self.db_input.text().strip()
        user = self.user_input.text().strip()

        if not host:
            QMessageBox.warning(self, "Campo obrigatório", "Informe o Host do servidor Aiven.")
            self.host_input.setFocus()
            return None
        if not dbname:
            QMessageBox.warning(self, "Campo obrigatório", "Informe o nome do Banco de Dados.")
            self.db_input.setFocus()
            return None
        if not user:
            QMessageBox.warning(self, "Campo obrigatório", "Informe o Usuário do banco.")
            self.user_input.setFocus()
            return None

        return ConnectionConfig(
            host=host,
            port=self.port_input.value(),
            dbname=dbname,
            user=user,
            password=self.password_input.text(),
            sslmode=self.sslmode_combo.currentText(),
            sslrootcert=self.cert_input.text().strip(),
        )

    def _save_settings(self, cfg: ConnectionConfig) -> None:
        if self.remember_chk.isChecked():
            self.settings.setValue("conn/host", cfg.host)
            self.settings.setValue("conn/port", cfg.port)
            self.settings.setValue("conn/dbname", cfg.dbname)
            self.settings.setValue("conn/user", cfg.user)
            self.settings.setValue("conn/sslmode", cfg.sslmode)
            self.settings.setValue("conn/sslrootcert", cfg.sslrootcert)
            self.settings.setValue(
                "conn/password",
                cfg.password if self.remember_pass_chk.isChecked() else "",
            )
        else:
            for key in (
                "conn/host",
                "conn/port",
                "conn/dbname",
                "conn/user",
                "conn/password",
                "conn/sslmode",
                "conn/sslrootcert",
            ):
                self.settings.remove(key)

    def _test_connection(self) -> None:
        cfg = self._build_config()
        if cfg is None:
            return
        self.setEnabled(False)
        try:
            version = self.db.test_connection(cfg)
            QMessageBox.information(
                self,
                "Conexão bem-sucedida",
                f"Conectado com sucesso ao Aiven PostgreSQL!\n\n{version}",
            )
        except Exception as exc:
            QMessageBox.critical(
                self,
                "Falha na conexão",
                f"Não foi possível conectar ao banco:\n\n{format_pg_error(exc)}",
            )
        finally:
            self.setEnabled(True)

    def _do_connect(self) -> None:
        cfg = self._build_config()
        if cfg is None:
            return
        self.setEnabled(False)
        try:
            self.db.connect(cfg)
            self._save_settings(cfg)
            self.result_config = cfg
            self.accept()
        except Exception as exc:
            QMessageBox.critical(
                self,
                "Erro ao conectar",
                f"Não foi possível conectar ao banco:\n\n{format_pg_error(exc)}",
            )
        finally:
            self.setEnabled(True)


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
            # Se há exatamente 1 opção válida disponível, facilita selecionando-a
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


# =========================================================================
# Seções de Vínculos Multi-Relação (Criança -> Família; Evento -> Voluntários/Pauta/Despesas)
# =========================================================================


class CriancaFamiliaSection(QWidget):
    """Gerencia 1 ou mais Membros Familiares vinculados à Criança na mesma tela."""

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
        self._rows: List[Tuple[QFrame, QComboBox, QComboBox, QCheckBox]] = []

        root = QVBoxLayout(self)
        root.setContentsMargins(10, 10, 10, 10)
        root.setSpacing(10)

        header_row = QHBoxLayout()
        info = QLabel(
            "É obrigatório informar pelo menos 1 Membro Familiar vinculado à criança. "
            "Você pode adicionar quantos membros forem necessários."
        )
        info.setObjectName("subtitle")
        info.setWordWrap(True)

        self.add_btn = QPushButton("+ Adicionar Membro Familiar")
        self.add_btn.setObjectName("primaryBtn")
        self.add_btn.clicked.connect(lambda: self.add_row())

        header_row.addWidget(info, 1)
        header_row.addWidget(self.add_btn)
        root.addLayout(header_row)

        if not membro_options or not relacao_options:
            warn = QFrame()
            warn.setObjectName("warningBanner")
            wl = QHBoxLayout(warn)
            wl.setContentsMargins(10, 8, 10, 8)
            missing = []
            if not membro_options:
                missing.append("membrofamiliar")
            if not relacao_options:
                missing.append("relacao")
            lbl = QLabel(
                f"Atenção: não há registros disponíveis em {', '.join(missing)}. "
                "Cadastre esses pré-requisitos antes de salvar a criança."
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
                    cpf_membro=item.get("cpf_membrofamiliar"),
                    relacao=item.get("relacao"),
                    responsavel=bool(item.get("responsavel", False)),
                )
        else:
            # Inicia com 1 linha obrigatória pronta para preenchimento
            self.add_row(responsavel=True)

    def add_row(
        self,
        cpf_membro: Any = None,
        relacao: Any = None,
        responsavel: bool = False,
    ) -> None:
        card = QFrame()
        card.setObjectName("relationRow")
        row_layout = QHBoxLayout(card)
        row_layout.setContentsMargins(10, 8, 10, 8)
        row_layout.setSpacing(8)

        membro_combo = QComboBox()
        membro_combo.addItem("— Membro Familiar —", None)
        for val, display in self.membro_options:
            membro_combo.addItem(display, val)
        if cpf_membro is not None:
            for i in range(membro_combo.count()):
                if membro_combo.itemData(i) == cpf_membro:
                    membro_combo.setCurrentIndex(i)
                    break

        rel_combo = QComboBox()
        rel_combo.addItem("— Relação —", None)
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
        remove_btn.setToolTip("Remover vínculo familiar")
        remove_btn.clicked.connect(lambda: self._remove_row(card))

        row_layout.addWidget(membro_combo, 3)
        row_layout.addWidget(rel_combo, 2)
        row_layout.addWidget(resp_chk)
        row_layout.addWidget(remove_btn)

        self._rows.append((card, membro_combo, rel_combo, resp_chk))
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
                "É obrigatório informar pelo menos 1 Membro Familiar na aba 'Vínculos Familiares'."
            )
        results: List[Dict[str, Any]] = []
        seen_cpfs = set()
        for idx, (_, membro_combo, rel_combo, resp_chk) in enumerate(self._rows, start=1):
            cpf_m = membro_combo.currentData()
            rel_id = rel_combo.currentData()
            if cpf_m is None:
                raise ValueError(f"Vínculo Familiar #{idx}: selecione um Membro Familiar.")
            if rel_id is None:
                raise ValueError(f"Vínculo Familiar #{idx}: selecione o tipo de Relação.")
            if cpf_m in seen_cpfs:
                raise ValueError(
                    f"Vínculo Familiar #{idx}: o membro '{cpf_m}' foi adicionado mais de uma vez."
                )
            seen_cpfs.add(cpf_m)
            results.append(
                {
                    "cpf_membrofamiliar": cpf_m,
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


# =========================================================================
# Diálogo Dinâmico Principal de Registro (RecordDialog)
# =========================================================================


class RecordDialog(QDialog):
    """Diálogo dinâmico para adicionar ou editar um registro (com abas de relações em Crianca/Evento)."""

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
        self.result_data: Dict[str, Any] = {}

        # Relações integradas (preenchidas quando a tabela é 'crianca' ou 'evento')
        self.familia_section: Optional[CriancaFamiliaSection] = None
        self.voluntarios_section: Optional[EventoVoluntariosSection] = None
        self.pauta_section: Optional[EventoPautaSection] = None
        self.despesas_section: Optional[EventoDespesasSection] = None

        self.result_familia: List[Dict[str, Any]] = []
        self.result_evento_voluntarios: List[str] = []
        self.result_evento_pauta: List[Dict[str, Any]] = []
        self.result_evento_despesas: List[Dict[str, Any]] = []

        self._table_key = schema.name.lower()
        has_relations = self._table_key in ("crianca", "evento")

        action_label = "Editar registro" if is_edit else "Adicionar registro"
        self.setWindowTitle(f"{action_label} — {schema.name}")
        self.setMinimumWidth(780 if has_relations else 680)
        self.resize(
            880 if has_relations else 740,
            min(740, 240 + len(schema.columns) * 52) if not has_relations else 660,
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
        if self._table_key == "crianca":
            hint_text += " É obrigatório vincular pelo menos 1 Membro Familiar na aba ao lado."
        elif self._table_key == "evento":
            hint_text += " Use as abas abaixo para associar voluntários, crianças na pauta e despesas."

        hint = QLabel(hint_text)
        hint.setObjectName("subtitle")
        hint.setWordWrap(True)
        root.addWidget(header)
        root.addWidget(hint)

        # Formulário principal de colunas da tabela
        form_container = QWidget()
        form = QFormLayout(form_container)
        form.setSpacing(10)
        form.setContentsMargins(8, 10, 12, 10)
        form.setLabelAlignment(Qt.AlignRight | Qt.AlignVCenter)
        form.setFieldGrowthPolicy(QFormLayout.ExpandingFieldsGrow)

        for col in self.schema.columns:
            init_val = self.initial_values.get(col.name)
            editor = self._create_editor(col, init_val)
            self.editors[col.name] = editor
            label_widget = self._create_label(col)
            form.addRow(label_widget, editor)

        form_scroll = _make_scroll_area(form_container)

        if self._table_key == "crianca":
            self.tabs = QTabWidget()
            self.tabs.addTab(form_scroll, "Dados da Criança")

            membro_opts = self.db.fetch_fk_options("membrofamiliar", "cpf_pessoa")
            relacao_opts = self.db.fetch_fk_options("relacao", "id")
            initial_fam: List[Dict[str, Any]] = []
            if self.is_edit and self.initial_values.get("cpf_pessoa"):
                initial_fam = self.db.fetch_crianca_familia(self.initial_values["cpf_pessoa"])

            self.familia_section = CriancaFamiliaSection(
                membro_options=membro_opts,
                relacao_options=relacao_opts,
                initial_rows=initial_fam,
                on_count_changed=lambda n: self.tabs.setTabText(1, f"Vínculos Familiares ({n}) *"),
            )
            self.tabs.addTab(
                self.familia_section,
                f"Vínculos Familiares ({len(self.familia_section._rows)}) *",
            )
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

    def _create_label(self, col: ColumnInfo) -> QWidget:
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
            fk_filter = get_fk_filter(self.schema.name, col.name)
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

    def _create_editor(self, col: ColumnInfo, initial: Any) -> _BaseFieldEditor:
        if col.is_serial:
            return _TextNumericFieldEditor(col, initial, self.is_edit, self)

        if col.is_enum:
            return _EnumFieldEditor(col, initial, self.is_edit, self)

        if col.fk_table and col.fk_column:
            fk_filter = get_fk_filter(self.schema.name, col.name)
            options = self.db.fetch_fk_options(
                col.fk_table,
                col.fk_column,
                filter_col=fk_filter.column if fk_filter else None,
                filter_val=fk_filter.value if fk_filter else None,
            )
            return _ForeignKeyFieldEditor(
                col,
                options,
                initial,
                filter_hint=fk_filter.value if fk_filter else "",
                parent=self,
            )

        if col.udt_name == "bool":
            return _BoolFieldEditor(col, initial, self.is_edit, self)

        if col.udt_name == "date":
            return _NullableDateEditor(col, initial, self.is_edit, self)

        if col.udt_name in ("time", "timetz"):
            return _NullableTimeEditor(col, initial, self.is_edit, self)

        if col.udt_name in ("timestamp", "timestamptz"):
            return _NullableDateTimeEditor(col, initial, self.is_edit, self)

        if col.udt_name == "bytea":
            return _ByteaFieldEditor(col, initial, self)

        return _TextNumericFieldEditor(col, initial, self.is_edit, self)

    def _on_save(self) -> None:
        collected: Dict[str, Any] = {}
        try:
            for col in self.schema.columns:
                if col.is_serial:
                    continue
                editor = self.editors[col.name]
                collected[col.name] = editor.get_value()

            if self.familia_section is not None:
                self.result_familia = self.familia_section.collect_and_validate()

            if self.voluntarios_section is not None:
                self.result_evento_voluntarios = self.voluntarios_section.collect_and_validate()

            if self.pauta_section is not None:
                self.result_evento_pauta = self.pauta_section.collect_and_validate()

            if self.despesas_section is not None:
                self.result_evento_despesas = self.despesas_section.collect_and_validate()

        except ValueError as exc:
            QMessageBox.warning(self, "Validação", str(exc))
            return

        self.result_data = collected
        self.accept()
