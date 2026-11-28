"""Página de Repasses com validação de saldo disponível (Base + Doações - Repasses)."""

from __future__ import annotations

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

from database import criancas as repo_cri
from database import formatar_erro_pg
from database import produtos as repo_prod
from database import repasses as repo_rep
from ui.widgets import (
    BaseSectionPage,
    DateTimeInput,
    EntityCard,
    field_block,
    formatar_data_br,
    make_form_section,
    make_scroll_area,
)


class RepassesPage(BaseSectionPage):
    def __init__(self, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self._items: List[Dict[str, Any]] = []
        self._criancas: List[Dict[str, Any]] = []
        self._produtos_saldo: List[Dict[str, Any]] = []
        self._saldo_map: Dict[int, Dict[str, Any]] = {}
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
        title = QLabel("Repasses")
        title.setObjectName("pageTitle")
        self.count_lbl = QLabel("Total: 0")
        self.count_lbl.setObjectName("countLabel")

        btn_refresh = QPushButton("↻")
        btn_refresh.setFixedSize(36, 36)
        btn_refresh.clicked.connect(self.refresh_data)

        btn_add = QPushButton("+ Novo Repasse")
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

        self.search_edit = QLineEdit()
        self.search_edit.setPlaceholderText("Buscar repasse por nome da criança ou frente...")
        self.search_edit.setClearButtonEnabled(True)
        self.search_edit.textChanged.connect(self._render_cards)
        lay.addWidget(self.search_edit)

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
        wrap.setMaximumWidth(860)
        wrap.setMinimumWidth(640)
        v = QVBoxLayout(wrap)
        v.setContentsMargins(0, 0, 0, 0)
        v.setSpacing(16)

        back_btn = QPushButton("← Voltar para Repasses")
        back_btn.setObjectName("ghostBlueBtn")
        back_btn.clicked.connect(self.leave_form)

        self.form_title = QLabel("Novo Repasse")
        self.form_title.setObjectName("pageTitle")
        v.addWidget(back_btn, 0, Qt.AlignLeft)
        v.addWidget(self.form_title)

        sec1, s1_lay = make_form_section("Dados do repasse")
        g = QGridLayout()
        g.setHorizontalSpacing(14)
        self.data_input = DateTimeInput(optional=False)
        self.crianca_combo = QComboBox()
        g.addWidget(field_block("Data e hora *", self.data_input), 0, 0)
        g.addWidget(field_block("Criança destinatária *", self.crianca_combo), 0, 1)
        s1_lay.addLayout(g)
        v.addWidget(sec1)

        sec2, s2_lay = make_form_section("Produtos repassados (obrigatório pelo menos 1)")
        ph = QHBoxLayout()
        p_info = QLabel("A quantidade deve ser menor ou igual ao saldo disponível (Base + Doações - Repasses).")
        p_info.setObjectName("muted")
        p_info.setWordWrap(True)
        btn_add_p = QPushButton("+ Adicionar Produto")
        btn_add_p.setObjectName("primaryBtn")
        btn_add_p.clicked.connect(lambda: self._add_prod_row())
        ph.addWidget(p_info, 1)
        ph.addWidget(btn_add_p)
        s2_lay.addLayout(ph)

        self.prod_list_layout = QVBoxLayout()
        self.prod_list_layout.setSpacing(8)
        s2_lay.addLayout(self.prod_list_layout)
        v.addWidget(sec2)

        btns = QHBoxLayout()
        btns.addStretch()
        c_btn = QPushButton("Cancelar")
        c_btn.clicked.connect(self.leave_form)
        s_btn = QPushButton("Salvar Repasse")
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
            self._items = repo_rep.listar_repasses()
            self._criancas = repo_cri.listar_criancas()
            self._produtos_saldo = repo_prod.listar_produtos_com_saldo()
        except Exception as exc:
            QMessageBox.critical(self, "Erro ao carregar Repasses", formatar_erro_pg(exc))
            return
        self._render_cards()

    def _render_cards(self) -> None:
        while self.cards_grid.count():
            it = self.cards_grid.takeAt(0)
            if it.widget():
                it.widget().deleteLater()

        q = self.search_edit.text().strip().lower()
        filtrados = [
            r
            for r in self._items
            if not q
            or q in str(r.get("nome_crianca") or "").lower()
            or q in str(r.get("nome_frente") or "").lower()
        ]
        self.count_lbl.setText(f"Total: {len(filtrados)}")

        if not filtrados:
            lbl = QLabel("Nenhum repasse registrado.")
            lbl.setObjectName("muted")
            lbl.setAlignment(Qt.AlignCenter)
            self.cards_grid.addWidget(lbl, 0, 0, 1, 2)
            return

        for idx, r in enumerate(filtrados):
            badges = [
                (f"{r.get('qtd_itens', 0)} produto(s)", "pillBadge"),
                (f"{r.get('total_unidades', 0)} unidade(s)", "pillGreen"),
            ]
            card = EntityCard(
                titulo=r.get("nome_crianca") or f"CPF {r.get('cpf_pessoa')}",
                subtitulo=f"📅 {formatar_data_br(r.get('data'))} · Frente: {r.get('nome_frente') or '—'}",
                detalhes=f"Repasse #{r['id']}",
                icone_emoji="📦",
                badges=badges,
                on_edit=lambda _=False, it=r: self._open_form(it),
                on_delete=lambda _=False, it=r: self._delete(it),
            )
            self.cards_grid.addWidget(card, idx // 2, idx % 2)

    def _on_add_clicked(self) -> None:
        if not self._criancas:
            QMessageBox.warning(self, "Pré-requisito", "Cadastre pelo menos 1 Criança antes de registrar repasses.")
            self.navigate_to.emit("criancas")
            return
        if not self._produtos_saldo:
            QMessageBox.warning(self, "Pré-requisito", "Cadastre pelo menos 1 Produto antes de registrar repasses.")
            self.navigate_to.emit("produtos")
            return
        self._open_form(None)

    def _clear_prod_rows(self) -> None:
        for card, _, _, _ in self._prod_rows:
            card.setParent(None)
            card.deleteLater()
        self._prod_rows = []

    def _update_badge(self, combo: QComboBox, badge: QLabel) -> None:
        pid = combo.currentData()
        if pid is None or int(pid) not in self._saldo_map:
            badge.setText("Disp: —")
            badge.setObjectName("pillBadge")
        else:
            info = self._saldo_map[int(pid)]
            disp = int(info["saldo_disponivel"])
            badge.setText(f"Disp: {disp}")
            badge.setObjectName("pillGreen" if disp > 0 else "pillRed")
            badge.setToolTip(
                f"Base: {info['qtd_estoque']} + Doações: {info['total_doado']} - Repasses: {info['total_repassado']} = {disp}"
            )
        badge.style().unpolish(badge)
        badge.style().polish(badge)

    def _add_prod_row(self, id_prod: Any = None, qtd: int = 1) -> None:
        card = QFrame()
        card.setObjectName("inlineRowCard")
        h = QHBoxLayout(card)
        h.setContentsMargins(12, 8, 12, 8)
        h.setSpacing(8)

        combo = QComboBox()
        combo.addItem("Selecione o produto *", None)
        for p in self._produtos_saldo:
            combo.addItem(f"{p['descricao']}  (Disp: {p['saldo_disponivel']})", p["id"])
        if id_prod is not None:
            idx = combo.findData(id_prod)
            if idx >= 0:
                combo.setCurrentIndex(idx)

        badge = QLabel("Disp: —")
        badge.setObjectName("pillBadge")
        badge.setMinimumWidth(78)
        badge.setAlignment(Qt.AlignCenter)
        combo.currentIndexChanged.connect(lambda _=0, c=combo, b=badge: self._update_badge(c, b))
        self._update_badge(combo, badge)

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
        h.addWidget(badge)
        h.addWidget(q_lbl)
        h.addWidget(spin)
        h.addWidget(btn_rem)

        self._prod_rows.append((card, combo, badge, spin))
        self.prod_list_layout.addWidget(card)

    def _remove_prod_row(self, card: QFrame) -> None:
        self._prod_rows = [r for r in self._prod_rows if r[0] is not card]
        card.setParent(None)
        card.deleteLater()

    def _open_form(self, item: Optional[Dict[str, Any]]) -> None:
        self._editing_id = int(item["id"]) if item else None
        self.form_title.setText("Editar Repasse" if item else "Novo Repasse")
        self._clear_prod_rows()

        # Recarrega saldos atualizados (excluindo o próprio repasse na edição)
        try:
            self._produtos_saldo = repo_prod.listar_produtos_com_saldo(
                exclude_repasse_id=self._editing_id
            )
            self._saldo_map = {int(p["id"]): p for p in self._produtos_saldo}
        except Exception as exc:
            QMessageBox.critical(self, "Erro ao consultar saldos", formatar_erro_pg(exc))
            return

        self.crianca_combo.clear()
        self.crianca_combo.addItem("Selecione a criança...", None)
        for c in self._criancas:
            self.crianca_combo.addItem(f"{c['nome']} ({c['cpf']})", c["cpf"])

        if item:
            if item.get("data"):
                self.data_input.edit.setDateTime(
                    self.data_input.edit.dateTime().fromSecsSinceEpoch(int(item["data"].timestamp()))
                )
            ci = self.crianca_combo.findData(item.get("cpf_pessoa"))
            if ci >= 0:
                self.crianca_combo.setCurrentIndex(ci)
            itens = repo_rep.listar_itens_repasse(int(item["id"]))
            if itens:
                for it in itens:
                    self._add_prod_row(it["id_produto"], int(it["qtd"]))
            else:
                self._add_prod_row()
        else:
            self._add_prod_row()

        self.stack.setCurrentIndex(1)

    def _save(self) -> None:
        cpf = self.crianca_combo.currentData()
        if not cpf:
            QMessageBox.warning(self, "Validação", "Selecione a Criança destinatária.")
            return
        if not self._prod_rows:
            QMessageBox.warning(self, "Validação", "Adicione pelo menos 1 produto ao repasse.")
            return

        itens: List[Dict[str, Any]] = []
        vistos = set()
        for idx, (_, combo, _b, spin) in enumerate(self._prod_rows, start=1):
            pid = combo.currentData()
            if pid is None:
                QMessageBox.warning(self, "Validação", f"Produto #{idx}: selecione um produto.")
                return
            pid = int(pid)
            if pid in vistos:
                QMessageBox.warning(self, "Validação", f"Produto #{idx}: produto duplicado.")
                return
            qtd = int(spin.value())
            info = self._saldo_map.get(pid)
            if info and qtd > int(info["saldo_disponivel"]):
                QMessageBox.warning(
                    self,
                    "Saldo insuficiente",
                    f"Produto '{info['descricao']}':\n"
                    f"Solicitado: {qtd} · Disponível: {max(0, info['saldo_disponivel'])}\n"
                    f"(Base: {info['qtd_estoque']} + Doações: {info['total_doado']} - Repasses: {info['total_repassado']})",
                )
                return
            vistos.add(pid)
            itens.append({"id_produto": pid, "qtd": qtd})

        try:
            repo_rep.salvar_repasse(
                {"data": self.data_input.get_value(), "cpf_pessoa": cpf},
                itens,
                id_repasse=self._editing_id,
            )
            self.status_message.emit("Repasse salvo com sucesso.")
            self.leave_form()
            self.refresh_data()
        except Exception as exc:
            QMessageBox.critical(self, "Erro ao salvar Repasse", formatar_erro_pg(exc))

    def _delete(self, item: Dict[str, Any]) -> None:
        if (
            QMessageBox.question(
                self, "Excluir Repasse", f"Excluir Repasse #{item['id']}?", QMessageBox.Yes | QMessageBox.No
            )
            != QMessageBox.Yes
        ):
            return
        try:
            repo_rep.excluir_repasse(int(item["id"]))
            self.status_message.emit(f"Repasse #{item['id']} excluído.")
            self.refresh_data()
        except Exception as exc:
            QMessageBox.critical(self, "Erro ao excluir", formatar_erro_pg(exc))
