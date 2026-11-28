"""Tema visual Rua do Céu (Claro fiel ao protótipo + Modo Escuro completo) e ThemeSwitch."""

from __future__ import annotations

from PyQt5.QtCore import QEasingCurve, QPropertyAnimation, QRectF, QSize, Qt, pyqtProperty
from PyQt5.QtGui import QColor, QFont, QPainter, QPalette
from PyQt5.QtWidgets import QAbstractButton, QApplication, QWidget


LIGHT_QSS = """
QMainWindow, QDialog, QMessageBox {
    background-color: #ffffff;
    color: #111827;
}

QWidget {
    color: #111827;
    font-family: "Segoe UI", "Inter", sans-serif;
    font-size: 13px;
}

QLabel {
    background-color: transparent;
}

QScrollArea {
    border: none;
    background-color: #ffffff;
}

QScrollArea > QWidget > QWidget, QWidget#scrollContent {
    background-color: #ffffff;
}

/* Cabeçalho global estilo Rua do Céu */
QFrame#topBar {
    background-color: #f2f6ff;
    border-bottom: 1px solid #e1ebff;
}

QLabel#pageTitle {
    font-size: 24px;
    font-weight: 800;
    color: #111827;
}

QLabel#heroTitle {
    font-size: 26px;
    font-weight: 800;
    color: #111827;
}

QLabel#heroSubtitle {
    font-size: 15px;
    font-weight: 600;
    color: #334155;
}

QLabel#sectionHeading {
    font-size: 16px;
    font-weight: 700;
    color: #111827;
}

QLabel#fieldCaption {
    font-size: 13px;
    font-weight: 600;
    color: #1f2937;
}

QLabel#muted {
    font-size: 12px;
    color: #64748b;
}

QLabel#countLabel {
    font-size: 13px;
    font-weight: 600;
    color: #64748b;
}

QLabel#statusConnected {
    background-color: #dcfce7;
    color: #166534;
    border: 1px solid #86efac;
    border-radius: 12px;
    padding: 4px 10px;
    font-size: 12px;
    font-weight: 600;
}

QLabel#statusDisconnected {
    background-color: #fee2e2;
    color: #991b1b;
    border: 1px solid #fca5a5;
    border-radius: 12px;
    padding: 4px 10px;
    font-size: 12px;
    font-weight: 600;
}

/* Cards de registro (estilo Foto 3) */
QFrame#entityCard {
    background-color: #f3f7ff;
    border: 1px solid #e2ecff;
    border-radius: 16px;
}

QFrame#entityCard:hover {
    background-color: #eaf2ff;
    border-color: #bfdbfe;
}

QLabel#cardTitle {
    font-size: 15px;
    font-weight: 700;
    color: #1d6bf3;
}

QLabel#cardSub {
    font-size: 12px;
    color: #4b74c9;
}

QLabel#cardMeta {
    font-size: 12px;
    color: #475569;
}

/* Seções de formulário (estilo Foto 2) */
QFrame#formSection {
    background-color: #f8faff;
    border: 1px solid #e5eefc;
    border-radius: 16px;
}

QFrame#inlineRowCard {
    background-color: #ffffff;
    border: 1px solid #dbe6fa;
    border-radius: 12px;
}

QFrame#warningBanner {
    background-color: #fffbeb;
    border: 1px solid #fcd34d;
    border-radius: 12px;
}

QLabel#warningText {
    color: #92400e;
    font-weight: 600;
    font-size: 12px;
}

QLabel#pillBadge {
    background-color: #e0edff;
    color: #1d4ed8;
    border-radius: 10px;
    padding: 3px 10px;
    font-size: 11px;
    font-weight: 700;
}

QLabel#pillGreen {
    background-color: #dcfce7;
    color: #15803d;
    border-radius: 10px;
    padding: 3px 10px;
    font-size: 11px;
    font-weight: 700;
}

QLabel#pillAmber {
    background-color: #fef3c7;
    color: #b45309;
    border-radius: 10px;
    padding: 3px 10px;
    font-size: 11px;
    font-weight: 700;
}

QLabel#pillRed {
    background-color: #fee2e2;
    color: #b91c1c;
    border-radius: 10px;
    padding: 3px 10px;
    font-size: 11px;
    font-weight: 700;
}

/* Sub-abas em formato de pílulas */
QPushButton#subTabBtn {
    background-color: #f1f5f9;
    color: #475569;
    border: 1px solid #e2e8f0;
    border-radius: 16px;
    padding: 7px 16px;
    font-weight: 600;
}

QPushButton#subTabBtn:hover {
    background-color: #e2e8f0;
    color: #0f172a;
}

QPushButton#subTabBtn[active="true"] {
    background-color: #1d6bf3;
    color: #ffffff;
    border-color: #1d6bf3;
}

/* Botões */
QPushButton {
    background-color: #ffffff;
    color: #1e293b;
    border: 1px solid #d7e0ef;
    border-radius: 10px;
    padding: 8px 15px;
    font-weight: 600;
}

QPushButton:hover {
    background-color: #f1f5f9;
    border-color: #b6c6e0;
}

QPushButton:disabled {
    background-color: #f8fafc;
    color: #94a3b8;
    border-color: #e2e8f0;
}

QPushButton#primaryBtn {
    background-color: #1d6bf3;
    color: #ffffff;
    border: none;
    border-radius: 12px;
    padding: 9px 18px;
    font-weight: 700;
}

QPushButton#primaryBtn:hover {
    background-color: #1558d6;
}

QPushButton#primaryBtn:disabled {
    background-color: #93c5fd;
    color: #eff6ff;
}

QPushButton#fabBtn {
    background-color: #1d6bf3;
    color: #ffffff;
    border: none;
    border-radius: 20px;
    padding: 9px 20px;
    font-size: 14px;
    font-weight: 700;
}

QPushButton#fabBtn:hover {
    background-color: #1558d6;
}

QPushButton#ghostBlueBtn {
    background-color: transparent;
    color: #1d6bf3;
    border: none;
    padding: 6px 10px;
    font-weight: 700;
}

QPushButton#ghostBlueBtn:hover {
    background-color: #e3eeff;
    border-radius: 8px;
}

QPushButton#cardEditBtn {
    background-color: #ffffff;
    color: #1d6bf3;
    border: 1px solid #cfe0ff;
    border-radius: 8px;
    padding: 5px 12px;
    font-size: 12px;
    font-weight: 700;
}

QPushButton#cardEditBtn:hover {
    background-color: #1d6bf3;
    color: #ffffff;
}

QPushButton#cardDeleteBtn {
    background-color: #ffffff;
    color: #dc2626;
    border: 1px solid #fecaca;
    border-radius: 8px;
    padding: 5px 12px;
    font-size: 12px;
    font-weight: 700;
}

QPushButton#cardDeleteBtn:hover {
    background-color: #dc2626;
    color: #ffffff;
}

QPushButton#smallDangerBtn {
    background-color: #fee2e2;
    color: #b91c1c;
    border: 1px solid #fca5a5;
    border-radius: 8px;
    padding: 5px 10px;
    font-weight: 700;
}

QPushButton#smallDangerBtn:hover {
    background-color: #dc2626;
    color: #ffffff;
}

/* Inputs arredondados estilo Foto 2 e 3 */
QLineEdit, QComboBox, QSpinBox, QDateEdit, QTimeEdit, QDateTimeEdit, QPlainTextEdit {
    background-color: #ffffff;
    color: #111827;
    border: 1px solid #dfe6f2;
    border-radius: 10px;
    padding: 8px 12px;
    min-height: 20px;
}

QLineEdit:focus, QComboBox:focus, QSpinBox:focus, QDateEdit:focus, QTimeEdit:focus, QDateTimeEdit:focus, QPlainTextEdit:focus {
    border: 1.5px solid #1d6bf3;
}

QLineEdit:disabled, QComboBox:disabled, QDateEdit:disabled, QTimeEdit:disabled, QDateTimeEdit:disabled {
    background-color: #f1f5f9;
    color: #94a3b8;
    border-color: #e2e8f0;
}

QComboBox::drop-down {
    border: none;
    width: 28px;
}

QComboBox::down-arrow {
    image: none;
    width: 0px;
    height: 0px;
    border-left: 5px solid transparent;
    border-right: 5px solid transparent;
    border-top: 6px solid #64748b;
    margin-right: 10px;
}

QComboBox QAbstractItemView {
    background-color: #ffffff;
    color: #111827;
    border: 1px solid #cbd5e1;
    selection-background-color: #1d6bf3;
    selection-color: #ffffff;
    outline: none;
    padding: 4px;
}

/* Radios e Checkboxes (Foto 2) */
QRadioButton, QCheckBox {
    spacing: 8px;
    color: #1f2937;
    background-color: transparent;
}

QRadioButton::indicator {
    width: 17px;
    height: 17px;
    border-radius: 9px;
    border: 1.5px solid #94a3b8;
    background-color: #ffffff;
}

QRadioButton::indicator:checked {
    border: 5px solid #1d6bf3;
    background-color: #ffffff;
}

QCheckBox::indicator {
    width: 17px;
    height: 17px;
    border-radius: 5px;
    border: 1.5px solid #94a3b8;
    background-color: #ffffff;
}

QCheckBox::indicator:checked {
    background-color: #1d6bf3;
    border-color: #1d6bf3;
}

/* Tabela de resultados SQL */
QTableWidget {
    background-color: #ffffff;
    alternate-background-color: #f8faff;
    gridline-color: #e5eefc;
    border: 1px solid #dfe6f2;
    border-radius: 12px;
    selection-background-color: #dbeafe;
    selection-color: #1e3a8a;
}

QHeaderView::section {
    background-color: #f2f6ff;
    color: #334155;
    padding: 8px 10px;
    border: none;
    border-right: 1px solid #e2ecff;
    border-bottom: 1px solid #d5e2fb;
    font-weight: 700;
    font-size: 12px;
}

QListWidget {
    background-color: #f8faff;
    border: 1px solid #e2ecff;
    border-radius: 12px;
    padding: 6px;
    outline: none;
}

QListWidget::item {
    padding: 9px 12px;
    border-radius: 8px;
    margin: 2px 0;
    color: #334155;
    font-weight: 600;
}

QListWidget::item:hover {
    background-color: #e8f1ff;
}

QListWidget::item:selected {
    background-color: #1d6bf3;
    color: #ffffff;
}

QStatusBar {
    background-color: #f8faff;
    border-top: 1px solid #e5eefc;
    color: #475569;
    padding: 2px 10px;
}

/* Scrollbars */
QScrollBar:vertical {
    background: transparent;
    width: 9px;
    margin: 2px;
}
QScrollBar::handle:vertical {
    background: #cbd5e1;
    border-radius: 4px;
    min-height: 28px;
}
QScrollBar::handle:vertical:hover {
    background: #94a3b8;
}
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {
    height: 0px;
}
QScrollBar:horizontal {
    background: transparent;
    height: 9px;
    margin: 2px;
}
QScrollBar::handle:horizontal {
    background: #cbd5e1;
    border-radius: 4px;
    min-width: 28px;
}
QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal {
    width: 0px;
}
"""


