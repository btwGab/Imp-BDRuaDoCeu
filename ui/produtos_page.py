"""Página de Produtos e suas especializações (Alimento, Vestuário, Brinquedo, Limpeza e Outros)."""

from __future__ import annotations

from typing import Any, Dict, List, Optional

from PyQt5.QtCore import Qt
from PyQt5.QtWidgets import (
    QComboBox,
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
from database import produtos as repo_prod
from ui.widgets import (
    BaseSectionPage,
    EntityCard,
    field_block,
    make_form_section,
    make_scroll_area,
)


class ProdutosPage(BaseSectionPage):
    def __init__(self, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self._active_tab = "todos"
        self._items: List[Dict[str, Any]] = []
        self._editing_id: Optional[int] = None
        self._editing_tipo: Optional[str] = None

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
        title = QLabel("Produtos")
        title.setObjectName("pageTitle")
        self.count_lbl = QLabel("Total: 0")
        self.count_lbl.setObjectName("countLabel")

        btn_refresh = QPushButton("↻")
        btn_refresh.setFixedSize(36, 36)
        btn_refresh.clicked.connect(self.refresh_data)

        self.add_btn = QPushButton("+ Novo Produto")
        self.add_btn.setObjectName("fabBtn")
        self.add_btn.setCursor(Qt.PointingHandCursor)
        self.add_btn.clicked.connect(lambda: self._open_form(None))

        head.addWidget(title)
        head.addSpacing(10)
        head.addWidget(self.count_lbl)
        head.addStretch()
        head.addWidget(btn_refresh)
        head.addWidget(self.add_btn)
        lay.addLayout(head)

        # Sub-abas por categoria
        tabs_row = QHBoxLayout()
        tabs_row.setSpacing(8)
        self._tab_buttons: Dict[str, QPushButton] = {}
        for key, label in (
            ("todos", "Todos"),
            ("Alimento", "Alimentos"),
            ("Vestuario", "Vestuário"),
            ("Brinquedo", "Brinquedos"),
            ("Limpeza", "Limpeza"),
            ("Outro", "Outros"),
        ):
            btn = QPushButton(label)
            btn.setObjectName("subTabBtn")
            btn.setCursor(Qt.PointingHandCursor)
            btn.clicked.connect(lambda _=False, k=key: self._switch_tab(k))
            self._tab_buttons[key] = btn
            tabs_row.addWidget(btn)
        tabs_row.addStretch()
        lay.addLayout(tabs_row)

        self.search_edit = QLineEdit()
        self.search_edit.setPlaceholderText("Buscar produto por descrição ou categoria...")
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
        self._update_tab_styles()

    def _build_form_page(self) -> None:
        page = QWidget()
        outer = QVBoxLayout(page)
        outer.setContentsMargins(0, 0, 0, 0)

        inner = QWidget()
        cv = QVBoxLayout(inner)
        cv.setContentsMargins(32, 24, 32, 32)
        cv.setAlignment(Qt.AlignTop | Qt.AlignHCenter)

        wrap = QWidget()
        wrap.setMaximumWidth(820)
        wrap.setMinimumWidth(620)
        v = QVBoxLayout(wrap)
        v.setContentsMargins(0, 0, 0, 0)
        v.setSpacing(16)

        back_btn = QPushButton("← Voltar para Produtos")
        back_btn.setObjectName("ghostBlueBtn")
        back_btn.clicked.connect(self.leave_form)

        self.form_title = QLabel("Novo Produto")
        self.form_title.setObjectName("pageTitle")
        v.addWidget(back_btn, 0, Qt.AlignLeft)
        v.addWidget(self.form_title)

        # Seção 1: Dados gerais de Produto
        sec1, s1_lay = make_form_section("Dados do produto")
        g1 = QGridLayout()
        g1.setHorizontalSpacing(14)
        g1.setVerticalSpacing(12)

        self.desc_edit = QLineEdit()
        self.desc_edit.setPlaceholderText("Ex: Arroz 5kg, Camiseta infantil, Sabão em pó...")

        self.tipo_combo = QComboBox()
        self.tipo_combo.currentIndexChanged.connect(self._on_tipo_changed)

        self.qtd_spin = QSpinBox()
        self.qtd_spin.setRange(0, 1_000_000)

        g1.addWidget(field_block("Descrição *", self.desc_edit), 0, 0, 1, 2)
        g1.addWidget(field_block("Categoria (tipo_produto) *", self.tipo_combo), 1, 0)
        g1.addWidget(field_block("Quantidade base em estoque", self.qtd_spin), 1, 1)
        s1_lay.addLayout(g1)
        v.addWidget(sec1)

        # Seção 2: Campos específicos dinâmicos por categoria
        self.spec_stack = QStackedWidget()

        # Página 0: Alimento / Limpeza (unidade_medida, qtd_unitaria)
        p_al, p_al_lay = make_form_section("Detalhes de Alimento / Limpeza")
        g_al = QGridLayout()
        g_al.setHorizontalSpacing(14)
        self.al_unid = QLineEdit()
        self.al_unid.setPlaceholderText("Ex: kg, L, pacote, unidade")
        self.al_qtd_u = QLineEdit()
        self.al_qtd_u.setPlaceholderText("Ex: 5 (inteiro)")
        g_al.addWidget(field_block("Unidade de medida", self.al_unid), 0, 0)
        g_al.addWidget(field_block("Quantidade unitária", self.al_qtd_u), 0, 1)
        p_al_lay.addLayout(g_al)
        self.spec_stack.addWidget(p_al)

        # Página 1: Vestuario (tamanho, genero)
        p_ve, p_ve_lay = make_form_section("Detalhes de Vestuário")
        g_ve = QGridLayout()
        g_ve.setHorizontalSpacing(14)
        self.ve_tam = QLineEdit()
        self.ve_tam.setPlaceholderText("Ex: P, M, G, 10, 36")
        self.ve_gen = QComboBox()
        self.ve_gen.addItem("Não informado", None)
        self.ve_gen.addItem("Feminino (F)", "F")
        self.ve_gen.addItem("Masculino (M)", "M")
        self.ve_gen.addItem("Unissex (U)", "U")
        g_ve.addWidget(field_block("Tamanho", self.ve_tam), 0, 0)
        g_ve.addWidget(field_block("Gênero", self.ve_gen), 0, 1)
        p_ve_lay.addLayout(g_ve)
        self.spec_stack.addWidget(p_ve)

        # Página 2: Brinquedo (faixa_etaria)
        p_br, p_br_lay = make_form_section("Detalhes de Brinquedo")
        self.br_faixa = QLineEdit()
        self.br_faixa.setPlaceholderText("Ex: 3 a 6 anos")
        p_br_lay.addWidget(field_block("Faixa etária", self.br_faixa))
        self.spec_stack.addWidget(p_br)

        # Página 3: Outros (sem tabela filha)
        p_out, p_out_lay = make_form_section("Categoria Outros")
        info_out = QLabel(
            "Produtos desta categoria são salvos diretamente na tabela 'Produto', sem atributos extras."
        )
        info_out.setObjectName("muted")
        info_out.setWordWrap(True)
        p_out_lay.addWidget(info_out)
        self.spec_stack.addWidget(p_out)

        v.addWidget(self.spec_stack)

        btns = QHBoxLayout()
        btns.addStretch()
        c_btn = QPushButton("Cancelar")
        c_btn.clicked.connect(self.leave_form)
        s_btn = QPushButton("Salvar Produto")
        s_btn.setObjectName("primaryBtn")
        s_btn.clicked.connect(self._save)
        btns.addWidget(c_btn)
        btns.addWidget(s_btn)
        v.addLayout(btns)

        cv.addWidget(wrap)
        outer.addWidget(make_scroll_area(inner))
        self.stack.addWidget(page)

    def _switch_tab(self, tab: str) -> None:
        self._active_tab = tab
        self._update_tab_styles()
        self._render_cards()

    def _update_tab_styles(self) -> None:
        for k, btn in self._tab_buttons.items():
            btn.setProperty("active", "true" if self._active_tab == k else "false")
            btn.style().unpolish(btn)
            btn.style().polish(btn)

    def refresh_data(self) -> None:
        try:
            self._items = repo_prod.listar_produtos_com_saldo()
        except Exception as exc:
            QMessageBox.critical(self, "Erro ao carregar Produtos", formatar_erro_pg(exc))
            return
        self._render_cards()

    def _render_cards(self) -> None:
        while self.cards_grid.count():
            it = self.cards_grid.takeAt(0)
            if it.widget():
                it.widget().deleteLater()

        q = self.search_edit.text().strip().lower()
        filtrados = []
        for p in self._items:
            tipo = str(p.get("tipo_produto") or "")
            if self._active_tab != "todos":
                if self._active_tab == "Outro":
                    if tipo.lower() not in ("outro", "outros"):
                        continue
                elif tipo.lower() != self._active_tab.lower():
                    continue
            if q and not (
                q in str(p.get("descricao") or "").lower()
                or q in tipo.lower()
            ):
                continue
            filtrados.append(p)

        self.count_lbl.setText(f"Total: {len(filtrados)}")
        if not filtrados:
            lbl = QLabel("Nenhum produto encontrado.")
            lbl.setObjectName("muted")
            lbl.setAlignment(Qt.AlignCenter)
            self.cards_grid.addWidget(lbl, 0, 0, 1, 2)
            return

        icones = {
            "alimento": "🍎",
            "vestuario": "👕",
            "brinquedo": "🧸",
            "limpeza": "🧼",
        }
        for idx, p in enumerate(filtrados):
            tipo = str(p.get("tipo_produto") or "")
            saldo = int(p.get("saldo_disponivel", 0))
            saldo_style = "pillGreen" if saldo > 0 else "pillRed"
            badges = [
                (tipo, "pillBadge"),
                (f"Disponível: {saldo}", saldo_style),
            ]

            extra = ""
            tl = tipo.lower()
            if tl == "alimento":
                parts = [x for x in (p.get("alimento_unidade"), f"{p['alimento_qtd_unitaria']} un" if p.get("alimento_qtd_unitaria") else None) if x]
                extra = " · ".join(parts)
            elif tl == "limpeza":
                parts = [x for x in (p.get("limpeza_unidade"), f"{p['limpeza_qtd_unitaria']} un" if p.get("limpeza_qtd_unitaria") else None) if x]
                extra = " · ".join(parts)
            elif tl == "vestuario":
                parts = [x for x in (f"Tam. {p['vestuario_tamanho']}" if p.get("vestuario_tamanho") else None, f"Gên. {p['vestuario_genero']}" if p.get("vestuario_genero") else None) if x]
                extra = " · ".join(parts)
            elif tl == "brinquedo" and p.get("brinquedo_faixa_etaria"):
                extra = f"Faixa etária: {p['brinquedo_faixa_etaria']}"

            sub = (
                f"Base: {p['qtd_estoque']}  +  Doações: {p['total_doado']}  -  Repasses: {p['total_repassado']}"
            )
            card = EntityCard(
                titulo=p["descricao"],
                subtitulo=sub,
                detalhes=extra,
                icone_emoji=icones.get(tl, "📦"),
                badges=badges,
                on_edit=lambda _=False, it=p: self._open_form(it),
                on_delete=lambda _=False, it=p: self._delete(it),
            )
            self.cards_grid.addWidget(card, idx // 2, idx % 2)

    def _on_tipo_changed(self) -> None:
        tipo = str(self.tipo_combo.currentData() or "").lower()
        if tipo in ("alimento", "limpeza"):
            self.spec_stack.setCurrentIndex(0)
        elif tipo == "vestuario":
            self.spec_stack.setCurrentIndex(1)
        elif tipo == "brinquedo":
            self.spec_stack.setCurrentIndex(2)
        else:
            self.spec_stack.setCurrentIndex(3)

    def _open_form(self, item: Optional[Dict[str, Any]]) -> None:
        self._editing_id = int(item["id"]) if item else None
        self._editing_tipo = str(item["tipo_produto"]) if item else None
        self.form_title.setText("Editar Produto" if item else "Cadastro de Produto")

        self.tipo_combo.blockSignals(True)
        self.tipo_combo.clear()
        for v in db.valores_enum("tipo_produto_enum"):
            self.tipo_combo.addItem(v, v)
        self.tipo_combo.blockSignals(False)

        self.tipo_combo.setEnabled(item is None)

        if item:
            self.desc_edit.setText(str(item.get("descricao") or ""))
            self.qtd_spin.setValue(int(item.get("qtd_estoque") or 0))
            idx = self.tipo_combo.findData(item["tipo_produto"])
            if idx >= 0:
                self.tipo_combo.setCurrentIndex(idx)

            tl = str(item["tipo_produto"]).lower()
            if tl == "alimento":
                self.al_unid.setText(str(item.get("alimento_unidade") or ""))
                self.al_qtd_u.setText("" if item.get("alimento_qtd_unitaria") is None else str(item["alimento_qtd_unitaria"]))
            elif tl == "limpeza":
                self.al_unid.setText(str(item.get("limpeza_unidade") or ""))
                self.al_qtd_u.setText("" if item.get("limpeza_qtd_unitaria") is None else str(item["limpeza_qtd_unitaria"]))
            elif tl == "vestuario":
                self.ve_tam.setText(str(item.get("vestuario_tamanho") or ""))
                g_val = (item.get("vestuario_genero") or "").strip().upper() or None
                gi = self.ve_gen.findData(g_val)
                self.ve_gen.setCurrentIndex(gi if gi >= 0 else 0)
            elif tl == "brinquedo":
                self.br_faixa.setText(str(item.get("brinquedo_faixa_etaria") or ""))
        else:
            self.desc_edit.clear()
            self.qtd_spin.setValue(0)
            self.al_unid.clear()
            self.al_qtd_u.clear()
            self.ve_tam.clear()
            self.ve_gen.setCurrentIndex(0)
            self.br_faixa.clear()
            if self._active_tab != "todos":
                alvo = db.valor_enum_outro_produto() if self._active_tab == "Outro" else self._active_tab
                idx = self.tipo_combo.findData(alvo)
                if idx >= 0:
                    self.tipo_combo.setCurrentIndex(idx)

        self._on_tipo_changed()
        self.stack.setCurrentIndex(1)
        self.desc_edit.setFocus()

    def _save(self) -> None:
        desc = self.desc_edit.text().strip()
        if not desc:
            QMessageBox.warning(self, "Validação", "Informe a descrição do produto.")
            return
        tipo = str(self.tipo_combo.currentData() or "")
        qtd_base = int(self.qtd_spin.value())

        def _opt_int(edit: QLineEdit) -> Optional[int]:
            t = edit.text().strip()
            if not t:
                return None
            return int(t)

        try:
            tl = tipo.lower()
            if tl == "alimento":
                repo_prod.salvar_alimento(
                    {
                        "descricao": desc,
                        "qtd_estoque": qtd_base,
                        "unidade_medida": self.al_unid.text().strip() or None,
                        "qtd_unitaria": _opt_int(self.al_qtd_u),
                    },
                    id_produto=self._editing_id,
                )
            elif tl == "limpeza":
                repo_prod.salvar_limpeza(
                    {
                        "descricao": desc,
                        "qtd_estoque": qtd_base,
                        "unidade_medida": self.al_unid.text().strip() or None,
                        "qtd_unitaria": _opt_int(self.al_qtd_u),
                    },
                    id_produto=self._editing_id,
                )
            elif tl == "vestuario":
                repo_prod.salvar_vestuario(
                    {
                        "descricao": desc,
                        "qtd_estoque": qtd_base,
                        "tamanho": self.ve_tam.text().strip() or None,
                        "genero": self.ve_gen.currentData(),
                    },
                    id_produto=self._editing_id,
                )
            elif tl == "brinquedo":
                repo_prod.salvar_brinquedo(
                    {
                        "descricao": desc,
                        "qtd_estoque": qtd_base,
                        "faixa_etaria": self.br_faixa.text().strip() or None,
                    },
                    id_produto=self._editing_id,
                )
            else:
                repo_prod.salvar_produto_outro(desc, qtd_base, id_produto=self._editing_id)

            self.status_message.emit(f"Produto '{desc}' salvo com sucesso.")
            self.leave_form()
            self.refresh_data()
        except ValueError:
            QMessageBox.warning(self, "Validação", "Quantidade unitária deve ser um número inteiro.")
        except Exception as exc:
            QMessageBox.critical(self, "Erro ao salvar Produto", formatar_erro_pg(exc))

    def _delete(self, item: Dict[str, Any]) -> None:
        if (
            QMessageBox.question(
                self,
                "Excluir Produto",
                f"Deseja excluir o produto '{item['descricao']}'?",
                QMessageBox.Yes | QMessageBox.No,
            )
            != QMessageBox.Yes
        ):
            return
        try:
            repo_prod.excluir_produto(int(item["id"]))
            self.status_message.emit(f"Produto '{item['descricao']}' excluído.")
            self.refresh_data()
        except Exception as exc:
            QMessageBox.critical(self, "Erro ao excluir", formatar_erro_pg(exc))
