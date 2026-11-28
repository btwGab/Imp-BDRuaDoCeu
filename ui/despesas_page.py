"""Página de Despesas e Categorias de Despesa (cards + formulário full-page)."""

from __future__ import annotations

from decimal import Decimal, InvalidOperation
from typing import Any, Dict, List, Optional

from PyQt5.QtCore import Qt
from PyQt5.QtWidgets import (
    QComboBox,
    QGridLayout,
    QHBoxLayout,
    QInputDialog,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from database import despesas as repo_despesas
from database import eventos as repo_eventos
from database import formatar_erro_pg
from database import frentes as repo_frentes
from ui.widgets import (
    BaseSectionPage,
    BinaryFileInput,
    DateTimeInput,
    EntityCard,
    field_block,
    formatar_data_br,
    formatar_reais,
    make_form_section,
    make_scroll_area,
)


class DespesasPage(BaseSectionPage):
    def __init__(self, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self._active_tab = "despesas"
        self._despesas: List[Dict[str, Any]] = []
        self._categorias: List[Dict[str, Any]] = []
        self._frentes: List[Dict[str, Any]] = []
        self._eventos: List[Dict[str, Any]] = []
        self._editing_id: Optional[int] = None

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
        title = QLabel("Despesas")
        title.setObjectName("pageTitle")
        self.count_lbl = QLabel("Total: 0")
        self.count_lbl.setObjectName("countLabel")

        btn_refresh = QPushButton("↻")
        btn_refresh.setFixedSize(36, 36)
        btn_refresh.clicked.connect(self.refresh_data)

        self.add_btn = QPushButton("+ Nova Despesa")
        self.add_btn.setObjectName("fabBtn")
        self.add_btn.setCursor(Qt.PointingHandCursor)
        self.add_btn.clicked.connect(self._on_add_clicked)

        head.addWidget(title)
        head.addSpacing(10)
        head.addWidget(self.count_lbl)
        head.addStretch()
        head.addWidget(btn_refresh)
        head.addWidget(self.add_btn)
        lay.addLayout(head)

        # Sub-abas: Despesas | Categorias
        tabs_row = QHBoxLayout()
        tabs_row.setSpacing(8)
        self.tab_desp = QPushButton("Lançamentos de Despesas")
        self.tab_desp.setObjectName("subTabBtn")
        self.tab_desp.setCursor(Qt.PointingHandCursor)
        self.tab_desp.clicked.connect(lambda: self._switch_tab("despesas"))

        self.tab_cat = QPushButton("Categorias de Despesa")
        self.tab_cat.setObjectName("subTabBtn")
        self.tab_cat.setCursor(Qt.PointingHandCursor)
        self.tab_cat.clicked.connect(lambda: self._switch_tab("categorias"))

        tabs_row.addWidget(self.tab_desp)
        tabs_row.addWidget(self.tab_cat)
        tabs_row.addStretch()
        lay.addLayout(tabs_row)

        # Filtros
        filters = QHBoxLayout()
        filters.setSpacing(10)
        self.search_edit = QLineEdit()
        self.search_edit.setPlaceholderText("Buscar por descrição, categoria ou frente...")
        self.search_edit.setClearButtonEnabled(True)
        self.search_edit.textChanged.connect(self._render_cards)

        self.frente_filter = QComboBox()
        self.frente_filter.setMinimumWidth(180)
        self.frente_filter.currentIndexChanged.connect(self._render_cards)

        self.cat_filter = QComboBox()
        self.cat_filter.setMinimumWidth(180)
        self.cat_filter.currentIndexChanged.connect(self._render_cards)

        filters.addWidget(self.search_edit, 2)
        filters.addWidget(self.frente_filter, 1)
        filters.addWidget(self.cat_filter, 1)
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
        self._update_tab_styles()

    def _build_form_page(self) -> None:
        page = QWidget()
        outer = QVBoxLayout(page)
        outer.setContentsMargins(0, 0, 0, 0)

        scroll_inner = QWidget()
        center_v = QVBoxLayout(scroll_inner)
        center_v.setContentsMargins(32, 24, 32, 32)
        center_v.setAlignment(Qt.AlignTop | Qt.AlignHCenter)

        wrap = QWidget()
        wrap.setMaximumWidth(820)
        wrap.setMinimumWidth(620)
        v = QVBoxLayout(wrap)
        v.setContentsMargins(0, 0, 0, 0)
        v.setSpacing(16)

        back_btn = QPushButton("← Voltar para Despesas")
        back_btn.setObjectName("ghostBlueBtn")
        back_btn.setCursor(Qt.PointingHandCursor)
        back_btn.clicked.connect(self.leave_form)

        self.form_title = QLabel("Nova Despesa")
        self.form_title.setObjectName("pageTitle")

        v.addWidget(back_btn, 0, Qt.AlignLeft)
        v.addWidget(self.form_title)

        sec, s_lay = make_form_section("Dados da despesa")
        g = QGridLayout()
        g.setHorizontalSpacing(14)
        g.setVerticalSpacing(12)

        self.data_input = DateTimeInput(optional=False)
        self.valor_edit = QLineEdit()
        self.valor_edit.setPlaceholderText("Ex: 150,50")
        self.frente_combo = QComboBox()
        self.cat_combo = QComboBox()
        self.evento_combo = QComboBox()
        self.desc_edit = QLineEdit()
        self.desc_edit.setPlaceholderText("Descrição da despesa (opcional)")
        self.comp_wrap = QVBoxLayout()
        self.comp_host = QWidget()
        self.comp_host.setLayout(self.comp_wrap)
        self.comp_input: Optional[BinaryFileInput] = None

        g.addWidget(field_block("Data e hora *", self.data_input), 0, 0)
        g.addWidget(field_block("Valor (R$) *", self.valor_edit), 0, 1)
        g.addWidget(field_block("Frente *", self.frente_combo), 1, 0)
        g.addWidget(field_block("Categoria *", self.cat_combo), 1, 1)
        g.addWidget(field_block("Evento (opcional)", self.evento_combo), 2, 0, 1, 2)
        g.addWidget(field_block("Descrição", self.desc_edit), 3, 0, 1, 2)
        g.addWidget(field_block("Comprovante (arquivo)", self.comp_host), 4, 0, 1, 2)
        s_lay.addLayout(g)
        v.addWidget(sec)

        btns = QHBoxLayout()
        btns.addStretch()
        cancel_btn = QPushButton("Cancelar")
        cancel_btn.clicked.connect(self.leave_form)
        save_btn = QPushButton("Salvar Despesa")
        save_btn.setObjectName("primaryBtn")
        save_btn.setCursor(Qt.PointingHandCursor)
        save_btn.clicked.connect(self._save_despesa)
        btns.addWidget(cancel_btn)
        btns.addWidget(save_btn)
        v.addLayout(btns)

        center_v.addWidget(wrap)
        outer.addWidget(make_scroll_area(scroll_inner))
        self.stack.addWidget(page)

    def _switch_tab(self, tab: str) -> None:
        self._active_tab = tab
        self._update_tab_styles()
        self._render_cards()

    def _update_tab_styles(self) -> None:
        is_desp = self._active_tab == "despesas"
        self.tab_desp.setProperty("active", "true" if is_desp else "false")
        self.tab_cat.setProperty("active", "false" if is_desp else "true")
        for b in (self.tab_desp, self.tab_cat):
            b.style().unpolish(b)
            b.style().polish(b)
        self.add_btn.setText("+ Nova Despesa" if is_desp else "+ Nova Categoria")
        self.frente_filter.setVisible(is_desp)
        self.cat_filter.setVisible(is_desp)

    def refresh_data(self) -> None:
        try:
            self._despesas = repo_despesas.listar_despesas()
            self._categorias = repo_frentes.listar_categorias_despesa()
            self._frentes = repo_frentes.listar_frentes()
            self._eventos = repo_eventos.listar_eventos()
        except Exception as exc:
            QMessageBox.critical(self, "Erro ao carregar Despesas", formatar_erro_pg(exc))
            return

        self.frente_filter.blockSignals(True)
        self.frente_filter.clear()
        self.frente_filter.addItem("Todas as frentes", None)
        for f in self._frentes:
            self.frente_filter.addItem(f["nome"], f["id"])
        self.frente_filter.blockSignals(False)

        self.cat_filter.blockSignals(True)
        self.cat_filter.clear()
        self.cat_filter.addItem("Todas as categorias", None)
        for c in self._categorias:
            self.cat_filter.addItem(c["categoria"], c["id"])
        self.cat_filter.blockSignals(False)

        self._render_cards()

    def _render_cards(self) -> None:
        while self.cards_grid.count():
            it = self.cards_grid.takeAt(0)
            if it.widget():
                it.widget().deleteLater()

        q = self.search_edit.text().strip().lower()
        if self._active_tab == "categorias":
            cats = [c for c in self._categorias if not q or q in c["categoria"].lower()]
            self.count_lbl.setText(f"Total: {len(cats)}")
            if not cats:
                lbl = QLabel("Nenhuma categoria cadastrada.")
                lbl.setObjectName("muted")
                lbl.setAlignment(Qt.AlignCenter)
                self.cards_grid.addWidget(lbl, 0, 0, 1, 2)
                return
            for idx, cat in enumerate(cats):
                card = EntityCard(
                    titulo=cat["categoria"],
                    subtitulo=f"Categoria #{cat['id']}",
                    icone_emoji="🏷️",
                    on_edit=lambda _=False, c=cat: self._edit_categoria(c),
                    on_delete=lambda _=False, c=cat: self._delete_categoria(c),
                )
                self.cards_grid.addWidget(card, idx // 2, idx % 2)
            return

        f_id = self.frente_filter.currentData()
        c_id = self.cat_filter.currentData()
        itens = []
        for d in self._despesas:
            if f_id is not None and d.get("id_frente") != f_id:
                continue
            if c_id is not None and d.get("id_categoriadespesa") != c_id:
                continue
            if q and not (
                q in str(d.get("descricao") or "").lower()
                or q in str(d.get("nome_categoria") or "").lower()
                or q in str(d.get("nome_frente") or "").lower()
            ):
                continue
            itens.append(d)

        self.count_lbl.setText(f"Total: {len(itens)}")
        if not itens:
            lbl = QLabel("Nenhuma despesa encontrada.")
            lbl.setObjectName("muted")
            lbl.setAlignment(Qt.AlignCenter)
            self.cards_grid.addWidget(lbl, 0, 0, 1, 2)
            return

        for idx, d in enumerate(itens):
            badges = []
            if d.get("nome_categoria"):
                badges.append((d["nome_categoria"], "pillBadge"))
            if d.get("nome_evento"):
                badges.append((f"Evento: {d['nome_evento']}", "pillAmber"))
            if d.get("tamanho_comprovante", 0) > 0:
                badges.append(("Comprovante anexado", "pillGreen"))

            card = EntityCard(
                titulo=f"{formatar_reais(d.get('valor'))} — {d.get('descricao') or 'Despesa'}",
                subtitulo=f"📅 {formatar_data_br(d.get('data'))} · Frente: {d.get('nome_frente') or '—'}",
                icone_emoji="💸",
                badges=badges,
                on_edit=lambda _=False, it=d: self._open_despesa_form(it),
                on_delete=lambda _=False, it=d: self._delete_despesa(it),
            )
            self.cards_grid.addWidget(card, idx // 2, idx % 2)

    def _on_add_clicked(self) -> None:
        if self._active_tab == "categorias":
            self._add_categoria()
        else:
            if not self._frentes:
                QMessageBox.warning(self, "Pré-requisito", "Cadastre pelo menos uma Frente antes de lançar despesas.")
                self.navigate_to.emit("frentes")
                return
            if not self._categorias:
                QMessageBox.warning(self, "Pré-requisito", "Cadastre pelo menos uma Categoria de Despesa primeiro.")
                self._switch_tab("categorias")
                return
            self._open_despesa_form(None)

    def _add_categoria(self) -> None:
        texto, ok = QInputDialog.getText(self, "Nova Categoria de Despesa", "Nome da categoria:")
        if not ok or not texto.strip():
            return
        try:
            repo_frentes.criar_categoria_despesa(texto.strip())
            self.status_message.emit(f"Categoria '{texto.strip()}' criada.")
            self.refresh_data()
        except Exception as exc:
            QMessageBox.critical(self, "Erro", formatar_erro_pg(exc))

    def _edit_categoria(self, cat: Dict[str, Any]) -> None:
        texto, ok = QInputDialog.getText(
            self, "Editar Categoria", "Nome da categoria:", text=cat["categoria"]
        )
        if not ok or not texto.strip():
            return
        try:
            repo_frentes.atualizar_categoria_despesa(int(cat["id"]), texto.strip())
            self.status_message.emit("Categoria atualizada.")
            self.refresh_data()
        except Exception as exc:
            QMessageBox.critical(self, "Erro", formatar_erro_pg(exc))

    def _delete_categoria(self, cat: Dict[str, Any]) -> None:
        if (
            QMessageBox.question(
                self, "Excluir Categoria", f"Excluir '{cat['categoria']}'?", QMessageBox.Yes | QMessageBox.No
            )
            != QMessageBox.Yes
        ):
            return
        try:
            repo_frentes.excluir_categoria_despesa(int(cat["id"]))
            self.refresh_data()
        except Exception as exc:
            QMessageBox.critical(self, "Erro ao excluir", formatar_erro_pg(exc))

    def _open_despesa_form(self, item: Optional[Dict[str, Any]]) -> None:
        self._editing_id = int(item["id"]) if item else None
        self.form_title.setText("Editar Despesa" if item else "Nova Despesa")

        self.frente_combo.clear()
        self.frente_combo.addItem("Selecione a frente...", None)
        for f in self._frentes:
            self.frente_combo.addItem(f["nome"], f["id"])

        self.cat_combo.clear()
        self.cat_combo.addItem("Selecione a categoria...", None)
        for c in self._categorias:
            self.cat_combo.addItem(c["categoria"], c["id"])

        self.evento_combo.clear()
        self.evento_combo.addItem("Nenhum evento", None)
        for e in self._eventos:
            self.evento_combo.addItem(f"{e['nome']} ({formatar_data_br(e.get('data_hora'))})", e["id"])

        # Recria input de comprovante
        while self.comp_wrap.count():
            w = self.comp_wrap.takeAt(0).widget()
            if w:
                w.deleteLater()
        existing_size = int((item or {}).get("tamanho_comprovante") or 0)
        eid = self._editing_id
        self.comp_input = BinaryFileInput(
            existing_size=existing_size,
            fetch_existing=(lambda: repo_despesas.buscar_comprovante_despesa(eid)) if eid else None,
        )
        self.comp_wrap.addWidget(self.comp_input)

        if item:
            self.data_input.edit.setDateTime(
                self.data_input.edit.dateTime().fromSecsSinceEpoch(int(item["data"].timestamp()))
                if item.get("data")
                else self.data_input.edit.dateTime()
            )
            self.valor_edit.setText(str(item.get("valor") or ""))
            self.desc_edit.setText(str(item.get("descricao") or ""))
            for combo, key in (
                (self.frente_combo, "id_frente"),
                (self.cat_combo, "id_categoriadespesa"),
                (self.evento_combo, "id_evento"),
            ):
                val = item.get(key)
                idx = combo.findData(val)
                combo.setCurrentIndex(idx if idx >= 0 else 0)
        else:
            self.valor_edit.clear()
            self.desc_edit.clear()
            if len(self._frentes) == 1:
                self.frente_combo.setCurrentIndex(1)
            if len(self._categorias) == 1:
                self.cat_combo.setCurrentIndex(1)

        self.stack.setCurrentIndex(1)

    def _save_despesa(self) -> None:
        raw_val = self.valor_edit.text().strip()
        if not raw_val:
            QMessageBox.warning(self, "Validação", "Informe o valor da despesa.")
            return
        try:
            valor = Decimal(raw_val.replace(",", "."))
        except InvalidOperation:
            QMessageBox.warning(self, "Validação", "Valor numérico inválido.")
            return
        id_frente = self.frente_combo.currentData()
        id_cat = self.cat_combo.currentData()
        if id_frente is None:
            QMessageBox.warning(self, "Validação", "Selecione a Frente (obrigatório).")
            return
        if id_cat is None:
            QMessageBox.warning(self, "Validação", "Selecione a Categoria (obrigatório).")
            return

        dados = {
            "data": self.data_input.get_value(),
            "valor": valor,
            "descricao": self.desc_edit.text().strip() or None,
            "id_frente": id_frente,
            "id_categoriadespesa": id_cat,
            "id_evento": self.evento_combo.currentData(),
            "comprovante": self.comp_input.get_data() if self.comp_input else None,
            "alterar_comprovante": (self.comp_input.modified if self.comp_input else False) or self._editing_id is None,
        }
        try:
            repo_despesas.salvar_despesa(dados, id_despesa=self._editing_id)
            self.status_message.emit("Despesa salva com sucesso.")
            self.leave_form()
            self.refresh_data()
        except Exception as exc:
            QMessageBox.critical(self, "Erro ao salvar Despesa", formatar_erro_pg(exc))

    def _delete_despesa(self, item: Dict[str, Any]) -> None:
        if (
            QMessageBox.question(
                self,
                "Excluir Despesa",
                f"Excluir despesa de {formatar_reais(item.get('valor'))}?",
                QMessageBox.Yes | QMessageBox.No,
            )
            != QMessageBox.Yes
        ):
            return
        try:
            repo_despesas.excluir_despesa(int(item["id"]))
            self.status_message.emit("Despesa excluída.")
            self.refresh_data()
        except Exception as exc:
            QMessageBox.critical(self, "Erro ao excluir", formatar_erro_pg(exc))
