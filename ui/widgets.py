"""Widgets reutilizáveis no estilo visual Rua do Céu: Logo, Cards, Seções de Formulário e Campos."""

from __future__ import annotations

import datetime
import os
from typing import Any, Callable, Dict, List, Optional, Tuple

from PyQt5.QtCore import QDate, QDateTime, QPointF, QRectF, QSize, Qt, QTime, pyqtSignal
from PyQt5.QtGui import QColor, QFont, QPainter, QPen, QPixmap
from PyQt5.QtWidgets import (
    QButtonGroup,
    QCheckBox,
    QComboBox,
    QDateEdit,
    QDateTimeEdit,
    QFileDialog,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QRadioButton,
    QScrollArea,
    QSizePolicy,
    QTimeEdit,
    QVBoxLayout,
    QWidget,
)


# =====================================================================
# Logo "Rua do Céu" (usa logo.png se existir ou desenha fielmente em código)
# =====================================================================

class RuaDoCeuLogo(QWidget):
    """Logo colorido 'Rua do Céu' no topo da aplicação (carrega logo.png se presente)."""

    clicked = pyqtSignal()

    def __init__(self, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self.setCursor(Qt.PointingHandCursor)
        self.setFixedSize(112, 46)
        self._pixmap: Optional[QPixmap] = None

        raiz = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        for nome in ("logo.png", "logo_rua_do_ceu.png", "rua_do_ceu.png"):
            caminho = os.path.join(raiz, nome)
            if os.path.isfile(caminho):
                pix = QPixmap(caminho)
                if not pix.isNull():
                    self._pixmap = pix.scaled(
                        110, 44, Qt.KeepAspectRatio, Qt.SmoothTransformation
                    )
                    break

    def mousePressEvent(self, event) -> None:
        if event.button() == Qt.LeftButton:
            self.clicked.emit()
        super().mousePressEvent(event)

    def paintEvent(self, event) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        if self._pixmap is not None:
            y = (self.height() - self._pixmap.height()) // 2
            p.drawPixmap(0, y, self._pixmap)
            p.end()
            return

        # Linha 1: "Rua" (laranja, amarelo, vermelho)
        f_big = QFont("Segoe UI", 16, QFont.Black)
        p.setFont(f_big)
        letras_top = [("R", "#f97316", 2), ("u", "#f59e0b", 19), ("a", "#ef4444", 35)]
        for ch, cor, x in letras_top:
            p.setPen(QColor(cor))
            p.drawText(QRectF(x, -2, 24, 28), Qt.AlignLeft | Qt.AlignVCenter, ch)

        # "do" pequeno lateral
        f_small = QFont("Segoe UI", 7, QFont.Bold)
        p.setFont(f_small)
        p.setPen(QColor("#ec4899"))
        p.drawText(QRectF(56, 4, 24, 14), Qt.AlignLeft | Qt.AlignVCenter, "do")

        # Linha 2: "Céu" (rosa, azul, roxo)
        p.setFont(f_big)
        letras_bot = [("C", "#ec4899", 4), ("é", "#0ea5e9", 21), ("u", "#8b5cf6", 37)]
        for ch, cor, x in letras_bot:
            p.setPen(QColor(cor))
            p.drawText(QRectF(x, 18, 24, 28), Qt.AlignLeft | Qt.AlignVCenter, ch)
        p.end()


# =====================================================================
# Cards coloridos do menu principal (estilo Foto 1 adaptado para PC)
# =====================================================================

class DashboardTile(QPushButton):
    """Card colorido arredondado com título branco à esquerda e ícone vetorial à direita."""

    def __init__(
        self,
        titulo: str,
        subtitulo: str,
        cor_hex: str,
        icone_tipo: str,
        parent: Optional[QWidget] = None,
    ) -> None:
        super().__init__(parent)
        self.titulo = titulo
        self.subtitulo = subtitulo
        self.base_color = QColor(cor_hex)
        self.icone_tipo = icone_tipo
        self._hovered = False

        self.setCursor(Qt.PointingHandCursor)
        self.setMinimumSize(210, 118)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        self.setFixedHeight(122)

    def enterEvent(self, event) -> None:
        self._hovered = True
        self.update()
        super().enterEvent(event)

    def leaveEvent(self, event) -> None:
        self._hovered = False
        self.update()
        super().leaveEvent(event)

    def paintEvent(self, event) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)

        rect = QRectF(1, 1, self.width() - 2, self.height() - 2)
        bg = self.base_color.darker(108) if self._hovered else self.base_color
        p.setPen(Qt.NoPen)
        p.setBrush(bg)
        p.drawRoundedRect(rect, 20, 20)

        # Texto (canto inferior esquerdo, igual ao protótipo)
        p.setPen(QColor("#ffffff"))
        p.setFont(QFont("Segoe UI", 16, QFont.Bold))
        p.drawText(
            QRectF(20, self.height() - 56, self.width() - 92, 30),
            Qt.AlignLeft | Qt.AlignVCenter,
            self.titulo,
        )
        p.setPen(QColor(255, 255, 255, 215))
        p.setFont(QFont("Segoe UI", 9, QFont.Medium))
        p.drawText(
            QRectF(20, self.height() - 29, self.width() - 92, 20),
            Qt.AlignLeft | Qt.AlignVCenter,
            self.subtitulo,
        )

        # Ícone minimalista branco no canto direito
        pen = QPen(QColor(255, 255, 255, 235), 2.5, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin)
        p.setPen(pen)
        p.setBrush(Qt.NoBrush)
        ix = self.width() - 72
        iy = 22
        self._desenhar_icone(p, ix, iy, 50)
        p.end()

    def _desenhar_icone(self, p: QPainter, x: float, y: float, s: float) -> None:
        t = self.icone_tipo
        if t == "crianca":
            # Criança com braços erguidos (Foto 1)
            p.drawEllipse(QRectF(x + s * 0.36, y + s * 0.04, s * 0.28, s * 0.28))
            p.drawLine(QPointF(x + s * 0.12, y + s * 0.26), QPointF(x + s * 0.50, y + s * 0.44))
            p.drawLine(QPointF(x + s * 0.88, y + s * 0.26), QPointF(x + s * 0.50, y + s * 0.44))
            p.drawLine(QPointF(x + s * 0.50, y + s * 0.34), QPointF(x + s * 0.50, y + s * 0.66))
            p.drawLine(QPointF(x + s * 0.50, y + s * 0.66), QPointF(x + s * 0.28, y + s * 0.96))
            p.drawLine(QPointF(x + s * 0.50, y + s * 0.66), QPointF(x + s * 0.72, y + s * 0.96))
        elif t == "voluntario":
            # Pessoa em pé (Foto 1)
            p.drawEllipse(QRectF(x + s * 0.36, y + s * 0.04, s * 0.28, s * 0.28))
            p.drawRoundedRect(QRectF(x + s * 0.28, y + s * 0.36, s * 0.44, s * 0.30), 7, 7)
            p.drawLine(QPointF(x + s * 0.40, y + s * 0.66), QPointF(x + s * 0.40, y + s * 0.96))
            p.drawLine(QPointF(x + s * 0.60, y + s * 0.66), QPointF(x + s * 0.60, y + s * 0.96))
        elif t == "doacao":
            # Caixa de presente (Foto 1)
            p.drawRoundedRect(QRectF(x + s * 0.12, y + s * 0.34, s * 0.76, s * 0.56), 6, 6)
            p.drawLine(QPointF(x + s * 0.12, y + s * 0.52), QPointF(x + s * 0.88, y + s * 0.52))
            p.drawLine(QPointF(x + s * 0.50, y + s * 0.34), QPointF(x + s * 0.50, y + s * 0.90))
            p.drawEllipse(QRectF(x + s * 0.28, y + s * 0.14, s * 0.22, s * 0.20))
            p.drawEllipse(QRectF(x + s * 0.50, y + s * 0.14, s * 0.22, s * 0.20))
        elif t == "evento":
            # Calendário (Foto 1)
            p.drawRoundedRect(QRectF(x + s * 0.12, y + s * 0.20, s * 0.76, s * 0.70), 7, 7)
            p.drawLine(QPointF(x + s * 0.12, y + s * 0.42), QPointF(x + s * 0.88, y + s * 0.42))
            p.drawLine(QPointF(x + s * 0.32, y + s * 0.10), QPointF(x + s * 0.32, y + s * 0.26))
            p.drawLine(QPointF(x + s * 0.68, y + s * 0.10), QPointF(x + s * 0.68, y + s * 0.26))
            for gx in (0.30, 0.50, 0.70):
                for gy in (0.58, 0.74):
                    p.drawPoint(QPointF(x + s * gx, y + s * gy))
        elif t == "despesa":
            # Cédulas de dinheiro (Foto 1)
            p.drawRoundedRect(QRectF(x + s * 0.08, y + s * 0.22, s * 0.84, s * 0.48), 6, 6)
            p.drawEllipse(QRectF(x + s * 0.37, y + s * 0.33, s * 0.26, s * 0.26))
            p.drawLine(QPointF(x + s * 0.14, y + s * 0.80), QPointF(x + s * 0.86, y + s * 0.80))
            p.drawLine(QPointF(x + s * 0.20, y + s * 0.90), QPointF(x + s * 0.80, y + s * 0.90))
        elif t == "relatorio":
            # Gráfico de barras (Foto 1)
            p.drawLine(QPointF(x + s * 0.12, y + s * 0.14), QPointF(x + s * 0.12, y + s * 0.88))
            p.drawLine(QPointF(x + s * 0.12, y + s * 0.88), QPointF(x + s * 0.90, y + s * 0.88))
            p.drawRoundedRect(QRectF(x + s * 0.26, y + s * 0.46, s * 0.18, s * 0.42), 3, 3)
            p.drawRoundedRect(QRectF(x + s * 0.56, y + s * 0.26, s * 0.18, s * 0.62), 3, 3)
        elif t == "frente":
            # Casa / Comunidade
            p.drawLine(QPointF(x + s * 0.10, y + s * 0.48), QPointF(x + s * 0.50, y + s * 0.14))
            p.drawLine(QPointF(x + s * 0.90, y + s * 0.48), QPointF(x + s * 0.50, y + s * 0.14))
            p.drawRoundedRect(QRectF(x + s * 0.20, y + s * 0.46, s * 0.60, s * 0.44), 4, 4)
            p.drawRect(QRectF(x + s * 0.42, y + s * 0.64, s * 0.16, s * 0.26))
        elif t == "produto":
            # Caixa de estoque
            p.drawRoundedRect(QRectF(x + s * 0.14, y + s * 0.22, s * 0.72, s * 0.66), 7, 7)
            p.drawLine(QPointF(x + s * 0.14, y + s * 0.46), QPointF(x + s * 0.86, y + s * 0.46))
            p.drawLine(QPointF(x + s * 0.38, y + s * 0.62), QPointF(x + s * 0.62, y + s * 0.62))
        elif t == "repasse":
            # Entrega / Repasse (setas de envio + caixa)
            p.drawRoundedRect(QRectF(x + s * 0.12, y + s * 0.42, s * 0.46, s * 0.44), 6, 6)
            p.drawLine(QPointF(x + s * 0.58, y + s * 0.50), QPointF(x + s * 0.88, y + s * 0.50))
            p.drawLine(QPointF(x + s * 0.76, y + s * 0.36), QPointF(x + s * 0.88, y + s * 0.50))
            p.drawLine(QPointF(x + s * 0.76, y + s * 0.64), QPointF(x + s * 0.88, y + s * 0.50))


