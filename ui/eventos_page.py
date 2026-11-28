"""Página de Eventos com gestão integrada de Voluntários, Pauta (Crianças) e Despesas."""

from __future__ import annotations

import datetime
from decimal import Decimal, InvalidOperation
from typing import Any, Dict, List, Optional

from PyQt5.QtCore import QDate, QDateTime, Qt, QTime
from PyQt5.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDateTimeEdit,
    QFileDialog,
    QFrame,
    QGridLayout,
    QHBoxLayout,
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
from database import eventos as repo_ev
from database import frentes as repo_frentes
from database import voluntarios as repo_vol
from ui.widgets import (
    BaseSectionPage,
    DateTimeInput,
    EntityCard,
    field_block,
    formatar_data_br,
    make_form_section,
    make_scroll_area,
)


class EventosPage(BaseSectionPage):
    def __init__(self, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self._items: List[Dict[str, Any]] = []
        self._frentes: List[Dict[str, Any]] = []
        self._voluntarios: List[Dict[str, Any]] = []
        self._criancas: List[Dict[str, Any]] = []
        self._categorias: List[Dict[str, Any]] = []
        self._imagens: List[Dict[str, Any]] = []
        self._editing_id: Optional[int] = None

        self._vol_rows: List[tuple] = []
        self._pauta_rows: List[tuple] = []
        self._desp_rows: List[tuple] = []

        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        self.stack = QStackedWidget()
        root.addWidget(self.stack)

        self._build_list_page()
        self.form_host = QWidget()
        self.form_outer = QVBoxLayout(self.form_host)
        self.form_outer.setContentsMargins(0, 0, 0, 0)
        self.stack.addWidget(self.form_host)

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
        title = QLabel("Eventos")
        title.setObjectName("pageTitle")
        self.count_lbl = QLabel("Total: 0")
        self.count_lbl.setObjectName("countLabel")

        btn_refresh = QPushButton("↻")
        btn_refresh.setFixedSize(36, 36)
        btn_refresh.clicked.connect(self.refresh_data)

        btn_add = QPushButton("+ Novo Evento")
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
        self.search_edit = QLineEdit()
        self.search_edit.setPlaceholderText("Buscar evento por nome, programação ou cidade...")
        self.search_edit.setClearButtonEnabled(True)
        self.search_edit.textChanged.connect(self._render_cards)

        self.frente_filter = QComboBox()
        self.frente_filter.setMinimumWidth(190)
        self.frente_filter.currentIndexChanged.connect(self._render_cards)

        filters.addWidget(self.search_edit, 2)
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

    def refresh_data(self) -> None:
        try:
            self._items = repo_ev.listar_eventos()
            self._frentes = repo_frentes.listar_frentes()
            self._voluntarios = repo_vol.listar_voluntarios()
            self._criancas = repo_cri.listar_criancas()
            self._categorias = repo_frentes.listar_categorias_despesa()
            self._imagens = repo_frentes.listar_imagens()
        except Exception as exc:
            QMessageBox.critical(self, "Erro ao carregar Eventos", formatar_erro_pg(exc))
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

        q = self.search_edit.text().strip().lower()
        f_sel = self.frente_filter.currentData()
        filtrados = [
            e
            for e in self._items
            if (f_sel is None or e.get("id_frente") == f_sel)
            and (
                not q
                or q in str(e.get("nome") or "").lower()
                or q in str(e.get("programacao") or "").lower()
                or q in str(e.get("cidade") or "").lower()
            )
        ]
        self.count_lbl.setText(f"Total: {len(filtrados)}")

        if not filtrados:
            lbl = QLabel("Nenhum evento encontrado.")
            lbl.setObjectName("muted")
            lbl.setAlignment(Qt.AlignCenter)
            self.cards_grid.addWidget(lbl, 0, 0, 1, 2)
            return

        for idx, e in enumerate(filtrados):
            badges = [
                (f"🤝 {e.get('total_voluntarios', 0)} vol.", "pillBadge"),
                (f"🧒 {e.get('total_criancas', 0)} pauta", "pillGreen"),
                (f"💸 {e.get('total_despesas', 0)} desp.", "pillAmber"),
            ]
            if e.get("especial"):
                badges.insert(0, ("⭐ Especial", "pillRed"))

            card = EntityCard(
                titulo=e["nome"],
                subtitulo=f"📅 {formatar_data_br(e.get('data_hora'))} · Frente: {e.get('nome_frente') or '—'}",
                detalhes=str(e.get("programacao") or ""),
                icone_emoji="🎉",
                badges=badges,
                on_edit=lambda _=False, it=e: self._open_form(it),
                on_delete=lambda _=False, it=e: self._delete(it),
            )
            self.cards_grid.addWidget(card, idx // 2, idx % 2)

    def _on_add_clicked(self) -> None:
        if not self._frentes:
            QMessageBox.warning(self, "Pré-requisito", "Cadastre pelo menos 1 Frente antes de criar eventos.")
            self.navigate_to.emit("frentes")
            return
        self._open_form(None)

    def _open_form(self, item: Optional[Dict[str, Any]]) -> None:
        self._editing_id = int(item["id"]) if item else None
        self._vol_rows = []
        self._pauta_rows = []
        self._desp_rows = []

        while self.form_outer.count():
            w = self.form_outer.takeAt(0).widget()
            if w:
                w.deleteLater()

        inner = QWidget()
        cv = QVBoxLayout(inner)
        cv.setContentsMargins(32, 24, 32, 32)
        cv.setAlignment(Qt.AlignTop | Qt.AlignHCenter)

        wrap = QWidget()
        wrap.setMaximumWidth(900)
        wrap.setMinimumWidth(660)
        v = QVBoxLayout(wrap)
        v.setContentsMargins(0, 0, 0, 0)
        v.setSpacing(16)

        back_btn = QPushButton("← Voltar para Eventos")
        back_btn.setObjectName("ghostBlueBtn")
        back_btn.clicked.connect(self.leave_form)
        title = QLabel("Editar Evento" if item else "Cadastro de Evento")
        title.setObjectName("pageTitle")
        v.addWidget(back_btn, 0, Qt.AlignLeft)
        v.addWidget(title)

        # Seção 1: Dados do Evento
        sec1, s1_lay = make_form_section("Dados do evento")
        g = QGridLayout()
        g.setHorizontalSpacing(14)
        g.setVerticalSpacing(12)
        d = item or {}

        self.ev_nome = QLineEdit(str(d.get("nome") or ""))
        self.ev_nome.setPlaceholderText("Ex: Festa do Dia das Crianças")
        self.ev_frente = QComboBox()
        self.ev_frente.addItem("Selecione a frente...", None)
        for f in self._frentes:
            self.ev_frente.addItem(f["nome"], f["id"])
        if d.get("id_frente") is not None:
            idx = self.ev_frente.findData(d["id_frente"])
            if idx >= 0:
                self.ev_frente.setCurrentIndex(idx)
        elif len(self._frentes) == 1:
            self.ev_frente.setCurrentIndex(1)

        self.ev_data = DateTimeInput(initial=d.get("data_hora"), optional=True)
        self.ev_especial = QCheckBox("Evento especial")
        self.ev_especial.setChecked(bool(d.get("especial", False)))
        self.ev_prog = QLineEdit(str(d.get("programacao") or ""))
        self.ev_prog.setPlaceholderText("Programação / atividades (opcional)")

        # Imagem opcional (escolher existente ou enviar nova)
        img_row = QHBoxLayout()
        img_row.setSpacing(8)
        self.ev_img_combo = QComboBox()
        self.ev_img_combo.addItem("Sem imagem", None)
        for im in self._imagens:
            kb = im["tamanho_bytes"] / 1024.0
            self.ev_img_combo.addItem(f"Imagem #{im['id']} ({kb:.1f} KB)", im["id"])
        if d.get("id_imagem") is not None:
            idx = self.ev_img_combo.findData(d["id_imagem"])
            if idx >= 0:
                self.ev_img_combo.setCurrentIndex(idx)
        btn_up_img = QPushButton("Enviar nova...")
        btn_up_img.clicked.connect(self._upload_nova_imagem)
        img_wrap = QWidget()
        img_row.setContentsMargins(0, 0, 0, 0)
        img_row.addWidget(self.ev_img_combo, 1)
        img_row.addWidget(btn_up_img)
        img_wrap.setLayout(img_row)

        self.ev_rua = QLineEdit(str(d.get("rua") or ""))
        self.ev_num = QLineEdit("" if d.get("numero") is None else str(d["numero"]))
        self.ev_bairro = QLineEdit(str(d.get("bairro") or ""))
        self.ev_cidade = QLineEdit(str(d.get("cidade") or ""))
        self.ev_estado = QLineEdit(str(d.get("estado") or ""))

        g.addWidget(field_block("Nome do evento *", self.ev_nome), 0, 0, 1, 2)
        g.addWidget(field_block("Frente *", self.ev_frente), 0, 2)
        g.addWidget(field_block("Data e hora", self.ev_data), 1, 0, 1, 2)
        g.addWidget(field_block("Destaque", self.ev_especial), 1, 2)
        g.addWidget(field_block("Programação", self.ev_prog), 2, 0, 1, 2)
        g.addWidget(field_block("Imagem (opcional)", img_wrap), 2, 2)
        g.addWidget(field_block("Rua", self.ev_rua), 3, 0, 1, 2)
        g.addWidget(field_block("Número", self.ev_num), 3, 2)
        g.addWidget(field_block("Bairro", self.ev_bairro), 4, 0)
        g.addWidget(field_block("Cidade", self.ev_cidade), 4, 1)
        g.addWidget(field_block("Estado (UF)", self.ev_estado), 4, 2)
        s1_lay.addLayout(g)
        v.addWidget(sec1)

        # Seção 2: Voluntários Escalados
        sec2, s2_lay = make_form_section("Voluntários escalados (EscalacaoEvento)")
        vh = QHBoxLayout()
        vh_lbl = QLabel("Escale 1 ou mais voluntários para atuar neste evento.")
        vh_lbl.setObjectName("muted")
        btn_add_vol = QPushButton("+ Adicionar Voluntário")
        btn_add_vol.setObjectName("primaryBtn")
        btn_add_vol.clicked.connect(lambda: self._add_vol_row())
        vh.addWidget(vh_lbl, 1)
        vh.addWidget(btn_add_vol)
        s2_lay.addLayout(vh)
        self.vol_layout = QVBoxLayout()
        self.vol_layout.setSpacing(8)
        s2_lay.addLayout(self.vol_layout)
        v.addWidget(sec2)

        # Seção 3: Crianças na Pauta
        sec3, s3_lay = make_form_section("Crianças na pauta (Pauta)")
        ph = QHBoxLayout()
        ph_lbl = QLabel("Registre a presença e o comportamento das crianças no evento.")
        ph_lbl.setObjectName("muted")
        btn_add_pauta = QPushButton("+ Adicionar Criança")
        btn_add_pauta.setObjectName("primaryBtn")
        btn_add_pauta.clicked.connect(lambda: self._add_pauta_row())
        ph.addWidget(ph_lbl, 1)
        ph.addWidget(btn_add_pauta)
        s3_lay.addLayout(ph)
        self.pauta_layout = QVBoxLayout()
        self.pauta_layout.setSpacing(8)
        s3_lay.addLayout(self.pauta_layout)
        v.addWidget(sec3)

        # Seção 4: Despesas do Evento
        sec4, s4_lay = make_form_section("Despesas do evento (Despesa)")
        dh = QHBoxLayout()
        dh_lbl = QLabel("Lance despesas ligadas a este evento (a Frente será herdada automaticamente).")
        dh_lbl.setObjectName("muted")
        btn_add_desp = QPushButton("+ Adicionar Despesa")
        btn_add_desp.setObjectName("primaryBtn")
        btn_add_desp.clicked.connect(lambda: self._add_desp_row())
        dh.addWidget(dh_lbl, 1)
        dh.addWidget(btn_add_desp)
        s4_lay.addLayout(dh)
        self.desp_layout = QVBoxLayout()
        self.desp_layout.setSpacing(8)
        s4_lay.addLayout(self.desp_layout)
        v.addWidget(sec4)

        if self._editing_id is not None:
            rel = repo_ev.carregar_relacoes_evento(self._editing_id)
            for vr in rel["voluntarios"]:
                self._add_vol_row(vr["cpf_pessoa"])
            for pr in rel["pauta"]:
                self._add_pauta_row(pr["cpf_pessoa"], pr.get("comportamento"))
            for dr in rel["despesas"]:
                self._add_desp_row(
                    desp_id=dr["id"],
                    data=dr.get("data"),
                    valor=dr.get("valor"),
                    cat=dr.get("id_categoriadespesa"),
                    desc=dr.get("descricao"),
                )

        btns = QHBoxLayout()
        btns.addStretch()
        c_btn = QPushButton("Cancelar")
        c_btn.clicked.connect(self.leave_form)
        s_btn = QPushButton("Salvar Evento")
        s_btn.setObjectName("primaryBtn")
        s_btn.clicked.connect(self._save)
        btns.addWidget(c_btn)
        btns.addWidget(s_btn)
        v.addLayout(btns)

        cv.addWidget(wrap)
        self.form_outer.addWidget(make_scroll_area(inner))
        self.stack.setCurrentIndex(1)

    def _upload_nova_imagem(self) -> None:
        path, _ = QFileDialog.getOpenFileName(
            self, "Selecionar imagem do evento", "", "Imagens (*.png *.jpg *.jpeg *.webp);;Todos (*)"
        )
        if not path:
            return
        try:
            with open(path, "rb") as f:
                raw = f.read()
            novo_id = repo_frentes.criar_imagem(raw)
            self._imagens = repo_frentes.listar_imagens()
            kb = len(raw) / 1024.0
            self.ev_img_combo.addItem(f"Imagem #{novo_id} ({kb:.1f} KB)", novo_id)
            self.ev_img_combo.setCurrentIndex(self.ev_img_combo.count() - 1)
            self.status_message.emit(f"Imagem #{novo_id} enviada.")
        except Exception as exc:
            QMessageBox.critical(self, "Erro ao enviar imagem", formatar_erro_pg(exc))

    def _add_vol_row(self, cpf: Any = None) -> None:
        card = QFrame()
        card.setObjectName("inlineRowCard")
        h = QHBoxLayout(card)
        h.setContentsMargins(12, 8, 12, 8)
        h.setSpacing(8)
        combo = QComboBox()
        combo.addItem("Selecione o voluntário *", None)
        for v in self._voluntarios:
            combo.addItem(f"{v['nome']} ({v['cpf']})", v["cpf"])
        if cpf is not None:
            idx = combo.findData(cpf)
            if idx >= 0:
                combo.setCurrentIndex(idx)
        rem = QPushButton("✕")
        rem.setObjectName("smallDangerBtn")
        rem.setFixedWidth(34)
        rem.clicked.connect(lambda: self._remove_row(self._vol_rows, card))
        h.addWidget(combo, 1)
        h.addWidget(rem)
        self._vol_rows.append((card, combo))
        self.vol_layout.addWidget(card)

    def _add_pauta_row(self, cpf: Any = None, comp: Any = None) -> None:
        card = QFrame()
        card.setObjectName("inlineRowCard")
        h = QHBoxLayout(card)
        h.setContentsMargins(12, 8, 12, 8)
        h.setSpacing(8)
        c_combo = QComboBox()
        c_combo.addItem("Selecione a criança *", None)
        for c in self._criancas:
            c_combo.addItem(f"{c['nome']} ({c['cpf']})", c["cpf"])
        if cpf is not None:
            idx = c_combo.findData(cpf)
            if idx >= 0:
                c_combo.setCurrentIndex(idx)

        comp_combo = QComboBox()
        comp_combo.addItem("Comportamento (opcional)", None)
        for ev in db.valores_enum("comportamento_enum"):
            comp_combo.addItem(ev, ev)
        if comp is not None:
            idx = comp_combo.findData(comp)
            if idx >= 0:
                comp_combo.setCurrentIndex(idx)

        rem = QPushButton("✕")
        rem.setObjectName("smallDangerBtn")
        rem.setFixedWidth(34)
        rem.clicked.connect(lambda: self._remove_row(self._pauta_rows, card))

        h.addWidget(c_combo, 3)
        h.addWidget(comp_combo, 2)
        h.addWidget(rem)
        self._pauta_rows.append((card, c_combo, comp_combo))
        self.pauta_layout.addWidget(card)

    def _add_desp_row(
        self,
        desp_id: Optional[int] = None,
        data: Any = None,
        valor: Any = None,
        cat: Any = None,
        desc: Any = None,
    ) -> None:
        card = QFrame()
        card.setObjectName("inlineRowCard")
        v = QVBoxLayout(card)
        v.setContentsMargins(12, 8, 12, 8)
        v.setSpacing(6)

        r1 = QHBoxLayout()
        r1.setSpacing(8)
        dt = QDateTimeEdit()
        dt.setCalendarPopup(True)
        dt.setDisplayFormat("dd/MM/yyyy HH:mm")
        if isinstance(data, datetime.datetime):
            dt.setDateTime(QDateTime(QDate(data.year, data.month, data.day), QTime(data.hour, data.minute)))
        else:
            dt.setDateTime(QDateTime.currentDateTime())

        val_edit = QLineEdit("" if valor is None else str(valor))
        val_edit.setPlaceholderText("Valor R$ *")

        cat_combo = QComboBox()
        cat_combo.addItem("Categoria *", None)
        for c in self._categorias:
            cat_combo.addItem(c["categoria"], c["id"])
        if cat is not None:
            idx = cat_combo.findData(cat)
            if idx >= 0:
                cat_combo.setCurrentIndex(idx)

        rem = QPushButton("✕")
        rem.setObjectName("smallDangerBtn")
        rem.setFixedWidth(34)
        rem.clicked.connect(lambda: self._remove_row(self._desp_rows, card))

        r1.addWidget(dt, 2)
        r1.addWidget(val_edit, 2)
        r1.addWidget(cat_combo, 2)
        r1.addWidget(rem)

        desc_edit = QLineEdit(str(desc or ""))
        desc_edit.setPlaceholderText("Descrição da despesa (opcional)")
        v.addLayout(r1)
        v.addWidget(desc_edit)

        self._desp_rows.append((card, desp_id, dt, val_edit, cat_combo, desc_edit))
        self.desp_layout.addWidget(card)

    def _remove_row(self, store: list, card: QFrame) -> None:
        store[:] = [r for r in store if r[0] is not card]
        card.setParent(None)
        card.deleteLater()

    def _save(self) -> None:
        nome = self.ev_nome.text().strip()
        id_frente = self.ev_frente.currentData()
        if not nome:
            QMessageBox.warning(self, "Validação", "Informe o nome do evento.")
            return
        if id_frente is None:
            QMessageBox.warning(self, "Validação", "Selecione a Frente do evento (obrigatório).")
            return

        num_txt = self.ev_num.text().strip()
        numero = None
        if num_txt:
            try:
                numero = int(num_txt)
            except ValueError:
                QMessageBox.warning(self, "Validação", "O número do endereço deve ser inteiro.")
                return

        # Coleta voluntários
        vol_cpfs: List[str] = []
        for idx, (_, combo) in enumerate(self._vol_rows, start=1):
            cpf = combo.currentData()
            if not cpf:
                QMessageBox.warning(self, "Validação", f"Voluntário #{idx}: selecione um voluntário ou remova a linha.")
                return
            if cpf in vol_cpfs:
                QMessageBox.warning(self, "Validação", f"Voluntário #{idx}: voluntário duplicado.")
                return
            vol_cpfs.append(cpf)

        # Coleta pauta
        pauta_itens: List[Dict[str, Any]] = []
        cri_vistas = set()
        for idx, (_, c_combo, comp_combo) in enumerate(self._pauta_rows, start=1):
            cpf = c_combo.currentData()
            if not cpf:
                QMessageBox.warning(self, "Validação", f"Pauta #{idx}: selecione uma criança ou remova a linha.")
                return
            if cpf in cri_vistas:
                QMessageBox.warning(self, "Validação", f"Pauta #{idx}: criança duplicada.")
                return
            cri_vistas.add(cpf)
            pauta_itens.append({"cpf_pessoa": cpf, "comportamento": comp_combo.currentData()})

        # Coleta despesas
        desp_itens: List[Dict[str, Any]] = []
        for idx, (_, did, dt, val_e, cat_c, desc_e) in enumerate(self._desp_rows, start=1):
            raw = val_e.text().strip()
            if not raw:
                QMessageBox.warning(self, "Validação", f"Despesa #{idx}: informe o valor.")
                return
            try:
                dec = Decimal(raw.replace(",", "."))
            except InvalidOperation:
                QMessageBox.warning(self, "Validação", f"Despesa #{idx}: valor inválido.")
                return
            cat_id = cat_c.currentData()
            if cat_id is None:
                QMessageBox.warning(self, "Validação", f"Despesa #{idx}: selecione a categoria.")
                return
            qdt = dt.dateTime()
            qd, qt = qdt.date(), qdt.time()
            desp_itens.append(
                {
                    "id": did,
                    "data": datetime.datetime(qd.year(), qd.month(), qd.day(), qt.hour(), qt.minute(), 0),
                    "valor": dec,
                    "id_categoriadespesa": cat_id,
                    "descricao": desc_e.text().strip() or None,
                }
            )

        dados_ev = {
            "nome": nome,
            "id_frente": id_frente,
            "data_hora": self.ev_data.get_value(),
            "especial": self.ev_especial.isChecked(),
            "programacao": self.ev_prog.text().strip() or None,
            "id_imagem": self.ev_img_combo.currentData(),
            "rua": self.ev_rua.text().strip() or None,
            "numero": numero,
            "bairro": self.ev_bairro.text().strip() or None,
            "cidade": self.ev_cidade.text().strip() or None,
            "estado": self.ev_estado.text().strip() or None,
        }

        try:
            repo_ev.salvar_evento(
                dados_ev, vol_cpfs, pauta_itens, desp_itens, id_evento=self._editing_id
            )
            self.status_message.emit(f"Evento '{nome}' salvo com sucesso.")
            self.leave_form()
            self.refresh_data()
        except Exception as exc:
            QMessageBox.critical(self, "Erro ao salvar Evento", formatar_erro_pg(exc))

    def _delete(self, item: Dict[str, Any]) -> None:
        if (
            QMessageBox.question(
                self, "Excluir Evento", f"Excluir evento '{item['nome']}'?", QMessageBox.Yes | QMessageBox.No
            )
            != QMessageBox.Yes
        ):
            return
        try:
            repo_ev.excluir_evento(int(item["id"]))
            self.status_message.emit(f"Evento '{item['nome']}' excluído.")
            self.refresh_data()
        except Exception as exc:
            QMessageBox.critical(self, "Erro ao excluir", formatar_erro_pg(exc))