DARK_QSS = """
QMainWindow, QDialog, QMessageBox {
    background-color: #0b1120;
    color: #e2e8f0;
}

QWidget {
    color: #e2e8f0;
    font-family: "Segoe UI", "Inter", sans-serif;
    font-size: 13px;
}

QLabel {
    background-color: transparent;
}

QScrollArea {
    border: none;
    background-color: #0b1120;
}

QScrollArea > QWidget > QWidget, QWidget#scrollContent {
    background-color: #0b1120;
}

QFrame#topBar {
    background-color: #111827;
    border-bottom: 1px solid #1e293b;
}

QLabel#pageTitle {
    font-size: 24px;
    font-weight: 800;
    color: #f8fafc;
}

QLabel#heroTitle {
    font-size: 26px;
    font-weight: 800;
    color: #f8fafc;
}

QLabel#heroSubtitle {
    font-size: 15px;
    font-weight: 600;
    color: #cbd5e1;
}

QLabel#sectionHeading {
    font-size: 16px;
    font-weight: 700;
    color: #f8fafc;
}

QLabel#fieldCaption {
    font-size: 13px;
    font-weight: 600;
    color: #e2e8f0;
}

QLabel#muted {
    font-size: 12px;
    color: #94a3b8;
}

QLabel#countLabel {
    font-size: 13px;
    font-weight: 600;
    color: #94a3b8;
}

QLabel#statusConnected {
    background-color: #052e16;
    color: #86efac;
    border: 1px solid #166534;
    border-radius: 12px;
    padding: 4px 10px;
    font-size: 12px;
    font-weight: 600;
}

QLabel#statusDisconnected {
    background-color: #450a0a;
    color: #fca5a5;
    border: 1px solid #991b1b;
    border-radius: 12px;
    padding: 4px 10px;
    font-size: 12px;
    font-weight: 600;
}

QFrame#entityCard {
    background-color: #111c30;
    border: 1px solid #1e2f4d;
    border-radius: 16px;
}

QFrame#entityCard:hover {
    background-color: #162540;
    border-color: #3b82f6;
}

QLabel#cardTitle {
    font-size: 15px;
    font-weight: 700;
    color: #60a5fa;
}

QLabel#cardSub {
    font-size: 12px;
    color: #93c5fd;
}

QLabel#cardMeta {
    font-size: 12px;
    color: #94a3b8;
}

QFrame#formSection {
    background-color: #111827;
    border: 1px solid #1e293b;
    border-radius: 16px;
}

QFrame#inlineRowCard {
    background-color: #0f172a;
    border: 1px solid #26344a;
    border-radius: 12px;
}

QFrame#warningBanner {
    background-color: #422006;
    border: 1px solid #b45309;
    border-radius: 12px;
}

QLabel#warningText {
    color: #fde68a;
    font-weight: 600;
    font-size: 12px;
}

QLabel#pillBadge {
    background-color: #172554;
    color: #93c5fd;
    border-radius: 10px;
    padding: 3px 10px;
    font-size: 11px;
    font-weight: 700;
}

QLabel#pillGreen {
    background-color: #052e16;
    color: #86efac;
    border-radius: 10px;
    padding: 3px 10px;
    font-size: 11px;
    font-weight: 700;
}

QLabel#pillAmber {
    background-color: #451a03;
    color: #fcd34d;
    border-radius: 10px;
    padding: 3px 10px;
    font-size: 11px;
    font-weight: 700;
}

QLabel#pillRed {
    background-color: #450a0a;
    color: #fca5a5;
    border-radius: 10px;
    padding: 3px 10px;
    font-size: 11px;
    font-weight: 700;
}

QPushButton#subTabBtn {
    background-color: #1e293b;
    color: #cbd5e1;
    border: 1px solid #334155;
    border-radius: 16px;
    padding: 7px 16px;
    font-weight: 600;
}

QPushButton#subTabBtn:hover {
    background-color: #334155;
    color: #f8fafc;
}

QPushButton#subTabBtn[active="true"] {
    background-color: #2563eb;
    color: #ffffff;
    border-color: #3b82f6;
}

QPushButton {
    background-color: #1e293b;
    color: #e2e8f0;
    border: 1px solid #334155;
    border-radius: 10px;
    padding: 8px 15px;
    font-weight: 600;
}

QPushButton:hover {
    background-color: #334155;
    border-color: #475569;
}

QPushButton:disabled {
    background-color: #111827;
    color: #475569;
    border-color: #1e293b;
}

QPushButton#primaryBtn {
    background-color: #2563eb;
    color: #ffffff;
    border: none;
    border-radius: 12px;
    padding: 9px 18px;
    font-weight: 700;
}

QPushButton#primaryBtn:hover {
    background-color: #3b82f6;
}

QPushButton#fabBtn {
    background-color: #2563eb;
    color: #ffffff;
    border: none;
    border-radius: 20px;
    padding: 9px 20px;
    font-size: 14px;
    font-weight: 700;
}

QPushButton#fabBtn:hover {
    background-color: #3b82f6;
}

QPushButton#ghostBlueBtn {
    background-color: transparent;
    color: #60a5fa;
    border: none;
    padding: 6px 10px;
    font-weight: 700;
}

QPushButton#ghostBlueBtn:hover {
    background-color: #1e293b;
    border-radius: 8px;
}

QPushButton#cardEditBtn {
    background-color: #172554;
    color: #93c5fd;
    border: 1px solid #1d4ed8;
    border-radius: 8px;
    padding: 5px 12px;
    font-size: 12px;
    font-weight: 700;
}

QPushButton#cardEditBtn:hover {
    background-color: #2563eb;
    color: #ffffff;
}

QPushButton#cardDeleteBtn {
    background-color: #450a0a;
    color: #fca5a5;
    border: 1px solid #991b1b;
    border-radius: 8px;
    padding: 5px 12px;
    font-size: 12px;
    font-weight: 700;
}

QPushButton#cardDeleteBtn:hover {
    background-color: #dc2626;
    color: #ffffff;
}

QPushButton#smallDangerBtn {
    background-color: #450a0a;
    color: #fca5a5;
    border: 1px solid #991b1b;
    border-radius: 8px;
    padding: 5px 10px;
    font-weight: 700;
}

QPushButton#smallDangerBtn:hover {
    background-color: #dc2626;
    color: #ffffff;
}

QLineEdit, QComboBox, QSpinBox, QDateEdit, QTimeEdit, QDateTimeEdit, QPlainTextEdit {
    background-color: #0f172a;
    color: #f1f5f9;
    border: 1px solid #334155;
    border-radius: 10px;
    padding: 8px 12px;
    min-height: 20px;
}

QLineEdit:focus, QComboBox:focus, QSpinBox:focus, QDateEdit:focus, QTimeEdit:focus, QDateTimeEdit:focus, QPlainTextEdit:focus {
    border: 1.5px solid #3b82f6;
}

QLineEdit:disabled, QComboBox:disabled, QDateEdit:disabled, QTimeEdit:disabled, QDateTimeEdit:disabled {
    background-color: #1e293b;
    color: #64748b;
    border-color: #1e293b;
}

QComboBox::drop-down {
    border: none;
    width: 28px;
}

QComboBox::down-arrow {
    image: none;
    width: 0px;
    height: 0px;
    border-left: 5px solid transparent;
    border-right: 5px solid transparent;
    border-top: 6px solid #94a3b8;
    margin-right: 10px;
}

QComboBox QAbstractItemView {
    background-color: #0f172a;
    color: #f1f5f9;
    border: 1px solid #334155;
    selection-background-color: #2563eb;
    selection-color: #ffffff;
    outline: none;
    padding: 4px;
}

QRadioButton, QCheckBox {
    spacing: 8px;
    color: #e2e8f0;
    background-color: transparent;
}

QRadioButton::indicator {
    width: 17px;
    height: 17px;
    border-radius: 9px;
    border: 1.5px solid #475569;
    background-color: #0f172a;
}

QRadioButton::indicator:checked {
    border: 5px solid #3b82f6;
    background-color: #0f172a;
}

QCheckBox::indicator {
    width: 17px;
    height: 17px;
    border-radius: 5px;
    border: 1.5px solid #475569;
    background-color: #0f172a;
}

QCheckBox::indicator:checked {
    background-color: #3b82f6;
    border-color: #3b82f6;
}

QCalendarWidget QWidget {
    background-color: #111827;
    color: #e2e8f0;
}

QCalendarWidget QAbstractItemView:enabled {
    background-color: #0f172a;
    color: #f1f5f9;
    selection-background-color: #2563eb;
    selection-color: #ffffff;
}

QCalendarWidget QToolButton {
    background-color: #1e293b;
    color: #f1f5f9;
    border-radius: 4px;
    padding: 4px 8px;
}

QTableWidget {
    background-color: #111827;
    alternate-background-color: #162033;
    gridline-color: #1e293b;
    border: 1px solid #1e293b;
    border-radius: 12px;
    selection-background-color: #1e3a8a;
    selection-color: #f8fafc;
}

QHeaderView::section {
    background-color: #1e293b;
    color: #cbd5e1;
    padding: 8px 10px;
    border: none;
    border-right: 1px solid #334155;
    border-bottom: 1px solid #334155;
    font-weight: 700;
    font-size: 12px;
}

QListWidget {
    background-color: #111827;
    border: 1px solid #1e293b;
    border-radius: 12px;
    padding: 6px;
    outline: none;
}

QListWidget::item {
    padding: 9px 12px;
    border-radius: 8px;
    margin: 2px 0;
    color: #cbd5e1;
    font-weight: 600;
}

QListWidget::item:hover {
    background-color: #1e293b;
}

QListWidget::item:selected {
    background-color: #2563eb;
    color: #ffffff;
}

QStatusBar {
    background-color: #111827;
    border-top: 1px solid #1e293b;
    color: #94a3b8;
    padding: 2px 10px;
}

QScrollBar:vertical {
    background: transparent;
    width: 9px;
    margin: 2px;
}
QScrollBar::handle:vertical {
    background: #334155;
    border-radius: 4px;
    min-height: 28px;
}
QScrollBar::handle:vertical:hover {
    background: #475569;
}
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {
    height: 0px;
}
QScrollBar:horizontal {
    background: transparent;
    height: 9px;
    margin: 2px;
}
QScrollBar::handle:horizontal {
    background: #334155;
    border-radius: 4px;
    min-width: 28px;
}
QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal {
    width: 0px;
}
"""