# =====================================================================
# Card de Registro para telas de listagem (estilo Foto 3 adaptado para PC)
# =====================================================================

class EntityCard(QFrame):
    """Card azul suave com ícone, título, metadados, pills e botões Editar/Excluir."""

    def __init__(
        self,
        titulo: str,
        subtitulo: str,
        detalhes: str = "",
        icone_emoji: str = "•",
        badges: Optional[List[Tuple[str, str]]] = None,
        on_edit: Optional[Callable[[], None]] = None,
        on_delete: Optional[Callable[[], None]] = None,
        parent: Optional[QWidget] = None,
    ) -> None:
        super().__init__(parent)
        self.setObjectName("entityCard")
        self.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
        self.setMinimumWidth(0)
        self._on_edit = on_edit
        if on_edit is not None:
            self.setCursor(Qt.PointingHandCursor)

        root = QHBoxLayout(self)
        root.setContentsMargins(18, 14, 16, 14)
        root.setSpacing(14)

        # Conteúdo textual
        info_col = QVBoxLayout()
        info_col.setSpacing(4)

        title_row = QHBoxLayout()
        title_row.setSpacing(8)
        icon_lbl = QLabel(icone_emoji)
        icon_lbl.setStyleSheet("font-size: 16px;")
        title_lbl = QLabel(titulo)
        title_lbl.setObjectName("cardTitle")
        title_lbl.setWordWrap(True)
        title_row.addWidget(icon_lbl)
        title_row.addWidget(title_lbl, 1)
        info_col.addLayout(title_row)

        if subtitulo:
            sub_lbl = QLabel(subtitulo)
            sub_lbl.setObjectName("cardSub")
            sub_lbl.setWordWrap(True)
            info_col.addWidget(sub_lbl)

        if detalhes:
            det_lbl = QLabel(detalhes)
            det_lbl.setObjectName("cardMeta")
            det_lbl.setWordWrap(True)
            info_col.addWidget(det_lbl)

        if badges:
            b_row = QHBoxLayout()
            b_row.setSpacing(6)
            for texto, estilo in badges:
                b = QLabel(texto)
                b.setObjectName(estilo)
                b_row.addWidget(b)
            b_row.addStretch()
            info_col.addLayout(b_row)

        root.addLayout(info_col, 1)

        # Ações rápidas à direita
        actions_col = QVBoxLayout()
        actions_col.setSpacing(6)
        actions_col.setAlignment(Qt.AlignVCenter)
        if on_edit is not None:
            btn_edit = QPushButton("Editar")
            btn_edit.setObjectName("cardEditBtn")
            btn_edit.setCursor(Qt.PointingHandCursor)
            btn_edit.clicked.connect(on_edit)
            actions_col.addWidget(btn_edit)
        if on_delete is not None:
            btn_del = QPushButton("Excluir")
            btn_del.setObjectName("cardDeleteBtn")
            btn_del.setCursor(Qt.PointingHandCursor)
            btn_del.clicked.connect(on_delete)
            actions_col.addWidget(btn_del)
        root.addLayout(actions_col)

    def mouseDoubleClickEvent(self, event) -> None:
        if self._on_edit is not None and event.button() == Qt.LeftButton:
            self._on_edit()
        super().mouseDoubleClickEvent(event)


