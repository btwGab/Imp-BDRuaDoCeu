"""Página de Voluntários (Pessoa + Voluntario) e Disponibilidades."""

from __future__ import annotations

import datetime
from typing import Any, Dict, List, Optional

from PyQt5.QtCore import Qt, QTime
from PyQt5.QtWidgets import (
    QCheckBox,
    QComboBox,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QStackedWidget,
    QTimeEdit,
    QVBoxLayout,
    QWidget,
)

from database import db, formatar_erro_pg
from database import frentes as repo_frentes
from database import voluntarios as repo_vol
from ui.widgets import (
    BaseSectionPage,
    BinaryFileInput,
    EntityCard,
    OptionalDateInput,
    PessoaSectionCard,
    field_block,
    make_form_section,
    make_scroll_area,
)


class VoluntariosPage(BaseSectionPage):
    def __init__(self, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self._active_tab = "voluntarios"
        self._voluntarios: List[Dict[str, Any]] = []
        self._disponibilidades: List[Dict[str, Any]] = []
        self._frentes: List[Dict[str, Any]] = []
        self._editing_vol_cpf: Optional[str] = None
        self._editing_disp_id: Optional[int] = None

        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        self.stack = QStackedWidget()
        root.addWidget(self.stack)

        self._build_list_page()
        self._build_vol_form_page()
        self._build_disp_form_page()

    def is_in_form(self) -> bool:
        return self.stack.currentIndex() != 0

    def leave_form(self) -> None:
        self.stack.setCurrentIndex(0)

    def _build_list_page(self) -> None:
        page = QWidget()
        lay = QVBoxLayout(page)
        lay.setContentsMargins(32, 24, 32, 20)
        lay.setSpacing(14)

        head = QHBoxLayout()
        title = QLabel("Voluntários")
        title.setObjectName("pageTitle")
        self.count_lbl = QLabel("Total: 0")
        self.count_lbl.setObjectName("countLabel")

        btn_refresh = QPushButton("↻")
        btn_refresh.setFixedSize(36, 36)
        btn_refresh.clicked.connect(self.refresh_data)

        self.add_btn = QPushButton("+ Novo Voluntário")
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

        tabs_row = QHBoxLayout()
        tabs_row.setSpacing(8)
        self.tab_vol = QPushButton("Voluntários")
        self.tab_vol.setObjectName("subTabBtn")
        self.tab_vol.setCursor(Qt.PointingHandCursor)
        self.tab_vol.clicked.connect(lambda: self._switch_tab("voluntarios"))

        self.tab_disp = QPushButton("Disponibilidades")
        self.tab_disp.setObjectName("subTabBtn")
        self.tab_disp.setCursor(Qt.PointingHandCursor)
        self.tab_disp.clicked.connect(lambda: self._switch_tab("disponibilidades"))

        tabs_row.addWidget(self.tab_vol)
        tabs_row.addWidget(self.tab_disp)
        tabs_row.addStretch()
        lay.addLayout(tabs_row)

        filters = QHBoxLayout()
        filters.setSpacing(10)
        self.search_edit = QLineEdit()
        self.search_edit.setPlaceholderText("Buscar por nome, CPF, e-mail ou telefone...")
        self.search_edit.setClearButtonEnabled(True)
        self.search_edit.textChanged.connect(self._render_cards)

        self.status_filter = QComboBox()
        self.status_filter.setMinimumWidth(200)
        self.status_filter.currentIndexChanged.connect(self._render_cards)

        self.frente_filter = QComboBox()
        self.frente_filter.setMinimumWidth(180)
        self.frente_filter.currentIndexChanged.connect(self._render_cards)

        filters.addWidget(self.search_edit, 2)
        filters.addWidget(self.status_filter, 1)
        filters.addWidget(self.frente_filter, 1)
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

    def _build_vol_form_page(self) -> None:
        self.vol_form_host = QWidget()
        self.vol_form_outer = QVBoxLayout(self.vol_form_host)
        self.vol_form_outer.setContentsMargins(0, 0, 0, 0)
        self.stack.addWidget(self.vol_form_host)

    def _build_disp_form_page(self) -> None:
        page = QWidget()
        outer = QVBoxLayout(page)
        outer.setContentsMargins(0, 0, 0, 0)

        inner = QWidget()
        cv = QVBoxLayout(inner)
        cv.setContentsMargins(32, 24, 32, 32)
        cv.setAlignment(Qt.AlignTop | Qt.AlignHCenter)

        wrap = QWidget()
        wrap.setMaximumWidth(760)
        wrap.setMinimumWidth(560)
        v = QVBoxLayout(wrap)
        v.setContentsMargins(0, 0, 0, 0)
        v.setSpacing(16)

        back_btn = QPushButton("← Voltar para Disponibilidades")
        back_btn.setObjectName("ghostBlueBtn")
        back_btn.clicked.connect(self.leave_form)
        self.disp_form_title = QLabel("Nova Disponibilidade")
        self.disp_form_title.setObjectName("pageTitle")
        v.addWidget(back_btn, 0, Qt.AlignLeft)
        v.addWidget(self.disp_form_title)

        sec, s_lay = make_form_section("Horário disponível do voluntário")
        g = QGridLayout()
        g.setHorizontalSpacing(14)
        g.setVerticalSpacing(12)

        self.disp_vol_combo = QComboBox()
        self.disp_dia_combo = QComboBox()
        self.disp_hi = QTimeEdit(QTime(9, 0))
        self.disp_hi.setDisplayFormat("HH:mm")
        self.disp_hf = QTimeEdit(QTime(12, 0))
        self.disp_hf.setDisplayFormat("HH:mm")

        g.addWidget(field_block("Voluntário *", self.disp_vol_combo), 0, 0, 1, 2)
        g.addWidget(field_block("Dia da semana *", self.disp_dia_combo), 1, 0, 1, 2)
        g.addWidget(field_block("Hora início *", self.disp_hi), 2, 0)
        g.addWidget(field_block("Hora fim *", self.disp_hf), 2, 1)
        s_lay.addLayout(g)
        v.addWidget(sec)

        btns = QHBoxLayout()
        btns.addStretch()
        c_btn = QPushButton("Cancelar")
        c_btn.clicked.connect(self.leave_form)
        s_btn = QPushButton("Salvar Disponibilidade")
        s_btn.setObjectName("primaryBtn")
        s_btn.clicked.connect(self._save_disp)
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
        is_vol = self._active_tab == "voluntarios"
        self.tab_vol.setProperty("active", "true" if is_vol else "false")
        self.tab_disp.setProperty("active", "false" if is_vol else "true")
        for b in (self.tab_vol, self.tab_disp):
            b.style().unpolish(b)
            b.style().polish(b)
        self.add_btn.setText("+ Novo Voluntário" if is_vol else "+ Nova Disponibilidade")
        self.status_filter.setVisible(is_vol)
        self.frente_filter.setVisible(is_vol)

    def refresh_data(self) -> None:
        try:
            self._voluntarios = repo_vol.listar_voluntarios()
            self._disponibilidades = repo_vol.listar_disponibilidades()
            self._frentes = repo_frentes.listar_frentes()
        except Exception as exc:
            QMessageBox.critical(self, "Erro ao carregar Voluntários", formatar_erro_pg(exc))
            return

        self.status_filter.blockSignals(True)
        self.status_filter.clear()
        self.status_filter.addItem("Todos os status", None)
        for st in db.valores_enum("status_aprovacao_enum"):
            self.status_filter.addItem(st, st)
        self.status_filter.blockSignals(False)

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

        q = self.search_edit.text().strip().lower()
        if self._active_tab == "disponibilidades":
            itens = [
                d
                for d in self._disponibilidades
                if not q
                or q in str(d.get("nome_voluntario") or "").lower()
                or q in str(d.get("dia_semana") or "").lower()
            ]
            self.count_lbl.setText(f"Total: {len(itens)}")
            if not itens:
                lbl = QLabel("Nenhuma disponibilidade cadastrada.")
                lbl.setObjectName("muted")
                lbl.setAlignment(Qt.AlignCenter)
                self.cards_grid.addWidget(lbl, 0, 0, 1, 2)
                return
            for idx, d in enumerate(itens):
                hi = d["hora_i"].strftime("%H:%M") if isinstance(d.get("hora_i"), datetime.time) else str(d.get("hora_i"))
                hf = d["hora_f"].strftime("%H:%M") if isinstance(d.get("hora_f"), datetime.time) else str(d.get("hora_f"))
                card = EntityCard(
                    titulo=d["nome_voluntario"],
                    subtitulo=f"🕒 {d['dia_semana']} · {hi} às {hf}",
                    detalhes=f"Frente: {d.get('nome_frente') or '—'}",
                    icone_emoji="🗓️",
                    on_edit=lambda _=False, it=d: self._open_disp_form(it),
                    on_delete=lambda _=False, it=d: self._delete_disp(it),
                )
                self.cards_grid.addWidget(card, idx // 2, idx % 2)
            return

        st_sel = self.status_filter.currentData()
        f_sel = self.frente_filter.currentData()
        itens = []
        for v in self._voluntarios:
            if st_sel is not None and v.get("status_aprovacao") != st_sel:
                continue
            if f_sel is not None and v.get("id_frente") != f_sel:
                continue
            if q and not (
                q in str(v.get("nome") or "").lower()
                or q in str(v.get("cpf") or "").lower()
                or q in str(v.get("e_mail") or "").lower()
                or q in str(v.get("telefone") or "").lower()
            ):
                continue
            itens.append(v)

        self.count_lbl.setText(f"Total: {len(itens)}")
        if not itens:
            lbl = QLabel("Nenhum voluntário encontrado.")
            lbl.setObjectName("muted")
            lbl.setAlignment(Qt.AlignCenter)
            self.cards_grid.addWidget(lbl, 0, 0, 1, 2)
            return

        for idx, v in enumerate(itens):
            st = v.get("status_aprovacao") or "—"
            st_style = (
                "pillGreen" if st == "Aprovado"
                else ("pillRed" if st == "Rejeitado" else "pillAmber")
            )
            badges = [(st, st_style)]
            if v.get("lider"):
                badges.append(("⭐ Líder", "pillBadge"))

            contatos = [p for p in (v.get("telefone"), v.get("e_mail")) if p]
            card = EntityCard(
                titulo=v["nome"],
                subtitulo=f"🏠 Frente: {v.get('nome_frente') or '—'} · CPF: {v['cpf']}",
                detalhes=" · ".join(contatos),
                icone_emoji="🤝",
                badges=badges,
                on_edit=lambda _=False, it=v: self._open_vol_form(it),
                on_delete=lambda _=False, it=v: self._delete_vol(it),
            )
            self.cards_grid.addWidget(card, idx // 2, idx % 2)

    def _on_add_clicked(self) -> None:
        if self._active_tab == "disponibilidades":
            if not self._voluntarios:
                QMessageBox.warning(self, "Pré-requisito", "Cadastre pelo menos um Voluntário primeiro.")
                self._switch_tab("voluntarios")
                return
            self._open_disp_form(None)
        else:
            if not self._frentes:
                QMessageBox.warning(self, "Pré-requisito", "Cadastre pelo menos uma Frente antes de adicionar voluntários.")
                self.navigate_to.emit("frentes")
                return
            self._open_vol_form(None)

    def _open_vol_form(self, item: Optional[Dict[str, Any]]) -> None:
        self._editing_vol_cpf = item["cpf"] if item else None
        editando = item is not None

        while self.vol_form_outer.count():
            w = self.vol_form_outer.takeAt(0).widget()
            if w:
                w.deleteLater()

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

        back_btn = QPushButton("← Voltar para Voluntários")
        back_btn.setObjectName("ghostBlueBtn")
        back_btn.clicked.connect(self.leave_form)
        title = QLabel("Editar Voluntário" if editando else "Cadastro de Voluntário")
        title.setObjectName("pageTitle")
        v.addWidget(back_btn, 0, Qt.AlignLeft)
        v.addWidget(title)

        # Seção 1: Dados pessoais (Pessoa)
        self.pessoa_card = PessoaSectionCard(initial=item, editando=editando)
        v.addWidget(self.pessoa_card)

        # Seção 2: Dados do Voluntário
        sec2, s2_lay = make_form_section("Dados do voluntário")
        g = QGridLayout()
        g.setHorizontalSpacing(14)
        g.setVerticalSpacing(12)

        d = item or {}
        self.vol_email = QLineEdit(str(d.get("e_mail") or ""))
        self.vol_email.setPlaceholderText("email@exemplo.com")
        self.vol_tel = QLineEdit(str(d.get("telefone") or ""))
        self.vol_tel.setPlaceholderText("(00) 00000-0000")

        self.vol_frente = QComboBox()
        self.vol_frente.addItem("Selecione a frente...", None)
        for f in self._frentes:
            self.vol_frente.addItem(f["nome"], f["id"])
        if d.get("id_frente") is not None:
            idx = self.vol_frente.findData(d["id_frente"])
            if idx >= 0:
                self.vol_frente.setCurrentIndex(idx)
        elif len(self._frentes) == 1:
            self.vol_frente.setCurrentIndex(1)

        self.vol_status = QComboBox()
        for st in db.valores_enum("status_aprovacao_enum"):
            self.vol_status.addItem(st, st)
        alvo_st = d.get("status_aprovacao") or "Aguardando aprovação"
        idx_st = self.vol_status.findData(alvo_st)
        if idx_st >= 0:
            self.vol_status.setCurrentIndex(idx_st)

        self.vol_emissao = OptionalDateInput(d.get("data_emissao"))
        self.vol_lider = QCheckBox("Este voluntário é líder da frente")
        self.vol_lider.setChecked(bool(d.get("lider", False)))

        cpf_atual = self._editing_vol_cpf
        self.vol_arquivo = BinaryFileInput(
            existing_size=int(d.get("tamanho_arquivo") or 0),
            fetch_existing=(lambda: repo_vol.buscar_arquivo_voluntario(cpf_atual)) if cpf_atual else None,
        )

        g.addWidget(field_block("Frente *", self.vol_frente), 0, 0)
        g.addWidget(field_block("Status de aprovação", self.vol_status), 0, 1)
        g.addWidget(field_block("E-mail", self.vol_email), 1, 0)
        g.addWidget(field_block("Telefone", self.vol_tel), 1, 1)
        g.addWidget(field_block("Data de emissão do comprovante", self.vol_emissao), 2, 0)
        g.addWidget(field_block("Liderança", self.vol_lider), 2, 1)
        g.addWidget(field_block("Comprovante / Arquivo (opcional)", self.vol_arquivo), 3, 0, 1, 2)
        s2_lay.addLayout(g)
        v.addWidget(sec2)

        btns = QHBoxLayout()
        btns.addStretch()
        c_btn = QPushButton("Cancelar")
        c_btn.clicked.connect(self.leave_form)
        s_btn = QPushButton("Salvar Voluntário")
        s_btn.setObjectName("primaryBtn")
        s_btn.clicked.connect(self._save_vol)
        btns.addWidget(c_btn)
        btns.addWidget(s_btn)
        v.addLayout(btns)

        cv.addWidget(wrap)
        self.vol_form_outer.addWidget(make_scroll_area(inner))
        self.stack.setCurrentIndex(1)

    def _save_vol(self) -> None:
        try:
            dados_pessoa = self.pessoa_card.collect()
            id_frente = self.vol_frente.currentData()
            if id_frente is None:
                raise ValueError("Selecione a Frente do voluntário (obrigatório).")
            dados_vol = {
                "e_mail": self.vol_email.text().strip() or None,
                "telefone": self.vol_tel.text().strip() or None,
                "lider": self.vol_lider.isChecked(),
                "status_aprovacao": self.vol_status.currentData(),
                "data_emissao": self.vol_emissao.get_value(),
                "id_frente": id_frente,
                "arquivo": self.vol_arquivo.get_data(),
                "alterar_arquivo": self.vol_arquivo.modified or self._editing_vol_cpf is None,
            }
            repo_vol.salvar_voluntario(
                dados_pessoa, dados_vol, editando=(self._editing_vol_cpf is not None)
            )
            self.status_message.emit(f"Voluntário '{dados_pessoa['nome']}' salvo com sucesso.")
            self.leave_form()
            self.refresh_data()
        except Exception as exc:
            QMessageBox.critical(self, "Erro ao salvar Voluntário", formatar_erro_pg(exc))

    def _delete_vol(self, item: Dict[str, Any]) -> None:
        if (
            QMessageBox.question(
                self,
                "Excluir Voluntário",
                f"Deseja excluir o voluntário '{item['nome']}' (CPF {item['cpf']})?\n"
                "O cadastro em Pessoa também será removido.",
                QMessageBox.Yes | QMessageBox.No,
            )
            != QMessageBox.Yes
        ):
            return
        try:
            repo_vol.excluir_voluntario(item["cpf"])
            self.status_message.emit(f"Voluntário '{item['nome']}' excluído.")
            self.refresh_data()
        except Exception as exc:
            QMessageBox.critical(self, "Erro ao excluir", formatar_erro_pg(exc))

    def _open_disp_form(self, item: Optional[Dict[str, Any]]) -> None:
        self._editing_disp_id = int(item["id"]) if item else None
        self.disp_form_title.setText("Editar Disponibilidade" if item else "Nova Disponibilidade")

        self.disp_vol_combo.clear()
        self.disp_vol_combo.addItem("Selecione o voluntário...", None)
        for v in self._voluntarios:
            self.disp_vol_combo.addItem(f"{v['nome']} ({v['cpf']})", v["cpf"])

        self.disp_dia_combo.clear()
        for dia in db.valores_enum("dia_semana_enum"):
            self.disp_dia_combo.addItem(dia, dia)

        if item:
            idx_v = self.disp_vol_combo.findData(item["cpf_pessoa"])
            if idx_v >= 0:
                self.disp_vol_combo.setCurrentIndex(idx_v)
            idx_d = self.disp_dia_combo.findData(item["dia_semana"])
            if idx_d >= 0:
                self.disp_dia_combo.setCurrentIndex(idx_d)
            if isinstance(item.get("hora_i"), datetime.time):
                self.disp_hi.setTime(QTime(item["hora_i"].hour, item["hora_i"].minute))
            if isinstance(item.get("hora_f"), datetime.time):
                self.disp_hf.setTime(QTime(item["hora_f"].hour, item["hora_f"].minute))
        self.stack.setCurrentIndex(2)

    def _save_disp(self) -> None:
        cpf = self.disp_vol_combo.currentData()
        if not cpf:
            QMessageBox.warning(self, "Validação", "Selecione o voluntário.")
            return
        ti, tf = self.disp_hi.time(), self.disp_hf.time()
        dados = {
            "cpf_pessoa": cpf,
            "dia_semana": self.disp_dia_combo.currentData(),
            "hora_i": datetime.time(ti.hour(), ti.minute(), 0),
            "hora_f": datetime.time(tf.hour(), tf.minute(), 0),
        }
        try:
            if self._editing_disp_id is None:
                repo_vol.criar_disponibilidade(dados)
            else:
                repo_vol.atualizar_disponibilidade(self._editing_disp_id, dados)
            self.status_message.emit("Disponibilidade salva com sucesso.")
            self.leave_form()
            self.refresh_data()
        except Exception as exc:
            QMessageBox.critical(self, "Erro ao salvar", formatar_erro_pg(exc))

    def _delete_disp(self, item: Dict[str, Any]) -> None:
        if (
            QMessageBox.question(
                self, "Excluir Disponibilidade", "Remover este horário?", QMessageBox.Yes | QMessageBox.No
            )
            != QMessageBox.Yes
        ):
            return
        try:
            repo_vol.excluir_disponibilidade(int(item["id"]))
            self.refresh_data()
        except Exception as exc:
            QMessageBox.critical(self, "Erro ao excluir", formatar_erro_pg(exc))
