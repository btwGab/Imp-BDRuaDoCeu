"""Temas claro e escuro (QPalette + QSS completo) e widget animado de switch de tema."""

from __future__ import annotations

from PyQt5.QtCore import QEasingCurve, QPropertyAnimation, QRectF, QSize, Qt, pyqtProperty
from PyQt5.QtGui import QColor, QFont, QPainter, QPalette
from PyQt5.QtWidgets import QAbstractButton, QApplication, QWidget


LIGHT_QSS = """
QMainWindow, QDialog, QMessageBox {
    background-color: #f4f6fa;
    color: #0f172a;
}

QWidget {
    color: #0f172a;
    font-family: "Segoe UI", "Inter", sans-serif;
    font-size: 13px;
}

QLabel {
    background-color: transparent;
}

/* ScrollAreas e áreas internas */
QScrollArea {
    border: none;
    background-color: #f4f6fa;
}

QScrollArea > QWidget > QWidget, QWidget#scrollContent {
    background-color: #f4f6fa;
}

QSplitter::handle {
    background-color: #e2e8f0;
}

/* Sidebar e barras */
QFrame#sidebar {
    background-color: #ffffff;
    border-right: 1px solid #e2e8f0;
}

QFrame#topBar {
    background-color: #ffffff;
    border-bottom: 1px solid #e2e8f0;
}

QFrame#card {
    background-color: #ffffff;
    border: 1px solid #e2e8f0;
    border-radius: 10px;
}

QFrame#prereqBar {
    background-color: #ffffff;
    border: 1px solid #e2e8f0;
    border-radius: 9px;
}

QFrame#relationRow {
    background-color: #ffffff;
    border: 1px solid #e2e8f0;
    border-radius: 8px;
}

QFrame#warningBanner {
    background-color: #fef3c7;
    border: 1px solid #f59e0b;
    border-radius: 8px;
}

QLabel#warningText {
    color: #92400e;
    font-weight: 600;
    background-color: transparent;
}

QLabel#appTitle {
    font-size: 16px;
    font-weight: 700;
    color: #0f172a;
}

QLabel#sectionTitle {
    font-size: 11px;
    font-weight: 700;
    color: #64748b;
    letter-spacing: 0.6px;
}

QLabel#tableTitle {
    font-size: 18px;
    font-weight: 700;
    color: #0f172a;
}

QLabel#subtitle {
    font-size: 12px;
    color: #64748b;
}

QLabel#fieldLabel {
    font-size: 13px;
    color: #0f172a;
}

QLabel#fieldLabelRequired {
    font-size: 13px;
    font-weight: 700;
    color: #0f172a;
}

QLabel#statusConnected {
    background-color: #dcfce7;
    color: #166534;
    border: 1px solid #86efac;
    border-radius: 6px;
    padding: 5px 9px;
    font-weight: 600;
    font-size: 12px;
}

QLabel#statusDisconnected {
    background-color: #fee2e2;
    color: #991b1b;
    border: 1px solid #fca5a5;
    border-radius: 6px;
    padding: 5px 9px;
    font-weight: 600;
    font-size: 12px;
}

QLabel#badge {
    background-color: #eff6ff;
    color: #1d4ed8;
    border: 1px solid #bfdbfe;
    border-radius: 10px;
    padding: 2px 10px;
    font-size: 11px;
    font-weight: 600;
}

/* Chips clicáveis de Pré-requisitos */
QPushButton#prereqOk {
    background-color: #ecfdf5;
    color: #047857;
    border: 1px solid #a7f3d0;
    border-radius: 12px;
    padding: 3px 10px;
    font-size: 12px;
    font-weight: 600;
}

QPushButton#prereqOk:hover {
    background-color: #d1fae5;
    border-color: #6ee7b7;
}

QPushButton#prereqMissing {
    background-color: #fef2f2;
    color: #b91c1c;
    border: 1px solid #fca5a5;
    border-radius: 12px;
    padding: 3px 10px;
    font-size: 12px;
    font-weight: 700;
}

QPushButton#prereqMissing:hover {
    background-color: #fee2e2;
    border-color: #ef4444;
}

QPushButton#prereqOptional {
    background-color: #f1f5f9;
    color: #475569;
    border: 1px solid #cbd5e1;
    border-radius: 12px;
    padding: 3px 10px;
    font-size: 12px;
    font-weight: 500;
}

QPushButton#prereqOptional:hover {
    background-color: #e2e8f0;
}

/* Tabs */
QTabWidget::pane {
    border: 1px solid #e2e8f0;
    border-radius: 8px;
    background-color: #f4f6fa;
    top: -1px;
}

QTabBar::tab {
    background-color: #e2e8f0;
    color: #475569;
    border: 1px solid #cbd5e1;
    border-bottom: none;
    border-top-left-radius: 7px;
    border-top-right-radius: 7px;
    padding: 7px 14px;
    margin-right: 4px;
    font-weight: 600;
}

QTabBar::tab:selected {
    background-color: #ffffff;
    color: #1d4ed8;
    border-color: #cbd5e1;
}

QTabBar::tab:hover:!selected {
    background-color: #f1f5f9;
    color: #0f172a;
}

/* Lista de Tabelas */
QListWidget {
    background-color: transparent;
    border: none;
    outline: none;
    padding: 4px;
}

QListWidget::item {
    padding: 9px 12px;
    margin: 2px 0px;
    border-radius: 8px;
    color: #334155;
    font-weight: 500;
}

QListWidget::item:hover {
    background-color: #f1f5f9;
    color: #0f172a;
}

QListWidget::item:selected {
    background-color: #2563eb;
    color: #ffffff;
    font-weight: 600;
}

/* Tabela de Dados */
QTableWidget {
    background-color: #ffffff;
    alternate-background-color: #f8fafc;
    gridline-color: #e2e8f0;
    border: 1px solid #e2e8f0;
    border-radius: 10px;
    selection-background-color: #dbeafe;
    selection-color: #0f172a;
    outline: none;
}

QTableWidget::item {
    padding: 6px 10px;
    border: none;
}

QTableWidget::item:selected {
    background-color: #dbeafe;
    color: #1e3a8a;
}

QHeaderView::section {
    background-color: #f1f5f9;
    color: #334155;
    padding: 8px 10px;
    border: none;
    border-right: 1px solid #e2e8f0;
    border-bottom: 1px solid #cbd5e1;
    font-weight: 700;
    font-size: 12px;
}

QHeaderView::section:hover {
    background-color: #e2e8f0;
}

QTableCornerButton::section {
    background-color: #f1f5f9;
    border: none;
    border-bottom: 1px solid #cbd5e1;
    border-right: 1px solid #e2e8f0;
}

/* Inputs */
QLineEdit, QComboBox, QSpinBox, QDateEdit, QTimeEdit, QDateTimeEdit, QPlainTextEdit {
    background-color: #ffffff;
    color: #0f172a;
    border: 1px solid #cbd5e1;
    border-radius: 7px;
    padding: 6px 10px;
    min-height: 20px;
}

QLineEdit:focus, QComboBox:focus, QSpinBox:focus, QDateEdit:focus, QTimeEdit:focus, QDateTimeEdit:focus, QPlainTextEdit:focus {
    border: 1.5px solid #2563eb;
    background-color: #ffffff;
}

QLineEdit:disabled, QComboBox:disabled, QDateEdit:disabled, QTimeEdit:disabled, QDateTimeEdit:disabled {
    background-color: #f1f5f9;
    color: #94a3b8;
    border-color: #e2e8f0;
}

QComboBox::drop-down {
    border: none;
    width: 26px;
}

QComboBox::down-arrow {
    image: none;
    width: 0px;
    height: 0px;
    border-left: 5px solid transparent;
    border-right: 5px solid transparent;
    border-top: 6px solid #64748b;
    margin-right: 8px;
}

QComboBox QAbstractItemView {
    background-color: #ffffff;
    color: #0f172a;
    border: 1px solid #cbd5e1;
    selection-background-color: #2563eb;
    selection-color: #ffffff;
    outline: none;
    padding: 4px;
}

/* Botões */
QPushButton {
    background-color: #ffffff;
    color: #1e293b;
    border: 1px solid #cbd5e1;
    border-radius: 7px;
    padding: 7px 14px;
    font-weight: 600;
}

QPushButton:hover {
    background-color: #f1f5f9;
    border-color: #94a3b8;
}

QPushButton:pressed {
    background-color: #e2e8f0;
}

QPushButton:disabled {
    background-color: #f1f5f9;
    color: #94a3b8;
    border-color: #e2e8f0;
}

QPushButton#primaryBtn {
    background-color: #2563eb;
    color: #ffffff;
    border: 1px solid #1d4ed8;
}

QPushButton#primaryBtn:hover {
    background-color: #1d4ed8;
}

QPushButton#primaryBtn:pressed {
    background-color: #1e40af;
}

QPushButton#primaryBtn:disabled {
    background-color: #93c5fd;
    border-color: #93c5fd;
    color: #eff6ff;
}

QPushButton#dangerBtn {
    background-color: #fee2e2;
    color: #b91c1c;
    border: 1px solid #fca5a5;
}

QPushButton#dangerBtn:hover {
    background-color: #dc2626;
    color: #ffffff;
    border-color: #b91c1c;
}

QPushButton#dangerBtn:disabled {
    background-color: #f1f5f9;
    color: #94a3b8;
    border-color: #e2e8f0;
}

QPushButton#smallDangerBtn {
    background-color: #fee2e2;
    color: #b91c1c;
    border: 1px solid #fca5a5;
    border-radius: 6px;
    padding: 4px 9px;
    font-weight: 700;
}

QPushButton#smallDangerBtn:hover {
    background-color: #dc2626;
    color: #ffffff;
}

/* Checkboxes */
QCheckBox {
    spacing: 8px;
    color: #0f172a;
    background-color: transparent;
}

QCheckBox::indicator {
    width: 17px;
    height: 17px;
    border-radius: 4px;
    border: 1.5px solid #94a3b8;
    background-color: #ffffff;
}

QCheckBox::indicator:checked {
    background-color: #2563eb;
    border-color: #2563eb;
}

/* GroupBox */
QGroupBox {
    font-weight: 700;
    border: 1px solid #e2e8f0;
    border-radius: 8px;
    margin-top: 12px;
    padding-top: 14px;
    background-color: #ffffff;
}

QGroupBox::title {
    subcontrol-origin: margin;
    left: 12px;
    padding: 0 6px;
    color: #334155;
}

QStatusBar {
    background-color: #ffffff;
    border-top: 1px solid #e2e8f0;
    color: #475569;
    padding: 2px 8px;
}

QMenu {
    background-color: #ffffff;
    border: 1px solid #cbd5e1;
    border-radius: 8px;
    padding: 4px;
}

QMenu::item {
    padding: 7px 18px;
    border-radius: 5px;
}

QMenu::item:selected {
    background-color: #2563eb;
    color: #ffffff;
}

QToolTip {
    background-color: #0f172a;
    color: #f8fafc;
    border: 1px solid #334155;
    padding: 6px 8px;
    border-radius: 6px;
}

/* Scrollbars */
QScrollBar:vertical {
    background: transparent;
    width: 10px;
    margin: 2px;
}
QScrollBar::handle:vertical {
    background: #cbd5e1;
    border-radius: 5px;
    min-height: 24px;
}
QScrollBar::handle:vertical:hover {
    background: #94a3b8;
}
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {
    height: 0px;
}
QScrollBar:horizontal {
    background: transparent;
    height: 10px;
    margin: 2px;
}
QScrollBar::handle:horizontal {
    background: #cbd5e1;
    border-radius: 5px;
    min-width: 24px;
}
QScrollBar::handle:horizontal:hover {
    background: #94a3b8;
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

/* ScrollAreas e áreas internas — corrige fundo branco no modo escuro */
QScrollArea {
    border: none;
    background-color: #0b1120;
}

QScrollArea > QWidget > QWidget, QWidget#scrollContent {
    background-color: #0b1120;
}

QSplitter::handle {
    background-color: #1e293b;
}

/* Sidebar e barras */
QFrame#sidebar {
    background-color: #111827;
    border-right: 1px solid #1e293b;
}

QFrame#topBar {
    background-color: #111827;
    border-bottom: 1px solid #1e293b;
}

QFrame#card {
    background-color: #111827;
    border: 1px solid #1e293b;
    border-radius: 10px;
}

QFrame#prereqBar {
    background-color: #111827;
    border: 1px solid #1e293b;
    border-radius: 9px;
}

QFrame#relationRow {
    background-color: #111827;
    border: 1px solid #1e293b;
    border-radius: 8px;
}

QFrame#warningBanner {
    background-color: #422006;
    border: 1px solid #b45309;
    border-radius: 8px;
}

QLabel#warningText {
    color: #fde68a;
    font-weight: 600;
    background-color: transparent;
}

QLabel#appTitle {
    font-size: 16px;
    font-weight: 700;
    color: #f8fafc;
}

QLabel#sectionTitle {
    font-size: 11px;
    font-weight: 700;
    color: #94a3b8;
    letter-spacing: 0.6px;
}

QLabel#tableTitle {
    font-size: 18px;
    font-weight: 700;
    color: #f8fafc;
}

QLabel#subtitle {
    font-size: 12px;
    color: #94a3b8;
}

QLabel#fieldLabel {
    font-size: 13px;
    color: #e2e8f0;
}

QLabel#fieldLabelRequired {
    font-size: 13px;
    font-weight: 700;
    color: #f8fafc;
}

QLabel#statusConnected {
    background-color: #052e16;
    color: #86efac;
    border: 1px solid #166534;
    border-radius: 6px;
    padding: 5px 9px;
    font-weight: 600;
    font-size: 12px;
}

QLabel#statusDisconnected {
    background-color: #450a0a;
    color: #fca5a5;
    border: 1px solid #991b1b;
    border-radius: 6px;
    padding: 5px 9px;
    font-weight: 600;
    font-size: 12px;
}

QLabel#badge {
    background-color: #172554;
    color: #93c5fd;
    border: 1px solid #1d4ed8;
    border-radius: 10px;
    padding: 2px 10px;
    font-size: 11px;
    font-weight: 600;
}

/* Chips clicáveis de Pré-requisitos */
QPushButton#prereqOk {
    background-color: #052e16;
    color: #86efac;
    border: 1px solid #166534;
    border-radius: 12px;
    padding: 3px 10px;
    font-size: 12px;
    font-weight: 600;
}

QPushButton#prereqOk:hover {
    background-color: #14532d;
    border-color: #22c55e;
}

QPushButton#prereqMissing {
    background-color: #450a0a;
    color: #fca5a5;
    border: 1px solid #991b1b;
    border-radius: 12px;
    padding: 3px 10px;
    font-size: 12px;
    font-weight: 700;
}

QPushButton#prereqMissing:hover {
    background-color: #7f1d1d;
    border-color: #ef4444;
    color: #ffffff;
}

QPushButton#prereqOptional {
    background-color: #1e293b;
    color: #94a3b8;
    border: 1px solid #334155;
    border-radius: 12px;
    padding: 3px 10px;
    font-size: 12px;
    font-weight: 500;
}

QPushButton#prereqOptional:hover {
    background-color: #334155;
    color: #e2e8f0;
}

/* Tabs */
QTabWidget::pane {
    border: 1px solid #1e293b;
    border-radius: 8px;
    background-color: #0b1120;
    top: -1px;
}

QTabBar::tab {
    background-color: #111827;
    color: #94a3b8;
    border: 1px solid #1e293b;
    border-bottom: none;
    border-top-left-radius: 7px;
    border-top-right-radius: 7px;
    padding: 7px 14px;
    margin-right: 4px;
    font-weight: 600;
}

QTabBar::tab:selected {
    background-color: #1e293b;
    color: #93c5fd;
    border-color: #334155;
}

QTabBar::tab:hover:!selected {
    background-color: #162033;
    color: #e2e8f0;
}

/* Lista de Tabelas */
QListWidget {
    background-color: transparent;
    border: none;
    outline: none;
    padding: 4px;
}

QListWidget::item {
    padding: 9px 12px;
    margin: 2px 0px;
    border-radius: 8px;
    color: #cbd5e1;
    font-weight: 500;
}

QListWidget::item:hover {
    background-color: #1e293b;
    color: #f8fafc;
}

QListWidget::item:selected {
    background-color: #2563eb;
    color: #ffffff;
    font-weight: 600;
}

/* Tabela de Dados */
QTableWidget {
    background-color: #111827;
    alternate-background-color: #162033;
    gridline-color: #1e293b;
    border: 1px solid #1e293b;
    border-radius: 10px;
    selection-background-color: #1e3a8a;
    selection-color: #f8fafc;
    outline: none;
}

QTableWidget::item {
    padding: 6px 10px;
    border: none;
}

QTableWidget::item:selected {
    background-color: #1d4ed8;
    color: #ffffff;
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

QHeaderView::section:hover {
    background-color: #334155;
}

QTableCornerButton::section {
    background-color: #1e293b;
    border: none;
    border-bottom: 1px solid #334155;
    border-right: 1px solid #334155;
}

/* Inputs */
QLineEdit, QComboBox, QSpinBox, QDateEdit, QTimeEdit, QDateTimeEdit, QPlainTextEdit {
    background-color: #0f172a;
    color: #f1f5f9;
    border: 1px solid #334155;
    border-radius: 7px;
    padding: 6px 10px;
    min-height: 20px;
}

QLineEdit:focus, QComboBox:focus, QSpinBox:focus, QDateEdit:focus, QTimeEdit:focus, QDateTimeEdit:focus, QPlainTextEdit:focus {
    border: 1.5px solid #3b82f6;
    background-color: #0f172a;
}

QLineEdit:disabled, QComboBox:disabled, QDateEdit:disabled, QTimeEdit:disabled, QDateTimeEdit:disabled {
    background-color: #1e293b;
    color: #64748b;
    border-color: #1e293b;
}

QComboBox::drop-down {
    border: none;
    width: 26px;
}

QComboBox::down-arrow {
    image: none;
    width: 0px;
    height: 0px;
    border-left: 5px solid transparent;
    border-right: 5px solid transparent;
    border-top: 6px solid #94a3b8;
    margin-right: 8px;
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

/* Calendário no modo escuro */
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

/* Botões */
QPushButton {
    background-color: #1e293b;
    color: #e2e8f0;
    border: 1px solid #334155;
    border-radius: 7px;
    padding: 7px 14px;
    font-weight: 600;
}

QPushButton:hover {
    background-color: #334155;
    border-color: #475569;
}

QPushButton:pressed {
    background-color: #475569;
}

QPushButton:disabled {
    background-color: #111827;
    color: #475569;
    border-color: #1e293b;
}

QPushButton#primaryBtn {
    background-color: #2563eb;
    color: #ffffff;
    border: 1px solid #3b82f6;
}

QPushButton#primaryBtn:hover {
    background-color: #3b82f6;
}

QPushButton#primaryBtn:pressed {
    background-color: #1d4ed8;
}

QPushButton#primaryBtn:disabled {
    background-color: #1e3a8a;
    border-color: #1e3a8a;
    color: #64748b;
}

QPushButton#dangerBtn {
    background-color: #450a0a;
    color: #fca5a5;
    border: 1px solid #991b1b;
}

QPushButton#dangerBtn:hover {
    background-color: #dc2626;
    color: #ffffff;
    border-color: #ef4444;
}

QPushButton#dangerBtn:disabled {
    background-color: #111827;
    color: #475569;
    border-color: #1e293b;
}

QPushButton#smallDangerBtn {
    background-color: #450a0a;
    color: #fca5a5;
    border: 1px solid #991b1b;
    border-radius: 6px;
    padding: 4px 9px;
    font-weight: 700;
}

QPushButton#smallDangerBtn:hover {
    background-color: #dc2626;
    color: #ffffff;
}

/* Checkboxes */
QCheckBox {
    spacing: 8px;
    color: #e2e8f0;
    background-color: transparent;
}

QCheckBox::indicator {
    width: 17px;
    height: 17px;
    border-radius: 4px;
    border: 1.5px solid #475569;
    background-color: #0f172a;
}

QCheckBox::indicator:checked {
    background-color: #3b82f6;
    border-color: #3b82f6;
}

/* GroupBox */
QGroupBox {
    font-weight: 700;
    border: 1px solid #1e293b;
    border-radius: 8px;
    margin-top: 12px;
    padding-top: 14px;
    background-color: #111827;
}

QGroupBox::title {
    subcontrol-origin: margin;
    left: 12px;
    padding: 0 6px;
    color: #cbd5e1;
}

QStatusBar {
    background-color: #111827;
    border-top: 1px solid #1e293b;
    color: #94a3b8;
    padding: 2px 8px;
}

QMenu {
    background-color: #111827;
    border: 1px solid #334155;
    border-radius: 8px;
    padding: 4px;
}

QMenu::item {
    padding: 7px 18px;
    border-radius: 5px;
    color: #e2e8f0;
}

QMenu::item:selected {
    background-color: #2563eb;
    color: #ffffff;
}

QToolTip {
    background-color: #1e293b;
    color: #f8fafc;
    border: 1px solid #475569;
    padding: 6px 8px;
    border-radius: 6px;
}

/* Scrollbars */
QScrollBar:vertical {
    background: transparent;
    width: 10px;
    margin: 2px;
}
QScrollBar::handle:vertical {
    background: #334155;
    border-radius: 5px;
    min-height: 24px;
}
QScrollBar::handle:vertical:hover {
    background: #475569;
}
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {
    height: 0px;
}
QScrollBar:horizontal {
    background: transparent;
    height: 10px;
    margin: 2px;
}
QScrollBar::handle:horizontal {
    background: #334155;
    border-radius: 5px;
    min-width: 24px;
}
QScrollBar::handle:horizontal:hover {
    background: #475569;
}
QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal {
    width: 0px;
}
"""