# =====================================================================
# Helpers de Layout para Telas de Lista e Formulários Full-Page
# =====================================================================

def make_scroll_area(widget: QWidget) -> QScrollArea:
    widget.setObjectName("scrollContent")
    scroll = QScrollArea()
    scroll.setWidgetResizable(True)
    scroll.setFrameShape(QFrame.NoFrame)
    scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
    scroll.setWidget(widget)
    return scroll


def field_block(label_text: str, widget: QWidget) -> QWidget:
    """Agrupa rótulo acima do campo (estilo Foto 2)."""
    box = QWidget()
    v = QVBoxLayout(box)
    v.setContentsMargins(0, 0, 0, 0)
    v.setSpacing(5)
    lbl = QLabel(label_text)
    lbl.setObjectName("fieldCaption")
    v.addWidget(lbl)
    v.addWidget(widget)
    return box


def make_form_section(titulo: str) -> Tuple[QFrame, QVBoxLayout]:
    """Cria um card arredondado de seção de formulário com título em negrito."""
    frame = QFrame()
    frame.setObjectName("formSection")
    layout = QVBoxLayout(frame)
    layout.setContentsMargins(20, 18, 20, 18)
    layout.setSpacing(12)
    h = QLabel(titulo)
    h.setObjectName("sectionHeading")
    layout.addWidget(h)
    return frame, layout


