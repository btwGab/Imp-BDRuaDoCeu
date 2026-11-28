"""Página de Crianças (estilo Fotos 2 e 3), Membros Familiares e Relações Familiares."""

from __future__ import annotations

from typing import Any, Callable, Dict, List, Optional

from PyQt5.QtCore import Qt
from PyQt5.QtWidgets import (
    QCheckBox,
    QComboBox,
    QFrame,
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

from database import criancas as repo_cri
from database import db, formatar_erro_pg
from database import frentes as repo_frentes
from ui.widgets import (
    BaseSectionPage,
    EntityCard,
    OptionalDateInput,
    PessoaSectionCard,
    field_block,
    formatar_data_br,
    make_form_section,
    make_scroll_area,
)


# =====================================================================
# Cartões inline de Membro Familiar dentro do Cadastro da Criança
# =====================================================================

class _NovoFamiliarRow(QFrame):
    """Cria um novo Membro Familiar (Pessoa + MembroFamiliar + Familia) direto na tela da criança."""

    def __init__(
        self,
        relacoes: List[Dict[str, Any]],
        on_remove: Callable[[QFrame], None],
        responsavel: bool = True,
    ) -> None:
        super().__init__()
        self.setObjectName("inlineRowCard")
        self.modo = "novo"

        v = QVBoxLayout(self)
        v.setContentsMargins(14, 12, 14, 12)
        v.setSpacing(8)

        head = QHBoxLayout()
        badge = QLabel("Novo Membro Familiar")
        badge.setObjectName("pillBadge")
        self.resp_chk = QCheckBox("Responsável legal")
        self.resp_chk.setChecked(responsavel)
        btn_rem = QPushButton("✕")
        btn_rem.setObjectName("smallDangerBtn")
        btn_rem.setFixedWidth(34)
        btn_rem.clicked.connect(lambda: on_remove(self))
        head.addWidget(badge)
        head.addStretch()
        head.addWidget(self.resp_chk)
        head.addWidget(btn_rem)
        v.addLayout(head)

        r1 = QHBoxLayout()
        r1.setSpacing(8)
        self.cpf = QLineEdit()
        self.cpf.setPlaceholderText("CPF *")
        self.nome = QLineEdit()
        self.nome.setPlaceholderText("Nome completo *")
        self.rel_combo = QComboBox()
        self.rel_combo.addItem("Relação *", None)
        for rel in relacoes:
            self.rel_combo.addItem(rel["tipo_relacao"], rel["id"])
        r1.addWidget(self.cpf, 2)
        r1.addWidget(self.nome, 3)
        r1.addWidget(self.rel_combo, 2)
        v.addLayout(r1)

        r2 = QHBoxLayout()
        r2.setSpacing(8)
        self.tel = QLineEdit()
        self.tel.setPlaceholderText("Telefone")
        self.email = QLineEdit()
        self.email.setPlaceholderText("E-mail")
        self.prof = QLineEdit()
        self.prof.setPlaceholderText("Profissão")
        self.esc = QLineEdit()
        self.esc.setPlaceholderText("Escolaridade")
        r2.addWidget(self.tel)
        r2.addWidget(self.email)
        r2.addWidget(self.prof)
        r2.addWidget(self.esc)
        v.addLayout(r2)

        r3 = QHBoxLayout()
        r3.setSpacing(10)
        self.sexo = QComboBox()
        self.sexo.addItem("Sexo (Opcional)", None)
        self.sexo.addItem("Feminino", "F")
        self.sexo.addItem("Masculino", "M")
        self.nasc = OptionalDateInput()
        self.mesmo_end = QCheckBox("Usar mesmo endereço da criança")
        self.mesmo_end.setChecked(True)
        r3.addWidget(self.sexo)
        r3.addWidget(self.nasc, 1)
        r3.addWidget(self.mesmo_end)
        v.addLayout(r3)

        self.end_box = QWidget()
        eh = QHBoxLayout(self.end_box)
        eh.setContentsMargins(0, 0, 0, 0)
        eh.setSpacing(6)
        self.cidade = QLineEdit()
        self.cidade.setPlaceholderText("Cidade")
        self.uf = QLineEdit()
        self.uf.setPlaceholderText("UF")
        self.uf.setMaximumWidth(56)
        self.bairro = QLineEdit()
        self.bairro.setPlaceholderText("Bairro")
        self.rua = QLineEdit()
        self.rua.setPlaceholderText("Rua")
        self.num = QLineEdit()
        self.num.setPlaceholderText("Nº")
        self.num.setMaximumWidth(64)
        self.cep = QLineEdit()
        self.cep.setPlaceholderText("CEP")
        self.cep.setMaximumWidth(95)
        for w in (self.cidade, self.uf, self.bairro, self.rua, self.num, self.cep):
            eh.addWidget(w)
        self.end_box.setVisible(False)
        self.mesmo_end.toggled.connect(lambda c: self.end_box.setVisible(not c))
        v.addWidget(self.end_box)

    def collect(self, idx: int, pessoa_crianca: Dict[str, Any]) -> Dict[str, Any]:
        cpf = self.cpf.text().strip()
        nome = self.nome.text().strip()
        rel = self.rel_combo.currentData()
        if not cpf:
            raise ValueError(f"Membro Familiar #{idx}: informe o CPF.")
        if not nome:
            raise ValueError(f"Membro Familiar #{idx}: informe o Nome.")
        if rel is None:
            raise ValueError(f"Membro Familiar #{idx}: selecione a Relação.")

        if self.mesmo_end.isChecked():
            end = {k: pessoa_crianca.get(k) for k in ("cidade", "estado", "bairro", "rua", "numero", "cep")}
        else:
            num_txt = self.num.text().strip()
            num_val = None
            if num_txt:
                try:
                    num_val = int(num_txt)
                except ValueError as exc:
                    raise ValueError(f"Membro Familiar #{idx}: número de endereço inválido.") from exc
            end = {
                "cidade": self.cidade.text().strip() or None,
                "estado": self.uf.text().strip() or None,
                "bairro": self.bairro.text().strip() or None,
                "rua": self.rua.text().strip() or None,
                "numero": num_val,
                "cep": self.cep.text().strip() or None,
            }

        return {
            "modo": "novo",
            "cpf_membrofamiliar": cpf,
            "pessoa": {
                "cpf": cpf,
                "nome": nome,
                "data_nascimento": self.nasc.get_value(),
                "sexo": self.sexo.currentData(),
                **end,
            },
            "membro": {
                "telefone": self.tel.text().strip() or None,
                "e_mail": self.email.text().strip() or None,
                "profissao": self.prof.text().strip() or None,
                "escolaridade": self.esc.text().strip() or None,
            },
            "relacao": rel,
            "responsavel": self.resp_chk.isChecked(),
        }


class _FamiliarExistenteRow(QFrame):
    """Vincula um Membro Familiar já cadastrado à Criança."""

    def __init__(
        self,
        membros: List[Dict[str, Any]],
        relacoes: List[Dict[str, Any]],
        on_remove: Callable[[QFrame], None],
        cpf_inicial: Any = None,
        rel_inicial: Any = None,
        responsavel: bool = False,
    ) -> None:
        super().__init__()
        self.setObjectName("inlineRowCard")
        self.modo = "existente"

        h = QHBoxLayout(self)
        h.setContentsMargins(12, 10, 12, 10)
        h.setSpacing(8)

        self.membro_combo = QComboBox()
        self.membro_combo.addItem("Selecione o membro familiar *", None)
        for m in membros:
            self.membro_combo.addItem(f"{m['nome']} ({m['cpf']})", m["cpf"])
        if cpf_inicial is not None:
            idx = self.membro_combo.findData(cpf_inicial)
            if idx >= 0:
                self.membro_combo.setCurrentIndex(idx)

        self.rel_combo = QComboBox()
        self.rel_combo.addItem("Relação *", None)
        for rel in relacoes:
            self.rel_combo.addItem(rel["tipo_relacao"], rel["id"])
        if rel_inicial is not None:
            idx = self.rel_combo.findData(rel_inicial)
            if idx >= 0:
                self.rel_combo.setCurrentIndex(idx)

        self.resp_chk = QCheckBox("Responsável")
        self.resp_chk.setChecked(responsavel)

        btn_rem = QPushButton("✕")
        btn_rem.setObjectName("smallDangerBtn")
        btn_rem.setFixedWidth(34)
        btn_rem.clicked.connect(lambda: on_remove(self))

        h.addWidget(self.membro_combo, 3)
        h.addWidget(self.rel_combo, 2)
        h.addWidget(self.resp_chk)
        h.addWidget(btn_rem)

    def collect(self, idx: int, _pessoa_crianca: Dict[str, Any]) -> Dict[str, Any]:
        cpf = self.membro_combo.currentData()
        rel = self.rel_combo.currentData()
        if not cpf:
            raise ValueError(f"Membro Familiar #{idx}: selecione o membro familiar.")
        if rel is None:
            raise ValueError(f"Membro Familiar #{idx}: selecione a relação.")
        return {
            "modo": "existente",
            "cpf_membrofamiliar": cpf,
            "relacao": rel,
            "responsavel": self.resp_chk.isChecked(),
        }


# =====================================================================
# Página Principal de Crianças / Membros Familiares / Relações
# =====================================================================

class CriancasPage(BaseSectionPage):
    def __init__(self, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self._active_tab = "criancas"
        self._criancas: List[Dict[str, Any]] = []
        self._membros: List[Dict[str, Any]] = []
        self._relacoes: List[Dict[str, Any]] = []
        self._frentes: List[Dict[str, Any]] = []
        self._editing_crianca_cpf: Optional[str] = None
        self._editing_membro_cpf: Optional[str] = None
        self._fam_rows: List[QFrame] = []
        self._mf_crianca_rows: List[tuple] = []

        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        self.stack = QStackedWidget()
        root.addWidget(self.stack)

        self._build_list_page()
        self.cri_form_host = QWidget()
        self.cri_form_outer = QVBoxLayout(self.cri_form_host)
        self.cri_form_outer.setContentsMargins(0, 0, 0, 0)
        self.stack.addWidget(self.cri_form_host)

        self.mf_form_host = QWidget()
        self.mf_form_outer = QVBoxLayout(self.mf_form_host)
        self.mf_form_outer.setContentsMargins(0, 0, 0, 0)
        self.stack.addWidget(self.mf_form_host)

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
        title = QLabel("Crianças")
        title.setObjectName("pageTitle")
        self.count_lbl = QLabel("Total: 0")
        self.count_lbl.setObjectName("countLabel")

        btn_refresh = QPushButton("↻")
        btn_refresh.setFixedSize(36, 36)
        btn_refresh.clicked.connect(self.refresh_data)

        self.add_btn = QPushButton("+ Nova Criança")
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

        # Sub-abas: Crianças | Membros Familiares | Relações
        tabs_row = QHBoxLayout()
        tabs_row.setSpacing(8)
        self.tab_cri = QPushButton("Crianças")
        self.tab_mf = QPushButton("Membros Familiares")
        self.tab_rel = QPushButton("Relações Familiares")
        for btn, key in (
            (self.tab_cri, "criancas"),
            (self.tab_mf, "membros"),
            (self.tab_rel, "relacoes"),
        ):
            btn.setObjectName("subTabBtn")
            btn.setCursor(Qt.PointingHandCursor)
            btn.clicked.connect(lambda _=False, k=key: self._switch_tab(k))
            tabs_row.addWidget(btn)
        tabs_row.addStretch()
        lay.addLayout(tabs_row)

        # Barra de filtros fiel à Foto 3 (Nome, Sexo, Tam. blusa, Frente)
        filters = QHBoxLayout()
        filters.setSpacing(10)
        self.search_edit = QLineEdit()
        self.search_edit.setPlaceholderText("Nome ou CPF...")
        self.search_edit.setClearButtonEnabled(True)
        self.search_edit.textChanged.connect(self._render_cards)

        self.sexo_filter = QComboBox()
        self.sexo_filter.addItem("Sexo", None)
        self.sexo_filter.addItem("Feminino", "F")
        self.sexo_filter.addItem("Masculino", "M")
        self.sexo_filter.currentIndexChanged.connect(self._render_cards)

        self.tam_filter = QComboBox()
        self.tam_filter.currentIndexChanged.connect(self._render_cards)

        self.frente_filter = QComboBox()
        self.frente_filter.currentIndexChanged.connect(self._render_cards)

        filters.addWidget(self.search_edit, 3)
        filters.addWidget(self.sexo_filter, 1)
        filters.addWidget(self.tam_filter, 1)
        filters.addWidget(self.frente_filter, 2)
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

    def _switch_tab(self, tab: str) -> None:
        self._active_tab = tab
        self._update_tab_styles()
        self._render_cards()

    def _update_tab_styles(self) -> None:
        for btn, key in (
            (self.tab_cri, "criancas"),
            (self.tab_mf, "membros"),
            (self.tab_rel, "relacoes"),
        ):
            btn.setProperty("active", "true" if self._active_tab == key else "false")
            btn.style().unpolish(btn)
            btn.style().polish(btn)

        labels = {
            "criancas": "+ Nova Criança",
            "membros": "+ Novo Membro Familiar",
            "relacoes": "+ Nova Relação",
        }
        self.add_btn.setText(labels[self._active_tab])
        is_cri = self._active_tab == "criancas"
        self.sexo_filter.setVisible(is_cri)
        self.tam_filter.setVisible(is_cri)
        self.frente_filter.setVisible(is_cri)

    def refresh_data(self) -> None:
        try:
            self._criancas = repo_cri.listar_criancas()
            self._membros = repo_cri.listar_membros_familiares()
            self._relacoes = repo_frentes.listar_relacoes()
            self._frentes = repo_frentes.listar_frentes()
        except Exception as exc:
            QMessageBox.critical(self, "Erro ao carregar Crianças", formatar_erro_pg(exc))
            return

        self.tam_filter.blockSignals(True)
        self.tam_filter.clear()
        self.tam_filter.addItem("Tam. blusa", None)
        for t in db.valores_enum("tam_cima_enum"):
            self.tam_filter.addItem(t, t)
        self.tam_filter.blockSignals(False)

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

        if self._active_tab == "relacoes":
            rels = [r for r in self._relacoes if not q or q in r["tipo_relacao"].lower()]
            self.count_lbl.setText(f"Total: {len(rels)}")
            if not rels:
                lbl = QLabel("Nenhuma relação cadastrada (ex: Mãe, Pai, Avó).")
                lbl.setObjectName("muted")
                lbl.setAlignment(Qt.AlignCenter)
                self.cards_grid.addWidget(lbl, 0, 0, 1, 2)
                return
            for idx, rel in enumerate(rels):
                card = EntityCard(
                    titulo=rel["tipo_relacao"],
                    subtitulo=f"Tipo de vínculo #{rel['id']}",
                    icone_emoji="👨‍👩‍👧",
                    on_edit=lambda _=False, r=rel: self._edit_relacao(r),
                    on_delete=lambda _=False, r=rel: self._delete_relacao(r),
                )
                self.cards_grid.addWidget(card, idx // 2, idx % 2)
            return

        if self._active_tab == "membros":
            mfs = [
                m
                for m in self._membros
                if not q
                or q in str(m.get("nome") or "").lower()
                or q in str(m.get("cpf") or "").lower()
                or q in str(m.get("telefone") or "").lower()
            ]
            self.count_lbl.setText(f"Total: {len(mfs)}")
            if not mfs:
                lbl = QLabel("Nenhum membro familiar cadastrado.")
                lbl.setObjectName("muted")
                lbl.setAlignment(Qt.AlignCenter)
                self.cards_grid.addWidget(lbl, 0, 0, 1, 2)
                return
            for idx, mf in enumerate(mfs):
                cont = [p for p in (mf.get("telefone"), mf.get("e_mail"), mf.get("profissao")) if p]
                card = EntityCard(
                    titulo=mf["nome"],
                    subtitulo=f"CPF: {mf['cpf']} · {mf.get('total_criancas', 0)} criança(s) vinculada(s)",
                    detalhes=" · ".join(cont),
                    icone_emoji="👤",
                    on_edit=lambda _=False, m=mf: self._open_membro_form(m),
                    on_delete=lambda _=False, m=mf: self._delete_membro(m),
                )
                self.cards_grid.addWidget(card, idx // 2, idx % 2)
            return

        # Aba principal: Crianças (estilo Foto 3)
        sx = self.sexo_filter.currentData()
        tm = self.tam_filter.currentData()
        fr = self.frente_filter.currentData()
        itens = []
        for c in self._criancas:
            if sx and (c.get("sexo") or "").strip().upper() != sx:
                continue
            if tm and c.get("tam_cima") != tm:
                continue
            if fr is not None and c.get("id_frente") != fr:
                continue
            if q and not (
                q in str(c.get("nome") or "").lower()
                or q in str(c.get("cpf") or "").lower()
                or q in str(c.get("escola") or "").lower()
            ):
                continue
            itens.append(c)

        self.count_lbl.setText(f"Total: {len(itens)}")
        if not itens:
            lbl = QLabel("Nenhuma criança encontrada.")
            lbl.setObjectName("muted")
            lbl.setAlignment(Qt.AlignCenter)
            self.cards_grid.addWidget(lbl, 0, 0, 1, 2)
            return

        for idx, c in enumerate(itens):
            badges = []
            if c.get("nome_frente"):
                badges.append((f"Frente: {c['nome_frente']}", "pillBadge"))
            if c.get("tam_cima"):
                badges.append((f"Blusa {c['tam_cima']}", "pillAmber"))
            if c.get("tam_calcado"):
                badges.append((f"Calçado {c['tam_calcado']}", "pillGreen"))

            det = f"👨‍👩‍👧 {c.get('total_familiares', 0)} familiar(es)"
            if c.get("escola"):
                det += f" · Escola: {c['escola']}"

            card = EntityCard(
                titulo=c["nome"],
                subtitulo=f"📅 {formatar_data_br(c.get('data_nascimento'))} · CPF: {c['cpf']}",
                detalhes=det,
                icone_emoji="🧒",
                badges=badges,
                on_edit=lambda _=False, it=c: self._open_crianca_form(it),
                on_delete=lambda _=False, it=c: self._delete_crianca(it),
            )
            self.cards_grid.addWidget(card, idx // 2, idx % 2)

    def _on_add_clicked(self) -> None:
        if self._active_tab == "relacoes":
            self._add_relacao()
        elif self._active_tab == "membros":
            if not self._criancas:
                QMessageBox.warning(
                    self,
                    "Pré-requisito",
                    "Não é possível cadastrar Membro Familiar sem pelo menos 1 Criança cadastrada.",
                )
                self._switch_tab("criancas")
                return
            if not self._relacoes:
                QMessageBox.warning(self, "Pré-requisito", "Cadastre pelo menos 1 Relação Familiar primeiro.")
                self._switch_tab("relacoes")
                return
            self._open_membro_form(None)
        else:
            if not self._frentes:
                QMessageBox.warning(self, "Pré-requisito", "Cadastre pelo menos 1 Frente antes de cadastrar crianças.")
                self.navigate_to.emit("frentes")
                return
            if not self._relacoes:
                QMessageBox.warning(
                    self,
                    "Pré-requisito",
                    "Cadastre pelo menos 1 tipo de Relação Familiar (ex: Mãe, Pai) antes de cadastrar crianças.",
                )
                self._switch_tab("relacoes")
                return
            self._open_crianca_form(None)

    # ---------------- Relações ----------------

    def _add_relacao(self) -> None:
        txt, ok = QInputDialog.getText(self, "Nova Relação Familiar", "Tipo de relação (ex: Mãe, Pai, Avó):")
        if not ok or not txt.strip():
            return
        try:
            repo_frentes.criar_relacao(txt.strip())
            self.status_message.emit(f"Relação '{txt.strip()}' cadastrada.")
            self.refresh_data()
        except Exception as exc:
            QMessageBox.critical(self, "Erro", formatar_erro_pg(exc))

    def _edit_relacao(self, rel: Dict[str, Any]) -> None:
        txt, ok = QInputDialog.getText(self, "Editar Relação", "Tipo de relação:", text=rel["tipo_relacao"])
        if not ok or not txt.strip():
            return
        try:
            repo_frentes.atualizar_relacao(int(rel["id"]), txt.strip())
            self.refresh_data()
        except Exception as exc:
            QMessageBox.critical(self, "Erro", formatar_erro_pg(exc))

    def _delete_relacao(self, rel: Dict[str, Any]) -> None:
        if QMessageBox.question(self, "Excluir", f"Excluir relação '{rel['tipo_relacao']}'?", QMessageBox.Yes | QMessageBox.No) != QMessageBox.Yes:
            return
        try:
            repo_frentes.excluir_relacao(int(rel["id"]))
            self.refresh_data()
        except Exception as exc:
            QMessageBox.critical(self, "Erro ao excluir", formatar_erro_pg(exc))

    # ---------------- Formulário de Criança (Foto 2) ----------------

    def _open_crianca_form(self, item: Optional[Dict[str, Any]]) -> None:
        self._editing_crianca_cpf = item["cpf"] if item else None
        editando = item is not None
        self._fam_rows = []

        while self.cri_form_outer.count():
            w = self.cri_form_outer.takeAt(0).widget()
            if w:
                w.deleteLater()

        inner = QWidget()
        cv = QVBoxLayout(inner)
        cv.setContentsMargins(32, 24, 32, 32)
        cv.setAlignment(Qt.AlignTop | Qt.AlignHCenter)

        wrap = QWidget()
        wrap.setMaximumWidth(880)
        wrap.setMinimumWidth(660)
        v = QVBoxLayout(wrap)
        v.setContentsMargins(0, 0, 0, 0)
        v.setSpacing(16)

        back_btn = QPushButton("← Voltar para Crianças")
        back_btn.setObjectName("ghostBlueBtn")
        back_btn.clicked.connect(self.leave_form)
        title = QLabel("Editar criança" if editando else "Cadastro da criança")
        title.setObjectName("pageTitle")
        v.addWidget(back_btn, 0, Qt.AlignLeft)
        v.addWidget(title)

        # Seção 1: Dados pessoais
        self.cri_pessoa_card = PessoaSectionCard(initial=item, editando=editando)
        v.addWidget(self.cri_pessoa_card)

        # Seção 2: Dados específicos da criança
        sec2, s2_lay = make_form_section("Dados da criança")
        g = QGridLayout()
        g.setHorizontalSpacing(14)
        g.setVerticalSpacing(12)
        d = item or {}

        self.cri_frente = QComboBox()
        self.cri_frente.addItem("Selecione a frente...", None)
        for f in self._frentes:
            self.cri_frente.addItem(f["nome"], f["id"])
        if d.get("id_frente") is not None:
            idx = self.cri_frente.findData(d["id_frente"])
            if idx >= 0:
                self.cri_frente.setCurrentIndex(idx)
        elif len(self._frentes) == 1:
            self.cri_frente.setCurrentIndex(1)

        self.cri_esc = QLineEdit(str(d.get("grau_escolaridade") or ""))
        self.cri_esc.setPlaceholderText("Ex: 5º ano Fundamental")
        self.cri_escola = QLineEdit(str(d.get("escola") or ""))
        self.cri_escola.setPlaceholderText("Nome da escola")
        self.cri_nat = QLineEdit(str(d.get("naturalidade") or ""))
        self.cri_nat.setPlaceholderText("Cidade / Estado de origem")
        self.cri_restr = QLineEdit(str(d.get("restricao_alimentar") or ""))
        self.cri_restr.setPlaceholderText("Alergias ou restrições (opcional)")

        self.cri_tam_cima = QComboBox()
        self.cri_tam_cima.addItem("Selecione uma opção", None)
        for t in db.valores_enum("tam_cima_enum"):
            self.cri_tam_cima.addItem(t, t)
        if d.get("tam_cima"):
            idx = self.cri_tam_cima.findData(d["tam_cima"])
            if idx >= 0:
                self.cri_tam_cima.setCurrentIndex(idx)

        self.cri_tam_baixo = QLineEdit("" if d.get("tam_baixo") is None else str(d["tam_baixo"]))
        self.cri_tam_baixo.setPlaceholderText("Ex: 10, 12, 36")
        self.cri_calcado = QLineEdit("" if d.get("tam_calcado") is None else str(d["tam_calcado"]))
        self.cri_calcado.setPlaceholderText("Ex: 32")
        self.cri_def = QLineEdit(str(d.get("deficiencia_fisica_intelectual") or ""))
        self.cri_def.setPlaceholderText("Opcional")
        self.cri_prog = QLineEdit(str(d.get("programa_governamental") or ""))
        self.cri_prog.setPlaceholderText("Ex: Bolsa Família (opcional)")

        g.addWidget(field_block("Frente *", self.cri_frente), 0, 0)
        g.addWidget(field_block("Escolaridade", self.cri_esc), 0, 1)
        g.addWidget(field_block("Nome da escola", self.cri_escola), 1, 0)
        g.addWidget(field_block("Naturalidade", self.cri_nat), 1, 1)
        g.addWidget(field_block("Tamanho de blusa/vestido", self.cri_tam_cima), 2, 0)
        g.addWidget(field_block("Tamanho de calça/saia (nº)", self.cri_tam_baixo), 2, 1)
        g.addWidget(field_block("Nº do calçado", self.cri_calcado), 3, 0)
        g.addWidget(field_block("Restrição alimentar", self.cri_restr), 3, 1)
        g.addWidget(field_block("Deficiência física/intelectual", self.cri_def), 4, 0)
        g.addWidget(field_block("Programa governamental", self.cri_prog), 4, 1)
        s2_lay.addLayout(g)
        v.addWidget(sec2)

        # Seção 3: Membros Familiares (>= 1 obrigatório)
        sec3, s3_lay = make_form_section("Membros familiares (obrigatório pelo menos 1)")
        f_head = QHBoxLayout()
        f_info = QLabel("Crie novos membros familiares aqui mesmo ou vincule familiares já cadastrados.")
        f_info.setObjectName("muted")
        btn_new_mf = QPushButton("+ Novo Membro Familiar")
        btn_new_mf.setObjectName("primaryBtn")
        btn_new_mf.clicked.connect(lambda: self._add_fam_novo(False))
        btn_link_mf = QPushButton("+ Vincular Existente")
        btn_link_mf.setEnabled(bool(self._membros))
        btn_link_mf.clicked.connect(lambda: self._add_fam_existente())
        f_head.addWidget(f_info, 1)
        f_head.addWidget(btn_new_mf)
        f_head.addWidget(btn_link_mf)
        s3_lay.addLayout(f_head)

        self.fam_list_layout = QVBoxLayout()
        self.fam_list_layout.setSpacing(10)
        s3_lay.addLayout(self.fam_list_layout)
        v.addWidget(sec3)

        if editando and self._editing_crianca_cpf:
            existentes = repo_cri.listar_familia_da_crianca(self._editing_crianca_cpf)
            if existentes:
                for ex in existentes:
                    self._add_fam_existente(
                        cpf=ex["cpf_membrofamiliar"],
                        rel=ex["relacao"],
                        resp=bool(ex.get("responsavel", False)),
                    )
            else:
                self._add_fam_novo(True)
        else:
            self._add_fam_novo(True)

        btns = QHBoxLayout()
        btns.addStretch()
        c_btn = QPushButton("Cancelar")
        c_btn.clicked.connect(self.leave_form)
        s_btn = QPushButton("Salvar Criança")
        s_btn.setObjectName("primaryBtn")
        s_btn.clicked.connect(self._save_crianca)
        btns.addWidget(c_btn)
        btns.addWidget(s_btn)
        v.addLayout(btns)

        cv.addWidget(wrap)
        self.cri_form_outer.addWidget(make_scroll_area(inner))
        self.stack.setCurrentIndex(1)

    def _add_fam_novo(self, responsavel: bool = False) -> None:
        row = _NovoFamiliarRow(self._relacoes, self._remove_fam_row, responsavel=responsavel)
        self._fam_rows.append(row)
        self.fam_list_layout.addWidget(row)

    def _add_fam_existente(self, cpf: Any = None, rel: Any = None, resp: bool = False) -> None:
        row = _FamiliarExistenteRow(
            self._membros, self._relacoes, self._remove_fam_row, cpf, rel, resp
        )
        self._fam_rows.append(row)
        self.fam_list_layout.addWidget(row)

    def _remove_fam_row(self, card: QFrame) -> None:
        self._fam_rows = [r for r in self._fam_rows if r is not card]
        card.setParent(None)
        card.deleteLater()

    def _save_crianca(self) -> None:
        try:
            dados_pessoa = self.cri_pessoa_card.collect()
            id_frente = self.cri_frente.currentData()
            if id_frente is None:
                raise ValueError("Selecione a Frente da criança (obrigatório).")

            def _opt_int(edit: QLineEdit, nome: str) -> Optional[int]:
                t = edit.text().strip()
                if not t:
                    return None
                try:
                    return int(t)
                except ValueError as exc:
                    raise ValueError(f"O campo '{nome}' deve ser um número inteiro.") from exc

            dados_crianca = {
                "id_frente": id_frente,
                "grau_escolaridade": self.cri_esc.text().strip() or None,
                "escola": self.cri_escola.text().strip() or None,
                "naturalidade": self.cri_nat.text().strip() or None,
                "restricao_alimentar": self.cri_restr.text().strip() or None,
                "tam_cima": self.cri_tam_cima.currentData(),
                "tam_baixo": _opt_int(self.cri_tam_baixo, "Tamanho de calça/saia"),
                "tam_calcado": _opt_int(self.cri_calcado, "Nº do calçado"),
                "deficiencia_fisica_intelectual": self.cri_def.text().strip() or None,
                "programa_governamental": self.cri_prog.text().strip() or None,
            }

            if not self._fam_rows:
                raise ValueError("Informe pelo menos 1 Membro Familiar para a criança.")

            familiares = []
            cpfs_vistos = set()
            for idx, row in enumerate(self._fam_rows, start=1):
                entry = row.collect(idx, dados_pessoa)
                cpf_m = entry["cpf_membrofamiliar"]
                if cpf_m == dados_pessoa["cpf"]:
                    raise ValueError(f"Membro Familiar #{idx}: CPF não pode ser igual ao da criança.")
                if cpf_m in cpfs_vistos:
                    raise ValueError(f"Membro Familiar #{idx}: CPF '{cpf_m}' duplicado.")
                cpfs_vistos.add(cpf_m)
                familiares.append(entry)

            repo_cri.salvar_crianca(
                dados_pessoa,
                dados_crianca,
                familiares,
                editando=(self._editing_crianca_cpf is not None),
            )
            self.status_message.emit(f"Criança '{dados_pessoa['nome']}' salva com {len(familiares)} familiar(es).")
            self.leave_form()
            self.refresh_data()
        except Exception as exc:
            QMessageBox.critical(self, "Erro ao salvar Criança", formatar_erro_pg(exc))

    def _delete_crianca(self, item: Dict[str, Any]) -> None:
        if (
            QMessageBox.question(
                self,
                "Excluir Criança",
                f"Deseja excluir '{item['nome']}' (CPF {item['cpf']})?\n"
                "O registro correspondente em Pessoa também será removido.",
                QMessageBox.Yes | QMessageBox.No,
            )
            != QMessageBox.Yes
        ):
            return
        try:
            repo_cri.excluir_crianca(item["cpf"])
            self.status_message.emit(f"Criança '{item['nome']}' excluída.")
            self.refresh_data()
        except Exception as exc:
            QMessageBox.critical(self, "Erro ao excluir", formatar_erro_pg(exc))

    # ---------------- Formulário de Membro Familiar (separado) ----------------

    def _open_membro_form(self, item: Optional[Dict[str, Any]]) -> None:
        self._editing_membro_cpf = item["cpf"] if item else None
        editando = item is not None
        self._mf_crianca_rows = []

        while self.mf_form_outer.count():
            w = self.mf_form_outer.takeAt(0).widget()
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

        back_btn = QPushButton("← Voltar para Membros Familiares")
        back_btn.setObjectName("ghostBlueBtn")
        back_btn.clicked.connect(self.leave_form)
        title = QLabel("Editar Membro Familiar" if editando else "Cadastro de Membro Familiar")
        title.setObjectName("pageTitle")
        v.addWidget(back_btn, 0, Qt.AlignLeft)
        v.addWidget(title)

        self.mf_pessoa_card = PessoaSectionCard(initial=item, editando=editando)
        v.addWidget(self.mf_pessoa_card)

        sec2, s2_lay = make_form_section("Dados complementares")
        g = QGridLayout()
        g.setHorizontalSpacing(14)
        g.setVerticalSpacing(12)
        d = item or {}
        self.mf_tel = QLineEdit(str(d.get("telefone") or ""))
        self.mf_email = QLineEdit(str(d.get("e_mail") or ""))
        self.mf_prof = QLineEdit(str(d.get("profissao") or ""))
        self.mf_esc = QLineEdit(str(d.get("escolaridade") or ""))
        g.addWidget(field_block("Telefone", self.mf_tel), 0, 0)
        g.addWidget(field_block("E-mail", self.mf_email), 0, 1)
        g.addWidget(field_block("Profissão", self.mf_prof), 1, 0)
        g.addWidget(field_block("Escolaridade", self.mf_esc), 1, 1)
        s2_lay.addLayout(g)
        v.addWidget(sec2)

        sec3, s3_lay = make_form_section("Crianças vinculadas (obrigatório pelo menos 1)")
        c_head = QHBoxLayout()
        c_info = QLabel("Não pode existir Membro Familiar sem vínculo com pelo menos 1 Criança.")
        c_info.setObjectName("muted")
        btn_add_c = QPushButton("+ Vincular Criança")
        btn_add_c.setObjectName("primaryBtn")
        btn_add_c.clicked.connect(lambda: self._add_mf_crianca_row())
        c_head.addWidget(c_info, 1)
        c_head.addWidget(btn_add_c)
        s3_lay.addLayout(c_head)

        self.mf_cri_layout = QVBoxLayout()
        self.mf_cri_layout.setSpacing(8)
        s3_lay.addLayout(self.mf_cri_layout)
        v.addWidget(sec3)

        if editando and self._editing_membro_cpf:
            links = repo_cri.listar_criancas_do_membro(self._editing_membro_cpf)
            if links:
                for lk in links:
                    self._add_mf_crianca_row(lk["cpf_crianca"], lk["relacao"], bool(lk.get("responsavel")))
            else:
                self._add_mf_crianca_row(resp=True)
        else:
            self._add_mf_crianca_row(resp=True)

        btns = QHBoxLayout()
        btns.addStretch()
        c_btn = QPushButton("Cancelar")
        c_btn.clicked.connect(self.leave_form)
        s_btn = QPushButton("Salvar Membro Familiar")
        s_btn.setObjectName("primaryBtn")
        s_btn.clicked.connect(self._save_membro)
        btns.addWidget(c_btn)
        btns.addWidget(s_btn)
        v.addLayout(btns)

        cv.addWidget(wrap)
        self.mf_form_outer.addWidget(make_scroll_area(inner))
        self.stack.setCurrentIndex(2)

    def _add_mf_crianca_row(self, cpf_c: Any = None, rel: Any = None, resp: bool = False) -> None:
        card = QFrame()
        card.setObjectName("inlineRowCard")
        h = QHBoxLayout(card)
        h.setContentsMargins(12, 10, 12, 10)
        h.setSpacing(8)

        c_combo = QComboBox()
        c_combo.addItem("Selecione a criança *", None)
        for c in self._criancas:
            c_combo.addItem(f"{c['nome']} ({c['cpf']})", c["cpf"])
        if cpf_c is not None:
            idx = c_combo.findData(cpf_c)
            if idx >= 0:
                c_combo.setCurrentIndex(idx)

        r_combo = QComboBox()
        r_combo.addItem("Relação *", None)
        for r in self._relacoes:
            r_combo.addItem(r["tipo_relacao"], r["id"])
        if rel is not None:
            idx = r_combo.findData(rel)
            if idx >= 0:
                r_combo.setCurrentIndex(idx)

        chk = QCheckBox("Responsável")
        chk.setChecked(resp)

        btn_rem = QPushButton("✕")
        btn_rem.setObjectName("smallDangerBtn")
        btn_rem.setFixedWidth(34)
        btn_rem.clicked.connect(lambda: self._remove_mf_crianca_row(card))

        h.addWidget(c_combo, 3)
        h.addWidget(r_combo, 2)
        h.addWidget(chk)
        h.addWidget(btn_rem)

        self._mf_crianca_rows.append((card, c_combo, r_combo, chk))
        self.mf_cri_layout.addWidget(card)

    def _remove_mf_crianca_row(self, card: QFrame) -> None:
        self._mf_crianca_rows = [r for r in self._mf_crianca_rows if r[0] is not card]
        card.setParent(None)
        card.deleteLater()

    def _save_membro(self) -> None:
        try:
            dados_pessoa = self.mf_pessoa_card.collect()
            dados_mf = {
                "telefone": self.mf_tel.text().strip() or None,
                "e_mail": self.mf_email.text().strip() or None,
                "profissao": self.mf_prof.text().strip() or None,
                "escolaridade": self.mf_esc.text().strip() or None,
            }
            if not self._mf_crianca_rows:
                raise ValueError("Vincule pelo menos 1 Criança ao Membro Familiar.")
            links = []
            vistas = set()
            for idx, (_, c_combo, r_combo, chk) in enumerate(self._mf_crianca_rows, start=1):
                cpf_c = c_combo.currentData()
                rel = r_combo.currentData()
                if not cpf_c:
                    raise ValueError(f"Vínculo #{idx}: selecione uma criança.")
                if rel is None:
                    raise ValueError(f"Vínculo #{idx}: selecione a relação.")
                if cpf_c == dados_pessoa["cpf"]:
                    raise ValueError(f"Vínculo #{idx}: CPF igual ao da criança.")
                if cpf_c in vistas:
                    raise ValueError(f"Vínculo #{idx}: criança duplicada.")
                vistas.add(cpf_c)
                links.append({"cpf_crianca": cpf_c, "relacao": rel, "responsavel": chk.isChecked()})

            repo_cri.salvar_membro_familiar(
                dados_pessoa, dados_mf, links, editando=(self._editing_membro_cpf is not None)
            )
            self.status_message.emit(f"Membro Familiar '{dados_pessoa['nome']}' salvo.")
            self.leave_form()
            self.refresh_data()
        except Exception as exc:
            QMessageBox.critical(self, "Erro ao salvar Membro Familiar", formatar_erro_pg(exc))

    def _delete_membro(self, item: Dict[str, Any]) -> None:
        if (
            QMessageBox.question(
                self,
                "Excluir Membro Familiar",
                f"Excluir '{item['nome']}' (CPF {item['cpf']})?\nO registro em Pessoa também será removido.",
                QMessageBox.Yes | QMessageBox.No,
            )
            != QMessageBox.Yes
        ):
            return
        try:
            repo_cri.excluir_membro_familiar(item["cpf"])
            self.status_message.emit(f"Membro Familiar '{item['nome']}' excluído.")
            self.refresh_data()
        except Exception as exc:
            QMessageBox.critical(self, "Erro ao excluir", formatar_erro_pg(exc))