def _build_palette(dark_mode: bool) -> QPalette:
    pal = QPalette()
    if dark_mode:
        pal.setColor(QPalette.Window, QColor("#0b1120"))
        pal.setColor(QPalette.WindowText, QColor("#e2e8f0"))
        pal.setColor(QPalette.Base, QColor("#0f172a"))
        pal.setColor(QPalette.AlternateBase, QColor("#162033"))
        pal.setColor(QPalette.Text, QColor("#f1f5f9"))
        pal.setColor(QPalette.Button, QColor("#1e293b"))
        pal.setColor(QPalette.ButtonText, QColor("#e2e8f0"))
        pal.setColor(QPalette.Highlight, QColor("#2563eb"))
        pal.setColor(QPalette.HighlightedText, QColor("#ffffff"))
        pal.setColor(QPalette.PlaceholderText, QColor("#64748b"))
    else:
        pal.setColor(QPalette.Window, QColor("#ffffff"))
        pal.setColor(QPalette.WindowText, QColor("#111827"))
        pal.setColor(QPalette.Base, QColor("#ffffff"))
        pal.setColor(QPalette.AlternateBase, QColor("#f8faff"))
        pal.setColor(QPalette.Text, QColor("#111827"))
        pal.setColor(QPalette.Button, QColor("#ffffff"))
        pal.setColor(QPalette.ButtonText, QColor("#1e293b"))
        pal.setColor(QPalette.Highlight, QColor("#1d6bf3"))
        pal.setColor(QPalette.HighlightedText, QColor("#ffffff"))
        pal.setColor(QPalette.PlaceholderText, QColor("#94a3b8"))
    return pal


