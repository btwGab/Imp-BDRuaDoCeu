"""Página de Doações (Dinheiro ou Produto com composição dinâmica)."""

from __future__ import annotations

from decimal import Decimal, InvalidOperation
from typing import Any, Dict, List, Optional

from PyQt5.QtCore import Qt
from PyQt5.QtWidgets import (
    QComboBox,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QSpinBox,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from database import db, formatar_erro_pg
from database import doacoes as repo_doacoes
from database import frentes as repo_frentes
from database import produtos as repo_prod
from ui.widgets import (
    BaseSectionPage,
    DateTimeInput,
    EntityCard,
    field_block,
    formatar_data_br,
    formatar_reais,
    make_form_section,
    make_scroll_area,
)


class DoacoesPage(BaseSectionPage):
    def __init__(self, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self._items: List[Dict[str, Any]] = []
        self._frentes: List[Dict[str, Any]] = []
        self._produtos: List[Dict[str, Any]] = []
        self._editing_id: Optional[int] = None
        self._prod_rows: List[tuple] = []

        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        self.stack = QStackedWidget()
        root.addWidget(self.stack)

        self._build_list_page()
        self._build_form_page()

    def is_in_form(self) -> bool:
        return self.stack.currentIndex() == 1

    def leave_form(self) -> None:
        self.stack.setCurrentIndex(0)

    def _build_list_page(self) -> None:
        page = QWidget()
        lay = QVBoxLayout(page)
        lay.setContentsMargins(32, 24, 32, 20)
        lay.setSpacing(14)

        head = QHBoxLayout()
        title = QLabel("Doações")
        title.setObjectName("pageTitle")
        self.count_lbl = QLabel("Total: 0")
        self.count_lbl.setObjectName("countLabel")

        btn_refresh = QPushButton("↻")
        btn_refresh.setFixedSize(36, 36)
        btn_refresh.clicked.connect(self.refresh_data)

        btn_add = QPushButton("+ Nova Doação")
        btn_add.setObjectName("fabBtn")
        btn_add.setCursor(Qt.PointingHandCursor)
        btn_add.clicked.connect(self._on_add_clicked)

        head.addWidget(title)
        head.addSpacing(10)
        head.addWidget(self.count_lbl)
        head.addStretch()
        head.addWidget(btn_refresh)
        head.addWidget(btn_add)
        lay.addLayout(head)

        filters = QHBoxLayout()
        filters.setSpacing(10)
        self.tipo_filter = QComboBox()
        self.tipo_filter.addItem("Todos os tipos", None)
        self.tipo_filter.addItem("Dinheiro", "Dinheiro")
        self.tipo_filter.addItem("Produto", "Produto")
        self.tipo_filter.currentIndexChanged.connect(self._render_cards)

        self.frente_filter = QComboBox()
        self.frente_filter.currentIndexChanged.connect(self._render_cards)

        filters.addWidget(self.tipo_filter, 1)
        filters.addWidget(self.frente_filter, 1)
        filters.addStretch(1)
        lay.addLayout(filters)

        self.cards_container = QWidget()
        self.cards_grid = QGridLayout(self.cards_container)
        self.cards_grid.setContentsMargins(0, 4, 4, 16)
        self.cards_grid.setHorizontalSpacing(14)
        self.cards_grid.setVerticalSpacing(14)
        self.cards_grid.setColumnStretch(0, 1)
        self.cards_grid.setColumnStretch(1, 1)
        self.cards_grid.setAlignment(Qt.AlignTop)
        lay.addWidget(make_scroll_area(self.cards_container), 1)

        self.stack.addWidget(page)

    def _build_form_page(self) -> None:
        page = QWidget()
        outer = QVBoxLayout(page)
        outer.setContentsMargins(0, 0, 0, 0)

        inner = QWidget()
        cv = QVBoxLayout(inner)
        cv.setContentsMargins(32, 24, 32, 32)
        cv.setAlignment(Qt.AlignTop | Qt.AlignHCenter)

        wrap = QWidget()
        wrap.setMaximumWidth(840)
        wrap.setMinimumWidth(640)
        v = QVBoxLayout(wrap)
        v.setContentsMargins(0, 0, 0, 0)
        v.setSpacing(16)

        back_btn = QPushButton("← Voltar para Doações")
        back_btn.setObjectName("ghostBlueBtn")
        back_btn.clicked.connect(self.leave_form)

        self.form_title = QLabel("Nova Doação")
        self.form_title.setObjectName("pageTitle")
        v.addWidget(back_btn, 0, Qt.AlignLeft)
        v.addWidget(self.form_title)

        # Seção 1: Dados gerais da Doação
        sec1, s1_lay = make_form_section("Dados da doação")
        g = QGridLayout()
        g.setHorizontalSpacing(14)
        g.setVerticalSpacing(12)

        self.data_input = DateTimeInput(optional=False)
        self.frente_combo = QComboBox()
        self.tipo_combo = QComboBox()
        self.tipo_combo.currentIndexChanged.connect(self._on_tipo_changed)

        g.addWidget(field_block("Data e hora *", self.data_input), 0, 0)
        g.addWidget(field_block("Frente *", self.frente_combo), 0, 1)
        g.addWidget(field_block("Tipo de doação *", self.tipo_combo), 1, 0, 1, 2)
        s1_lay.addLayout(g)
        v.addWidget(sec1)

        # Seção 2 dinâmica: Dinheiro OU Produtos
        self.detail_stack = QStackedWidget()

        # Página 0: DoacaoDinheiro
        sec_din, sd_lay = make_form_section("Doação em Dinheiro")
        self.valor_edit = QLineEdit()
        self.valor_edit.setPlaceholderText("Valor doado em R$ (ex: 250,00)")
        sd_lay.addWidget(field_block("Valor (R$) *", self.valor_edit))
        self.detail_stack.addWidget(sec_din)

        # Página 1: DoacaoProduto + ComposicaoDoacaoProduto
        sec_prod, sp_lay = make_form_section("Produtos Doados (obrigatório pelo menos 1)")
        ph = QHBoxLayout()
        p_info = QLabel("Adicione os produtos e a quantidade doada de cada um.")
        p_info.setObjectName("muted")
        btn_add_p = QPushButton("+ Adicionar Produto")
        btn_add_p.setObjectName("primaryBtn")
        btn_add_p.clicked.connect(lambda: self._add_prod_row())
        ph.addWidget(p_info, 1)
        ph.addWidget(btn_add_p)
        sp_lay.addLayout(ph)

        self.prod_list_layout = QVBoxLayout()
        self.prod_list_layout.setSpacing(8)
        sp_lay.addLayout(self.prod_list_layout)
        self.detail_stack.addWidget(sec_prod)

        v.addWidget(self.detail_stack)

        btns = QHBoxLayout()
        btns.addStretch()
        c_btn = QPushButton("Cancelar")
        c_btn.clicked.connect(self.leave_form)
        s_btn = QPushButton("Salvar Doação")
        s_btn.setObjectName("primaryBtn")
        s_btn.clicked.connect(self._save)
        btns.addWidget(c_btn)
        btns.addWidget(s_btn)
        v.addLayout(btns)

        cv.addWidget(wrap)
        outer.addWidget(make_scroll_area(inner))
        self.stack.addWidget(page)

    def refresh_data(self) -> None:
        try:
            self._items = repo_doacoes.listar_doacoes()
            self._frentes = repo_frentes.listar_frentes()
            self._produtos = repo_prod.listar_produtos_com_saldo()
        except Exception as exc:
            QMessageBox.critical(self, "Erro ao carregar Doações", formatar_erro_pg(exc))
            return

        self.frente_filter.blockSignals(True)
        self.frente_filter.clear()
        self.frente_filter.addItem("Todas as frentes", None)
        for f in self._frentes:
            self.frente_filter.addItem(f["nome"], f["id"])
        self.frente_filter.blockSignals(False)

        self._render_cards()

    def _render_cards(self) -> None:
        while self.cards_grid.count():
            it = self.cards_grid.takeAt(0)
            if it.widget():
                it.widget().deleteLater()

        t_sel = self.tipo_filter.currentData()
        f_sel = self.frente_filter.currentData()
        filtrados = [
            d
            for d in self._items
            if (t_sel is None or d.get("tipo_doacao") == t_sel)
            and (f_sel is None or d.get("id_frente") == f_sel)
        ]
        self.count_lbl.setText(f"Total: {len(filtrados)}")

        if not filtrados:
            lbl = QLabel("Nenhuma doação encontrada.")
            lbl.setObjectName("muted")
            lbl.setAlignment(Qt.AlignCenter)
            self.cards_grid.addWidget(lbl, 0, 0, 1, 2)
            return

        for idx, d in enumerate(filtrados):
            is_din = str(d.get("tipo_doacao", "")).lower() == "dinheiro"
            if is_din:
                titulo = f"Doação em Dinheiro — {formatar_reais(d.get('valor_dinheiro'))}"
                badges = [("Dinheiro", "pillGreen")]
                emoji = "💵"
            else:
                titulo = f"Doação de Produtos ({d.get('qtd_itens', 0)} item(ns))"
                badges = [("Produto", "pillBadge"), (f"{d.get('total_unidades', 0)} un.", "pillAmber")]
                emoji = "🎁"

            card = EntityCard(
                titulo=titulo,
                subtitulo=f"📅 {formatar_data_br(d.get('data'))} · Frente: {d.get('nome_frente') or '—'}",
                detalhes=f"Doação #{d['id']}",
                icone_emoji=emoji,
                badges=badges,
                on_edit=lambda _=False, it=d: self._open_form(it),
                on_delete=lambda _=False, it=d: self._delete(it),
            )
            self.cards_grid.addWidget(card, idx // 2, idx % 2)

    def _on_add_clicked(self) -> None:
        if not self._frentes:
            QMessageBox.warning(self, "Pré-requisito", "Cadastre pelo menos 1 Frente antes de registrar doações.")
            self.navigate_to.emit("frentes")
            return
        self._open_form(None)

    def _on_tipo_changed(self) -> None:
        tipo = str(self.tipo_combo.currentData() or "").lower()
        self.detail_stack.setCurrentIndex(1 if tipo == "produto" else 0)

    def _clear_prod_rows(self) -> None:
        for card, _, _ in self._prod_rows:
            card.setParent(None)
            card.deleteLater()
        self._prod_rows = []

    def _add_prod_row(self, id_prod: Any = None, qtd: int = 1) -> None:
        card = QFrame()
        card.setObjectName("inlineRowCard")
        h = QHBoxLayout(card)
        h.setContentsMargins(12, 8, 12, 8)
        h.setSpacing(8)

        combo = QComboBox()
        combo.addItem("Selecione o produto *", None)
        for p in self._produtos:
            combo.addItem(f"{p['descricao']} ({p['tipo_produto']})", p["id"])
        if id_prod is not None:
            idx = combo.findData(id_prod)
            if idx >= 0:
                combo.setCurrentIndex(idx)

        q_lbl = QLabel("Qtd:")
        q_lbl.setObjectName("muted")
        spin = QSpinBox()
        spin.setRange(1, 1_000_000)
        spin.setValue(max(1, int(qtd)))
        spin.setMinimumWidth(88)

        btn_rem = QPushButton("✕")
        btn_rem.setObjectName("smallDangerBtn")
        btn_rem.setFixedWidth(34)
        btn_rem.clicked.connect(lambda: self._remove_prod_row(card))

        h.addWidget(combo, 1)
        h.addWidget(q_lbl)
        h.addWidget(spin)
        h.addWidget(btn_rem)

        self._prod_rows.append((card, combo, spin))
        self.prod_list_layout.addWidget(card)

    def _remove_prod_row(self, card: QFrame) -> None:
        self._prod_rows = [r for r in self._prod_rows if r[0] is not card]
        card.setParent(None)
        card.deleteLater()

    def _open_form(self, item: Optional[Dict[str, Any]]) -> None:
        self._editing_id = int(item["id"]) if item else None
        self.form_title.setText("Editar Doação" if item else "Nova Doação")
        self._clear_prod_rows()

        self.frente_combo.clear()
        self.frente_combo.addItem("Selecione a frente...", None)
        for f in self._frentes:
            self.frente_combo.addItem(f["nome"], f["id"])

        self.tipo_combo.blockSignals(True)
        self.tipo_combo.clear()
        for t in db.valores_enum("tipo_doacao_enum"):
            self.tipo_combo.addItem(t, t)
        self.tipo_combo.blockSignals(False)

        if item:
            if item.get("data"):
                self.data_input.edit.setDateTime(
                    self.data_input.edit.dateTime().fromSecsSinceEpoch(int(item["data"].timestamp()))
                )
            fi = self.frente_combo.findData(item.get("id_frente"))
            if fi >= 0:
                self.frente_combo.setCurrentIndex(fi)
            ti = self.tipo_combo.findData(item.get("tipo_doacao"))
            if ti >= 0:
                self.tipo_combo.setCurrentIndex(ti)
            self.valor_edit.setText("" if item.get("valor_dinheiro") is None else str(item["valor_dinheiro"]))

            itens = repo_doacoes.listar_itens_doacao(int(item["id"]))
            if itens:
                for it in itens:
                    self._add_prod_row(it["id_produto"], int(it["qtd"]))
            else:
                self._add_prod_row()
        else:
            self.valor_edit.clear()
            if len(self._frentes) == 1:
                self.frente_combo.setCurrentIndex(1)
            self._add_prod_row()

        self._on_tipo_changed()
        self.stack.setCurrentIndex(1)

    def _save(self) -> None:
        id_frente = self.frente_combo.currentData()
        if id_frente is None:
            QMessageBox.warning(self, "Validação", "Selecione a Frente (obrigatório).")
            return
        tipo = str(self.tipo_combo.currentData() or "Dinheiro")
        dados = {
            "data": self.data_input.get_value(),
            "tipo_doacao": tipo,
            "id_frente": id_frente,
        }

        valor_din = None
        itens_prod: List[Dict[str, Any]] = []

        if tipo.lower() == "dinheiro":
            raw = self.valor_edit.text().strip()
            if not raw:
                QMessageBox.warning(self, "Validação", "Informe o valor da doação em dinheiro.")
                return
            try:
                valor_din = Decimal(raw.replace(",", "."))
            except InvalidOperation:
                QMessageBox.warning(self, "Validação", "Valor numérico inválido.")
                return
            if valor_din <= 0:
                QMessageBox.warning(self, "Validação", "O valor deve ser maior que zero.")
                return
        else:
            if not self._prod_rows:
                QMessageBox.warning(self, "Validação", "Adicione pelo menos 1 produto.")
                return
            vistos = set()
            for idx, (_, combo, spin) in enumerate(self._prod_rows, start=1):
                pid = combo.currentData()
                if pid is None:
                    QMessageBox.warning(self, "Validação", f"Produto #{idx}: selecione um produto.")
                    return
                if pid in vistos:
                    QMessageBox.warning(self, "Validação", f"Produto #{idx}: produto duplicado.")
                    return
                vistos.add(pid)
                itens_prod.append({"id_produto": pid, "qtd": int(spin.value())})

        try:
            repo_doacoes.salvar_doacao(
                dados, valor_dinheiro=valor_din, itens_produto=itens_prod, id_doacao=self._editing_id
            )
            self.status_message.emit("Doação salva com sucesso.")
            self.leave_form()
            self.refresh_data()
        except Exception as exc:
            QMessageBox.critical(self, "Erro ao salvar Doação", formatar_erro_pg(exc))

    def _delete(self, item: Dict[str, Any]) -> None:
        if (
            QMessageBox.question(
                self, "Excluir Doação", f"Excluir Doação #{item['id']}?", QMessageBox.Yes | QMessageBox.No
            )
            != QMessageBox.Yes
        ):
            return
        try:
            repo_doacoes.excluir_doacao(int(item["id"]))
            self.status_message.emit(f"Doação #{item['id']} excluída.")
            self.refresh_data()
        except Exception as exc:
            QMessageBox.critical(self, "Erro ao excluir", formatar_erro_pg(exc))