def formatar_data_br(dt: Any) -> str:
    if isinstance(dt, datetime.datetime):
        return dt.strftime("%d/%m/%Y %H:%M")
    if isinstance(dt, datetime.date):
        return dt.strftime("%d/%m/%Y")
    return "—"


def formatar_reais(valor: Any) -> str:
    if valor is None:
        return "R$ 0,00"
    try:
        return f"R$ {float(valor):,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")
    except (ValueError, TypeError):
        return f"R$ {valor}"


# =====================================================================
# Campos Especializados (Data opcional, Data/Hora, Sexo Radio, Arquivo BYTEA)
# =====================================================================

class OptionalDateInput(QWidget):
    def __init__(self, initial: Any = None, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        h = QHBoxLayout(self)
        h.setContentsMargins(0, 0, 0, 0)
        h.setSpacing(8)
        self.chk = QCheckBox("Informar")
        self.edit = QDateEdit()
        self.edit.setCalendarPopup(True)
        self.edit.setDisplayFormat("dd/MM/yyyy")

        if isinstance(initial, (datetime.date, datetime.datetime)):
            self.edit.setDate(QDate(initial.year, initial.month, initial.day))
            self.chk.setChecked(True)
            self.edit.setEnabled(True)
        else:
            self.edit.setDate(QDate.currentDate())
            self.chk.setChecked(False)
            self.edit.setEnabled(False)

        self.chk.toggled.connect(self.edit.setEnabled)
        h.addWidget(self.chk)
        h.addWidget(self.edit, 1)

    def get_value(self) -> Optional[datetime.date]:
        if not self.chk.isChecked():
            return None
        d = self.edit.date()
        return datetime.date(d.year(), d.month(), d.day())


class DateTimeInput(QWidget):
    def __init__(
        self,
        initial: Any = None,
        optional: bool = False,
        parent: Optional[QWidget] = None,
    ) -> None:
        super().__init__(parent)
        h = QHBoxLayout(self)
        h.setContentsMargins(0, 0, 0, 0)
        h.setSpacing(8)
        self.chk: Optional[QCheckBox] = None
        if optional:
            self.chk = QCheckBox("Informar")
            h.addWidget(self.chk)

        self.edit = QDateTimeEdit()
        self.edit.setCalendarPopup(True)
        self.edit.setDisplayFormat("dd/MM/yyyy HH:mm")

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
            has_val = not optional

        if self.chk is not None:
            self.chk.setChecked(has_val)
            self.edit.setEnabled(has_val)
            self.chk.toggled.connect(self.edit.setEnabled)

        h.addWidget(self.edit, 1)

    def get_value(self) -> Optional[datetime.datetime]:
        if self.chk is not None and not self.chk.isChecked():
            return None
        dt = self.edit.dateTime()
        d, t = dt.date(), dt.time()
        return datetime.datetime(d.year(), d.month(), d.day(), t.hour(), t.minute(), 0)


class SexoRadioInput(QWidget):
    """Radio buttons Feminino / Masculino (como na Foto 2)."""

    def __init__(self, initial: Optional[str] = None, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        h = QHBoxLayout(self)
        h.setContentsMargins(0, 4, 0, 4)
        h.setSpacing(18)

        self.group = QButtonGroup(self)
        self.rb_f = QRadioButton("Feminino")
        self.rb_m = QRadioButton("Masculino")
        self.rb_none = QRadioButton("Não informado")
        self.group.addButton(self.rb_f)
        self.group.addButton(self.rb_m)
        self.group.addButton(self.rb_none)

        val = (initial or "").strip().upper()
        if val == "F":
            self.rb_f.setChecked(True)
        elif val == "M":
            self.rb_m.setChecked(True)
        else:
            self.rb_none.setChecked(True)

        h.addWidget(self.rb_f)
        h.addWidget(self.rb_m)
        h.addWidget(self.rb_none)
        h.addStretch()

    def get_value(self) -> Optional[str]:
        if self.rb_f.isChecked():
            return "F"
        if self.rb_m.isChecked():
            return "M"
        return None


class BinaryFileInput(QWidget):
    """Seletor de arquivo BYTEA com opção de preservar arquivo já salvo no banco."""

    def __init__(
        self,
        existing_size: int = 0,
        fetch_existing: Optional[Callable[[], Optional[bytes]]] = None,
        parent: Optional[QWidget] = None,
    ) -> None:
        super().__init__(parent)
        self._data: Optional[bytes] = None
        self._existing_size = existing_size
        self._fetch_existing = fetch_existing
        self.modified = False

        h = QHBoxLayout(self)
        h.setContentsMargins(0, 0, 0, 0)
        h.setSpacing(8)

        self.info_lbl = QLabel()
        self.info_lbl.setObjectName("muted")

        self.pick_btn = QPushButton("Selecionar arquivo...")
        self.pick_btn.clicked.connect(self._pick)

        self.export_btn = QPushButton("Baixar")
        self.export_btn.clicked.connect(self._export)

        self.clear_btn = QPushButton("Remover")
        self.clear_btn.clicked.connect(self._clear)

        h.addWidget(self.info_lbl, 1)
        h.addWidget(self.pick_btn)
        h.addWidget(self.export_btn)
        h.addWidget(self.clear_btn)
        self._refresh()

    def _refresh(self) -> None:
        size = len(self._data) if self._data is not None else (0 if self.modified else self._existing_size)
        if size > 0:
            kb = size / 1024.0
            self.info_lbl.setText(f"Arquivo anexado ({kb:.1f} KB)" if kb >= 1 else f"Arquivo anexado ({size} B)")
            self.export_btn.setEnabled(True)
            self.clear_btn.setEnabled(True)
        else:
            self.info_lbl.setText("Nenhum arquivo anexado")
            self.export_btn.setEnabled(False)
            self.clear_btn.setEnabled(False)

    def _pick(self) -> None:
        path, _ = QFileDialog.getOpenFileName(self, "Selecionar arquivo", "", "Todos os arquivos (*)")
        if path:
            try:
                with open(path, "rb") as f:
                    self._data = f.read()
                self.modified = True
                self._refresh()
            except OSError as exc:
                QMessageBox.warning(self, "Erro", str(exc))

    def _export(self) -> None:
        raw = self._data
        if raw is None and not self.modified and self._fetch_existing is not None:
            raw = self._fetch_existing()
        if not raw:
            return
        path, _ = QFileDialog.getSaveFileName(self, "Salvar arquivo", "anexo.bin", "Todos os arquivos (*)")
        if path:
            try:
                with open(path, "wb") as f:
                    f.write(raw)
                QMessageBox.information(self, "Salvo", f"Arquivo salvo em:\n{path}")
            except OSError as exc:
                QMessageBox.warning(self, "Erro", str(exc))

    def _clear(self) -> None:
        self._data = None
        self.modified = True
        self._refresh()

    def get_data(self) -> Optional[bytes]:
        return self._data


# =====================================================================
# Seção Reutilizável de Dados Pessoais (Pessoa) — estilo Foto 2
# =====================================================================

class PessoaSectionCard(QFrame):
    """Seção 'Dados pessoais' compartilhada entre Criança, Voluntário e Membro Familiar."""

    def __init__(
        self,
        initial: Optional[Dict[str, Any]] = None,
        editando: bool = False,
        parent: Optional[QWidget] = None,
    ) -> None:
        super().__init__(parent)
        self.setObjectName("formSection")
        d = initial or {}

        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 18, 20, 18)
        layout.setSpacing(12)

        h = QLabel("Dados pessoais")
        h.setObjectName("sectionHeading")
        layout.addWidget(h)

        grid = QGridLayout()
        grid.setHorizontalSpacing(14)
        grid.setVerticalSpacing(12)

        self.nome_edit = QLineEdit(str(d.get("nome") or ""))
        self.nome_edit.setPlaceholderText("Digite o nome completo")

        self.cpf_edit = QLineEdit(str(d.get("cpf") or ""))
        self.cpf_edit.setPlaceholderText("Digite o CPF")
        if editando:
            self.cpf_edit.setEnabled(False)

        self.nasc_input = OptionalDateInput(d.get("data_nascimento"))
        self.sexo_input = SexoRadioInput(d.get("sexo"))

        self.rua_edit = QLineEdit(str(d.get("rua") or ""))
        self.rua_edit.setPlaceholderText("Rua / Avenida")

        self.numero_edit = QLineEdit("" if d.get("numero") is None else str(d.get("numero")))
        self.numero_edit.setPlaceholderText("Nº")

        self.bairro_edit = QLineEdit(str(d.get("bairro") or ""))
        self.bairro_edit.setPlaceholderText("Bairro")

        self.cidade_edit = QLineEdit(str(d.get("cidade") or ""))
        self.cidade_edit.setPlaceholderText("Cidade")

        self.estado_edit = QLineEdit(str(d.get("estado") or ""))
        self.estado_edit.setPlaceholderText("UF (ex: SP)")

        self.cep_edit = QLineEdit(str(d.get("cep") or ""))
        self.cep_edit.setPlaceholderText("CEP")

        grid.addWidget(field_block("Nome completo *", self.nome_edit), 0, 0, 1, 2)
        grid.addWidget(field_block("CPF *", self.cpf_edit), 0, 2)
        grid.addWidget(field_block("Data de nascimento", self.nasc_input), 1, 0)
        grid.addWidget(field_block("Sexo", self.sexo_input), 1, 1, 1, 2)

        grid.addWidget(field_block("Rua", self.rua_edit), 2, 0, 1, 2)
        grid.addWidget(field_block("Número", self.numero_edit), 2, 2)
        grid.addWidget(field_block("Bairro", self.bairro_edit), 3, 0)
        grid.addWidget(field_block("Cidade", self.cidade_edit), 3, 1)
        grid.addWidget(field_block("Estado (UF)", self.estado_edit), 3, 2)
        grid.addWidget(field_block("CEP", self.cep_edit), 4, 0)

        layout.addLayout(grid)

    def collect(self) -> Dict[str, Any]:
        cpf = self.cpf_edit.text().strip()
        nome = self.nome_edit.text().strip()
        if not nome:
            raise ValueError("Informe o Nome completo.")
        if not cpf:
            raise ValueError("Informe o CPF.")

        num_txt = self.numero_edit.text().strip()
        numero = None
        if num_txt:
            try:
                numero = int(num_txt)
            except ValueError as exc:
                raise ValueError("O campo 'Número' do endereço deve ser um número inteiro.") from exc

        return {
            "cpf": cpf,
            "nome": nome,
            "data_nascimento": self.nasc_input.get_value(),
            "sexo": self.sexo_input.get_value(),
            "rua": self.rua_edit.text().strip() or None,
            "numero": numero,
            "bairro": self.bairro_edit.text().strip() or None,
            "cidade": self.cidade_edit.text().strip() or None,
            "estado": self.estado_edit.text().strip() or None,
            "cep": self.cep_edit.text().strip() or None,
        }


# =====================================================================
# Classe Base para Páginas de Lista + Formulário Full-Page
# =====================================================================

class BaseSectionPage(QWidget):
    """Base para páginas do sistema com suporte a aviso de pré-requisitos e navegação."""

    navigate_to = pyqtSignal(str)
    status_message = pyqtSignal(str)

    def refresh_data(self) -> None:
        pass
