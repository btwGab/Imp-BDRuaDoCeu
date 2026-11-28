"""Página de gerenciamento de Frentes (cards + formulário full-page)."""

from __future__ import annotations

from typing import Any, Dict, List, Optional

from PyQt5.QtCore import Qt
from PyQt5.QtWidgets import (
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

from database import formatar_erro_pg
from database import frentes as repo_frentes
from ui.widgets import (
    BaseSectionPage,
    EntityCard,
    field_block,
    make_form_section,
    make_scroll_area,
)


class FrentesPage(BaseSectionPage):
    def __init__(self, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self._items: List[Dict[str, Any]] = []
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
        title = QLabel("Frentes")
        title.setObjectName("pageTitle")
        self.count_lbl = QLabel("Total: 0")
        self.count_lbl.setObjectName("countLabel")

        btn_refresh = QPushButton("↻")
        btn_refresh.setFixedSize(36, 36)
        btn_refresh.setToolTip("Atualizar lista")
        btn_refresh.clicked.connect(self.refresh_data)

        btn_add = QPushButton("+ Nova Frente")
        btn_add.setObjectName("fabBtn")
        btn_add.setCursor(Qt.PointingHandCursor)
        btn_add.clicked.connect(lambda: self._open_form(None))

        head.addWidget(title)
        head.addSpacing(10)
        head.addWidget(self.count_lbl)
        head.addStretch()
        head.addWidget(btn_refresh)
        head.addWidget(btn_add)
        lay.addLayout(head)

        self.search_edit = QLineEdit()
        self.search_edit.setPlaceholderText("Buscar frente por nome, cidade, bairro ou banco...")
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

        back_btn = QPushButton("← Voltar para Frentes")
        back_btn.setObjectName("ghostBlueBtn")
        back_btn.setCursor(Qt.PointingHandCursor)
        back_btn.clicked.connect(self.leave_form)

        self.form_title = QLabel("Cadastro de Frente")
        self.form_title.setObjectName("pageTitle")

        v.addWidget(back_btn, 0, Qt.AlignLeft)
        v.addWidget(self.form_title)

        # Seção Localização
        sec1, s1_lay = make_form_section("Identificação e localização")
        g1 = QGridLayout()
        g1.setHorizontalSpacing(14)
        g1.setVerticalSpacing(12)

        self.nome_edit = QLineEdit()
        self.nome_edit.setPlaceholderText("Ex: Frente Dom Bosco")
        self.cidade_edit = QLineEdit()
        self.cidade_edit.setPlaceholderText("Cidade")
        self.estado_edit = QLineEdit()
        self.estado_edit.setPlaceholderText("UF")
        self.bairro_edit = QLineEdit()
        self.bairro_edit.setPlaceholderText("Bairro")

        g1.addWidget(field_block("Nome da frente *", self.nome_edit), 0, 0, 1, 2)
        g1.addWidget(field_block("Bairro", self.bairro_edit), 0, 2)
        g1.addWidget(field_block("Cidade", self.cidade_edit), 1, 0, 1, 2)
        g1.addWidget(field_block("Estado (UF)", self.estado_edit), 1, 2)
        s1_lay.addLayout(g1)
        v.addWidget(sec1)

        # Seção Dados Bancários
        sec2, s2_lay = make_form_section("Dados bancários (opcional)")
        g2 = QGridLayout()
        g2.setHorizontalSpacing(14)
        g2.setVerticalSpacing(12)

        self.banco_edit = QLineEdit()
        self.banco_edit.setPlaceholderText("Nome do banco")
        self.agencia_edit = QLineEdit()
        self.agencia_edit.setPlaceholderText("Agência")
        self.conta_edit = QLineEdit()
        self.conta_edit.setPlaceholderText("Número da conta")

        g2.addWidget(field_block("Banco", self.banco_edit), 0, 0)
        g2.addWidget(field_block("Agência", self.agencia_edit), 0, 1)
        g2.addWidget(field_block("Número da conta", self.conta_edit), 0, 2)
        s2_lay.addLayout(g2)
        v.addWidget(sec2)

        # Botões
        btns = QHBoxLayout()
        btns.addStretch()
        cancel_btn = QPushButton("Cancelar")
        cancel_btn.clicked.connect(self.leave_form)
        self.save_btn = QPushButton("Salvar Frente")
        self.save_btn.setObjectName("primaryBtn")
        self.save_btn.setCursor(Qt.PointingHandCursor)
        self.save_btn.clicked.connect(self._save)
        btns.addWidget(cancel_btn)
        btns.addWidget(self.save_btn)
        v.addLayout(btns)

        center_v.addWidget(wrap)
        outer.addWidget(make_scroll_area(scroll_inner))
        self.stack.addWidget(page)

    def refresh_data(self) -> None:
        try:
            self._items = repo_frentes.listar_frentes()
        except Exception as exc:
            QMessageBox.critical(self, "Erro ao carregar Frentes", formatar_erro_pg(exc))
            return
        self._render_cards()

    def _render_cards(self) -> None:
        while self.cards_grid.count():
            it = self.cards_grid.takeAt(0)
            if it.widget():
                it.widget().deleteLater()

        q = self.search_edit.text().strip().lower()
        filtrados = [
            f
            for f in self._items
            if not q
            or q in str(f.get("nome") or "").lower()
            or q in str(f.get("cidade") or "").lower()
            or q in str(f.get("bairro") or "").lower()
            or q in str(f.get("nome_banco") or "").lower()
        ]
        self.count_lbl.setText(f"Total: {len(filtrados)}")

        if not filtrados:
            empty = QLabel("Nenhuma frente encontrada. Clique em '+ Nova Frente' para cadastrar.")
            empty.setObjectName("muted")
            empty.setAlignment(Qt.AlignCenter)
            empty.setContentsMargins(0, 40, 0, 0)
            self.cards_grid.addWidget(empty, 0, 0, 1, 2)
            return

        for idx, item in enumerate(filtrados):
            loc_parts = [p for p in (item.get("bairro"), item.get("cidade"), item.get("estado")) if p]
            sub = " · ".join(loc_parts) if loc_parts else "Localização não informada"
            banco_parts = []
            if item.get("nome_banco"):
                banco_parts.append(item["nome_banco"])
            if item.get("agencia"):
                banco_parts.append(f"Ag. {item['agencia']}")
            if item.get("numero_conta"):
                banco_parts.append(f"Cc. {item['numero_conta']}")
            detalhes = " · ".join(banco_parts)

            card = EntityCard(
                titulo=f"{item['nome']}",
                subtitulo=f"📍 {sub}",
                detalhes=f"🏦 {detalhes}" if detalhes else f"ID #{item['id']}",
                icone_emoji="🏠",
                on_edit=lambda _=False, it=item: self._open_form(it),
                on_delete=lambda _=False, it=item: self._delete(it),
            )
            self.cards_grid.addWidget(card, idx // 2, idx % 2)

    def _open_form(self, item: Optional[Dict[str, Any]]) -> None:
        self._editing_id = int(item["id"]) if item else None
        self.form_title.setText("Editar Frente" if item else "Cadastro de Frente")
        self.nome_edit.setText(str((item or {}).get("nome") or ""))
        self.cidade_edit.setText(str((item or {}).get("cidade") or ""))
        self.estado_edit.setText(str((item or {}).get("estado") or ""))
        self.bairro_edit.setText(str((item or {}).get("bairro") or ""))
        self.banco_edit.setText(str((item or {}).get("nome_banco") or ""))
        self.agencia_edit.setText(str((item or {}).get("agencia") or ""))
        self.conta_edit.setText(str((item or {}).get("numero_conta") or ""))
        self.stack.setCurrentIndex(1)
        self.nome_edit.setFocus()

    def _save(self) -> None:
        nome = self.nome_edit.text().strip()
        if not nome:
            QMessageBox.warning(self, "Validação", "Informe o nome da frente.")
            return
        dados = {
            "nome": nome,
            "cidade": self.cidade_edit.text().strip() or None,
            "estado": self.estado_edit.text().strip() or None,
            "bairro": self.bairro_edit.text().strip() or None,
            "nome_banco": self.banco_edit.text().strip() or None,
            "agencia": self.agencia_edit.text().strip() or None,
            "numero_conta": self.conta_edit.text().strip() or None,
        }
        try:
            if self._editing_id is None:
                repo_frentes.criar_frente(dados)
                self.status_message.emit(f"Frente '{nome}' cadastrada com sucesso.")
            else:
                repo_frentes.atualizar_frente(self._editing_id, dados)
                self.status_message.emit(f"Frente '{nome}' atualizada com sucesso.")
            self.leave_form()
            self.refresh_data()
        except Exception as exc:
            QMessageBox.critical(self, "Erro ao salvar Frente", formatar_erro_pg(exc))

    def _delete(self, item: Dict[str, Any]) -> None:
        resp = QMessageBox.question(
            self,
            "Excluir Frente",
            f"Deseja excluir a frente '{item['nome']}'?\n\n"
            "Atenção: registros vinculados com ON DELETE CASCADE também serão removidos.",
            QMessageBox.Yes | QMessageBox.No,
            QMessageBox.No,
        )
        if resp != QMessageBox.Yes:
            return
        try:
            repo_frentes.excluir_frente(int(item["id"]))
            self.status_message.emit(f"Frente '{item['nome']}' excluída.")
            self.refresh_data()
        except Exception as exc:
            QMessageBox.critical(self, "Erro ao excluir", formatar_erro_pg(exc))