def build_palette(dark_mode: bool) -> QPalette:
    """Constrói QPalette nativa coerente com o tema para evitar fundos claros residuais."""
    palette = QPalette()
    if dark_mode:
        palette.setColor(QPalette.Window, QColor("#0b1120"))
        palette.setColor(QPalette.WindowText, QColor("#e2e8f0"))
        palette.setColor(QPalette.Base, QColor("#0f172a"))
        palette.setColor(QPalette.AlternateBase, QColor("#162033"))
        palette.setColor(QPalette.ToolTipBase, QColor("#1e293b"))
        palette.setColor(QPalette.ToolTipText, QColor("#f8fafc"))
        palette.setColor(QPalette.Text, QColor("#f1f5f9"))
        palette.setColor(QPalette.Button, QColor("#1e293b"))
        palette.setColor(QPalette.ButtonText, QColor("#e2e8f0"))
        palette.setColor(QPalette.BrightText, QColor("#ffffff"))
        palette.setColor(QPalette.Highlight, QColor("#2563eb"))
        palette.setColor(QPalette.HighlightedText, QColor("#ffffff"))
        palette.setColor(QPalette.PlaceholderText, QColor("#64748b"))
        palette.setColor(QPalette.Disabled, QPalette.Text, QColor("#64748b"))
        palette.setColor(QPalette.Disabled, QPalette.ButtonText, QColor("#475569"))
    else:
        palette.setColor(QPalette.Window, QColor("#f4f6fa"))
        palette.setColor(QPalette.WindowText, QColor("#0f172a"))
        palette.setColor(QPalette.Base, QColor("#ffffff"))
        palette.setColor(QPalette.AlternateBase, QColor("#f8fafc"))
        palette.setColor(QPalette.ToolTipBase, QColor("#0f172a"))
        palette.setColor(QPalette.ToolTipText, QColor("#f8fafc"))
        palette.setColor(QPalette.Text, QColor("#0f172a"))
        palette.setColor(QPalette.Button, QColor("#ffffff"))
        palette.setColor(QPalette.ButtonText, QColor("#1e293b"))
        palette.setColor(QPalette.BrightText, QColor("#ffffff"))
        palette.setColor(QPalette.Highlight, QColor("#2563eb"))
        palette.setColor(QPalette.HighlightedText, QColor("#ffffff"))
        palette.setColor(QPalette.PlaceholderText, QColor("#94a3b8"))
        palette.setColor(QPalette.Disabled, QPalette.Text, QColor("#94a3b8"))
        palette.setColor(QPalette.Disabled, QPalette.ButtonText, QColor("#94a3b8"))
    return palette