def apply_app_theme(app: QApplication, dark_mode: bool) -> None:
    app.setPalette(_build_palette(dark_mode))
    app.setStyleSheet(DARK_QSS if dark_mode else LIGHT_QSS)


class ThemeSwitch(QAbstractButton):
    """Switch animado estilo pill para alternar entre tema claro e escuro."""

    def __init__(self, parent: QWidget | None = None, checked: bool = False) -> None:
        super().__init__(parent)
        self.setCheckable(True)
        self.setChecked(checked)
        self.setCursor(Qt.PointingHandCursor)
        self.setFixedSize(58, 28)
        self.setToolTip("Alternar tema Claro / Escuro")

        self._offset = 1.0 if checked else 0.0
        self._anim = QPropertyAnimation(self, b"offset", self)
        self._anim.setDuration(180)
        self._anim.setEasingCurve(QEasingCurve.InOutCubic)
        self.toggled.connect(self._start)

    @pyqtProperty(float)
    def offset(self) -> float:
        return self._offset

    @offset.setter
    def offset(self, value: float) -> None:
        self._offset = value
        self.update()

    def _start(self, checked: bool) -> None:
        self._anim.stop()
        self._anim.setStartValue(self._offset)
        self._anim.setEndValue(1.0 if checked else 0.0)
        self._anim.start()

    def sizeHint(self) -> QSize:
        return QSize(58, 28)

    def paintEvent(self, event) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        w, h = self.width(), self.height()
        r = h / 2.0

        if self.isChecked():
            track, border, knob = QColor("#1e293b"), QColor("#3b82f6"), QColor("#3b82f6")
        else:
            track, border, knob = QColor("#dbeafe"), QColor("#bfdbfe"), QColor("#ffffff")

        p.setPen(border)
        p.setBrush(track)
        p.drawRoundedRect(QRectF(0.5, 0.5, w - 1, h - 1), r, r)

        f = QFont("Segoe UI Emoji", 9)
        p.setFont(f)
        p.setPen(QColor("#f59e0b") if not self.isChecked() else QColor("#64748b"))
        p.drawText(QRectF(4, 0, h - 2, h), Qt.AlignCenter, "☀")
        p.setPen(QColor("#93c5fd") if self.isChecked() else QColor("#94a3b8"))
        p.drawText(QRectF(w - h - 2, 0, h - 2, h), Qt.AlignCenter, "🌙")

        m = 3.0
        ks = h - 2 * m
        kx = m + self._offset * (w - ks - 2 * m)
        p.setPen(Qt.NoPen)
        p.setBrush(knob)
        p.drawEllipse(QRectF(kx, m, ks, ks))
        p.end()