def get_stylesheet(dark_mode: bool) -> str:
    return DARK_QSS if dark_mode else LIGHT_QSS


def apply_app_theme(app: QApplication, dark_mode: bool) -> None:
    """Aplica simultaneamente QPalette e QSS na instância do QApplication."""
    app.setPalette(build_palette(dark_mode))
    app.setStyleSheet(get_stylesheet(dark_mode))


class ThemeSwitch(QAbstractButton):
    """Switch animado estilo pill para alternar entre tema claro e escuro."""

    def __init__(self, parent: QWidget | None = None, checked: bool = False) -> None:
        super().__init__(parent)
        self.setCheckable(True)
        self.setChecked(checked)
        self.setCursor(Qt.PointingHandCursor)
        self.setFixedSize(62, 30)
        self.setToolTip("Alternar entre tema claro e escuro")

        self._offset = 1.0 if checked else 0.0
        self._anim = QPropertyAnimation(self, b"offset", self)
        self._anim.setDuration(180)
        self._anim.setEasingCurve(QEasingCurve.InOutCubic)
        self.toggled.connect(self._start_animation)

    @pyqtProperty(float)
    def offset(self) -> float:
        return self._offset

    @offset.setter
    def offset(self, value: float) -> None:
        self._offset = value
        self.update()

    def _start_animation(self, checked: bool) -> None:
        self._anim.stop()
        self._anim.setStartValue(self._offset)
        self._anim.setEndValue(1.0 if checked else 0.0)
        self._anim.start()

    def sizeHint(self) -> QSize:
        return QSize(62, 30)

    def paintEvent(self, event) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)

        w = self.width()
        h = self.height()
        radius = h / 2.0

        if self.isChecked():
            track_color = QColor("#1e293b")
            border_color = QColor("#3b82f6")
            knob_color = QColor("#3b82f6")
        else:
            track_color = QColor("#e2e8f0")
            border_color = QColor("#cbd5e1")
            knob_color = QColor("#ffffff")

        painter.setPen(border_color)
        painter.setBrush(track_color)
        painter.drawRoundedRect(QRectF(0.5, 0.5, w - 1, h - 1), radius, radius)

        icon_font = QFont("Segoe UI Emoji", 10)
        painter.setFont(icon_font)
        painter.setPen(QColor("#f59e0b") if not self.isChecked() else QColor("#64748b"))
        painter.drawText(QRectF(4, 0, h - 2, h), Qt.AlignCenter, "☀")
        painter.setPen(QColor("#93c5fd") if self.isChecked() else QColor("#94a3b8"))
        painter.drawText(QRectF(w - h - 2, 0, h - 2, h), Qt.AlignCenter, "🌙")

        margin = 3.0
        knob_size = h - 2 * margin
        knob_x = margin + self._offset * (w - knob_size - 2 * margin)
        painter.setPen(Qt.NoPen)
        painter.setBrush(knob_color)
        painter.drawEllipse(QRectF(knob_x, margin, knob_size, knob_size))
        painter.end()
