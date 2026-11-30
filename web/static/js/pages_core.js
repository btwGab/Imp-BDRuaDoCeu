/* =====================================================================
   Páginas Core: Frentes, Crianças (+Membros Familiares +Relações) e Voluntários (+Disponibilidades)
   ===================================================================== */

window.App = window.App || {};
window.App.Pages = window.App.Pages || {};

(function () {
  const { API, UI } = window.App;

  /* -------------------------------------------------------------------
     1. FRENTES
     ------------------------------------------------------------------- */
  window.App.Pages.frentes = {
    _search: "",

    async renderList(root) {
      root.innerHTML = UI.loadingHTML("Carregando frentes...");
      const { items } = await API.get("/api/frentes");
      this._items = items;
      this._drawList(root, this._search);
      UI.setStatus(`${items.length} frente(s) carregada(s).`);
    },

    _drawList(root, query) {
      this._search = query || "";
      const q = this._search.toLowerCase();
      const filtered = this._items.filter((it) =>
        `${it.nome || ""} ${it.cidade || ""} ${it.estado || ""} ${it.bairro || ""} ${it.nome_banco || ""}`
          .toLowerCase()
          .includes(q)
      );

      root.innerHTML = `
        <div class="section-header">
          <div class="section-title-group">
            <h1>Frentes</h1>
            <p>Unidades de atuação e dados bancários do projeto</p>
          </div>
          <div class="section-actions">
            <button id="btn-refresh" class="btn btn-icon" type="button" title="Atualizar">${UI.icons.refresh}</button>
            <button id="btn-add" class="btn btn-fab" type="button">${UI.icons.plus} Nova Frente</button>
          </div>
        </div>
        <div class="toolbar-row">
          <div class="search-wrap">${UI.icons.search}<input id="search-box" class="search-input" type="text" placeholder="Buscar frente por nome, cidade, bairro ou banco..." value="${UI.esc(this._search)}" /></div>
          <span class="count-label">${filtered.length} de ${this._items.length} registro(s)</span>
        </div>
        <div class="cards-list" id="cards-list"></div>
      `;

      document.getElementById("btn-refresh").onclick = () => this.renderList(root);
      document.getElementById("btn-add").onclick = () => this.renderForm(root, null);
      const sb = document.getElementById("search-box");
      sb.oninput = (e) => {
        const pos = e.target.selectionStart;
        this._drawList(root, e.target.value);
        const sb2 = document.getElementById("search-box");
        sb2.focus();
        sb2.setSelectionRange(pos, pos);
      };

      const listEl = document.getElementById("cards-list");
      if (!filtered.length) {
        listEl.innerHTML = `<div class="empty-state"><h3>Nenhuma frente encontrada</h3><p>Clique em "+ Nova Frente" para cadastrar a primeira unidade.</p></div>`;
        return;
      }

      filtered.forEach((it) => {
        const loc = [it.bairro, it.cidade, it.estado].filter(Boolean).join(" · ");
        const banco = [it.nome_banco, it.agencia ? `Ag. ${it.agencia}` : "", it.numero_conta ? `Cc. ${it.numero_conta}` : ""].filter(Boolean).join(" · ");
        const card = document.createElement("div");
        card.className = "entity-card";
        card.innerHTML = `
          <div class="entity-card-info">
            <div class="entity-card-title-row">
              <span class="entity-icon">🏠</span>
              <h3 class="entity-title">${UI.esc(it.nome)}</h3>
            </div>
            ${loc ? `<div class="entity-sub">${UI.esc(loc)}</div>` : ""}
            ${banco ? `<div class="entity-meta">Banco: ${UI.esc(banco)}</div>` : ""}
          </div>
          <div class="entity-actions">
            <button class="btn btn-edit" type="button">${UI.icons.edit} Editar</button>
            <button class="btn btn-delete" type="button">${UI.icons.trash} Excluir</button>
          </div>
        `;
        UI.bindCardClick(card, () => this.renderDetail(root, it));
        card.querySelector(".btn-edit").onclick = () => this.renderForm(root, it);
        card.querySelector(".btn-delete").onclick = async () => {
          const ok = await UI.confirm("Excluir Frente", `Deseja excluir a frente "${it.nome}"?\nAtenção: crianças, voluntários, eventos e doações vinculados podem ser afetados.`);
          if (!ok) return;
          try {
            await API.del(`/api/frentes/${it.id}`);
            UI.toast("Frente excluída com sucesso.", "success");
            this.renderList(root);
          } catch (err) {
            UI.toast(err.message, "error");
          }
        };
        listEl.appendChild(card);
      });
    },

    renderDetail(root, it) {
      UI.renderDetailView(root, {
        title: it.nome,
        subtitle: `Frente #${it.id}`,
        icon: "🏠",
        backLabel: "Voltar para Frentes",
        onBack: () => this._drawList(root, this._search),
        sections: [
          {
            title: "Dados da Frente",
            fields: [
              { label: "ID", value: `#${it.id}`, col: 3 },
              { label: "Nome da frente", value: it.nome, col: 9 },
              { label: "Bairro", value: it.bairro, col: 4 },
              { label: "Cidade", value: it.cidade, col: 4 },
              { label: "Estado (UF)", value: it.estado, col: 4 },
            ],
          },
          {
            title: "Dados Bancários",
            fields: [
              { label: "Nome do banco", value: it.nome_banco, col: 4 },
              { label: "Agência", value: it.agencia, col: 4 },
              { label: "Número da conta", value: it.numero_conta, col: 4 },
            ],
          },
        ],
      });
    },

    renderForm(root, item) {
      window.App.setFormMode(() => this.renderList(root), "Voltar para Frentes");
      const d = item || {};
      root.innerHTML = `
        <div class="form-wrap">
          <div class="section-header">
            <div class="section-title-group">
              <h1>${item ? "Editar Frente" : "Nova Frente"}</h1>
              <p>Informe os dados da unidade e conta bancária</p>
            </div>
          </div>
          <div class="form-section">
            <div class="form-section-head"><h2 class="form-section-title">Dados da Frente</h2></div>
            <div class="form-grid">
              <div class="field col-12">
                <label for="f-nome">Nome da frente *</label>
                <input id="f-nome" type="text" placeholder="Ex: Frente Centro" value="${UI.esc(d.nome || "")}" />
              </div>
              <div class="field col-4">
                <label for="f-bairro">Bairro</label>
                <input id="f-bairro" type="text" value="${UI.esc(d.bairro || "")}" />
              </div>
              <div class="field col-5" style="grid-column: span 5">
                <label for="f-cidade">Cidade</label>
                <input id="f-cidade" type="text" value="${UI.esc(d.cidade || "")}" />
              </div>
              <div class="field col-3">
                <label for="f-estado">Estado (UF)</label>
                <input id="f-estado" type="text" placeholder="Ex: SP" value="${UI.esc(d.estado || "")}" />
              </div>
            </div>
          </div>
          <div class="form-section">
            <div class="form-section-head"><h2 class="form-section-title">Dados Bancários</h2></div>
            <div class="form-grid">
              <div class="field col-4">
                <label for="f-banco">Nome do banco</label>
                <input id="f-banco" type="text" value="${UI.esc(d.nome_banco || "")}" />
              </div>
              <div class="field col-4">
                <label for="f-ag">Agência</label>
                <input id="f-ag" type="text" value="${UI.esc(d.agencia || "")}" />
              </div>
              <div class="field col-4">
                <label for="f-cc">Número da conta</label>
                <input id="f-cc" type="text" value="${UI.esc(d.numero_conta || "")}" />
              </div>
            </div>
          </div>
          <div class="form-footer">
            <button id="btn-cancel" class="btn btn-secondary" type="button">Cancelar</button>
            <button id="btn-save" class="btn btn-primary" type="button">${UI.icons.save} Salvar Frente</button>
          </div>
        </div>
      `;

      document.getElementById("btn-cancel").onclick = () => {
        window.App.clearFormMode();
        this.renderList(root);
      };
      document.getElementById("btn-save").onclick = async () => {
        const payload = {
          nome: document.getElementById("f-nome").value.trim(),
          bairro: document.getElementById("f-bairro").value.trim(),
          cidade: document.getElementById("f-cidade").value.trim(),
          estado: document.getElementById("f-estado").value.trim(),
          nome_banco: document.getElementById("f-banco").value.trim(),
          agencia: document.getElementById("f-ag").value.trim(),
          numero_conta: document.getElementById("f-cc").value.trim(),
        };
        try {
          if (item) {
            await API.put(`/api/frentes/${item.id}`, payload);
          } else {
            await API.post("/api/frentes", payload);
          }
          UI.toast("Frente salva com sucesso!", "success");
          window.App.clearFormMode();
          this.renderList(root);
        } catch (err) {
          UI.toast(err.message, "error");
        }
      };
    },
  };

  /* -------------------------------------------------------------------
     2. CRIANÇAS (Crianças · Membros Familiares · Relações Familiares)
     ------------------------------------------------------------------- */
  window.App.Pages.criancas = {
    _tab: "criancas",
    _search: "",

    async renderList(root) {
      root.innerHTML = UI.loadingHTML("Carregando crianças e familiares...");
      const [cri, mf, rel, fr] = await Promise.all([
        API.get("/api/criancas"),
        API.get("/api/membros-familiares"),
        API.get("/api/relacoes"),
        API.get("/api/frentes"),
      ]);
      this._criancas = cri.items;
      this._membros = mf.items;
      this._relacoes = rel.items;
      this._frentes = fr.items;
      this._draw(root);
      UI.setStatus(`${this._criancas.length} criança(s) · ${this._membros.length} familiar(es).`);
    },

    _draw(root) {
      const tab = this._tab;
      const addLabels = {
        criancas: "Nova Criança",
        membros: "Novo Membro Familiar",
        relacoes: "Nova Relação",
      };

      let warning = "";
      if (tab === "criancas" && (!this._frentes.length || !this._relacoes.length)) {
        const faltam = [];
        if (!this._frentes.length) faltam.push("pelo menos 1 Frente");
        if (!this._relacoes.length) faltam.push("pelo menos 1 Relação Familiar");
        warning = `<div class="warning-banner"><span>⚠️ Para cadastrar uma criança, cadastre antes ${faltam.join(" e ")}.</span>
          <div style="display:flex;gap:8px;">
            ${!this._frentes.length ? `<button id="go-frentes" class="btn btn-sm btn-secondary" type="button">Ir para Frentes →</button>` : ""}
            ${!this._relacoes.length ? `<button id="go-rel" class="btn btn-sm btn-secondary" type="button">Criar Relação →</button>` : ""}
          </div></div>`;
      } else if (tab === "membros" && (!this._criancas.length || !this._relacoes.length)) {
        warning = `<div class="warning-banner"><span>⚠️ Um Membro Familiar precisa estar vinculado a pelo menos 1 Criança e 1 Relação Familiar.</span></div>`;
      }

      root.innerHTML = `
        <div class="section-header">
          <div class="section-title-group">
            <h1>Crianças & Família</h1>
            <p>Cadastro integrado de crianças, membros familiares e relações</p>
          </div>
          <div class="section-actions">
            <button id="btn-refresh" class="btn btn-icon" type="button" title="Atualizar">${UI.icons.refresh}</button>
            <button id="btn-add" class="btn btn-fab" type="button">${UI.icons.plus} ${addLabels[tab]}</button>
          </div>
        </div>
        <div class="subtabs">
          <button class="subtab-btn ${tab === "criancas" ? "active" : ""}" data-tab="criancas" type="button">Crianças (${this._criancas.length})</button>
          <button class="subtab-btn ${tab === "membros" ? "active" : ""}" data-tab="membros" type="button">Membros Familiares (${this._membros.length})</button>
          <button class="subtab-btn ${tab === "relacoes" ? "active" : ""}" data-tab="relacoes" type="button">Relações Familiares (${this._relacoes.length})</button>
        </div>
        ${warning}
        <div class="toolbar-row">
          <div class="search-wrap">${UI.icons.search}<input id="search-box" class="search-input" type="text" placeholder="Buscar na aba atual..." value="${UI.esc(this._search)}" /></div>
          <span class="count-label" id="count-label"></span>
        </div>
        <div class="cards-list" id="cards-list"></div>
      `;

      document.getElementById("btn-refresh").onclick = () => this.renderList(root);
      const gf = document.getElementById("go-frentes");
      if (gf) gf.onclick = () => window.App.openSection("frentes");
      const gr = document.getElementById("go-rel");
      if (gr) gr.onclick = () => { this._tab = "relacoes"; this._draw(root); };

      root.querySelectorAll(".subtab-btn").forEach((b) => {
        b.onclick = () => {
          this._tab = b.dataset.tab;
          this._search = "";
          this._draw(root);
        };
      });

      document.getElementById("btn-add").onclick = () => {
        if (tab === "criancas") {
          if (!this._frentes.length) return UI.toast("Cadastre pelo menos 1 Frente primeiro.", "error");
          if (!this._relacoes.length) return UI.toast("Cadastre pelo menos 1 Relação Familiar na aba 'Relações Familiares'.", "error");
          this.renderCriancaForm(root, null);
        } else if (tab === "membros") {
          if (!this._criancas.length) return UI.toast("Cadastre pelo menos 1 Criança primeiro.", "error");
          if (!this._relacoes.length) return UI.toast("Cadastre pelo menos 1 Relação Familiar primeiro.", "error");
          this.renderMembroForm(root, null);
        } else {
          this.renderRelacaoForm(root, null);
        }
      };

      const sb = document.getElementById("search-box");
      sb.oninput = (e) => {
        this._search = e.target.value;
        this._drawCards(root);
      };
      this._drawCards(root);
    },

    _drawCards(root) {
      const listEl = document.getElementById("cards-list");
      const countEl = document.getElementById("count-label");
      const q = this._search.toLowerCase();
      listEl.innerHTML = "";

      if (this._tab === "criancas") {
        const items = this._criancas.filter((c) =>
          `${c.nome} ${c.cpf} ${c.nome_frente || ""} ${c.escola || ""}`.toLowerCase().includes(q)
        );
        countEl.textContent = `${items.length} de ${this._criancas.length} criança(s)`;
        if (!items.length) {
          listEl.innerHTML = `<div class="empty-state"><h3>Nenhuma criança encontrada</h3><p>Clique em "+ Nova Criança" para cadastrar.</p></div>`;
          return;
        }
        items.forEach((c) => {
          const card = document.createElement("div");
          card.className = "entity-card";
          const tamanhos = [
            c.tam_cima ? `Cima: ${c.tam_cima}` : "",
            c.tam_baixo ? `Baixo: ${c.tam_baixo}` : "",
            c.tam_calcado ? `Calçado: ${c.tam_calcado}` : "",
          ].filter(Boolean).join(" · ");
          card.innerHTML = `
            <div class="entity-card-info">
              <div class="entity-card-title-row">
                <span class="entity-icon">🧒</span>
                <h3 class="entity-title">${UI.esc(c.nome)}</h3>
              </div>
              <div class="entity-sub">CPF: ${UI.esc(c.cpf)} · Nasc: ${UI.formatDateBR(c.data_nascimento)}${c.nome_frente ? ` · Frente: ${UI.esc(c.nome_frente)}` : ""}</div>
              <div class="entity-meta">${UI.esc([c.escola ? `Escola: ${c.escola}` : "", tamanhos].filter(Boolean).join(" · ") || "Sem observações extras")}</div>
              <div class="badges-row">
                <span class="pill pill-blue">${c.total_familiares} familiar(es)</span>
                ${c.restricao_alimentar ? `<span class="pill pill-amber">Restrição: ${UI.esc(c.restricao_alimentar)}</span>` : ""}
              </div>
            </div>
            <div class="entity-actions">
              <button class="btn btn-edit" type="button">${UI.icons.edit} Editar</button>
              <button class="btn btn-delete" type="button">${UI.icons.trash} Excluir</button>
            </div>
          `;
          UI.bindCardClick(card, () => this.renderCriancaDetail(root, c));
          card.querySelector(".btn-edit").onclick = () => this.renderCriancaForm(root, c);
          card.querySelector(".btn-delete").onclick = async () => {
            const ok = await UI.confirm("Excluir Criança", `Deseja excluir "${c.nome}" (CPF ${c.cpf})?`);
            if (!ok) return;
            try {
              await API.del(`/api/criancas/${encodeURIComponent(c.cpf)}`);
              UI.toast("Criança excluída com sucesso.", "success");
              this.renderList(root);
            } catch (err) {
              UI.toast(err.message, "error");
            }
          };
          listEl.appendChild(card);
        });
      } else if (this._tab === "membros") {
        const items = this._membros.filter((m) =>
          `${m.nome} ${m.cpf} ${m.telefone || ""} ${m.profissao || ""}`.toLowerCase().includes(q)
        );
        countEl.textContent = `${items.length} de ${this._membros.length} familiar(es)`;
        if (!items.length) {
          listEl.innerHTML = `<div class="empty-state"><h3>Nenhum membro familiar encontrado</h3><p>Cadastre pela aba de Crianças ou clique em "+ Novo Membro Familiar".</p></div>`;
          return;
        }
        items.forEach((m) => {
          const card = document.createElement("div");
          card.className = "entity-card";
          card.innerHTML = `
            <div class="entity-card-info">
              <div class="entity-card-title-row">
                <span class="entity-icon">👨‍👩‍👧</span>
                <h3 class="entity-title">${UI.esc(m.nome)}</h3>
              </div>
              <div class="entity-sub">CPF: ${UI.esc(m.cpf)}${m.telefone ? ` · Tel: ${UI.esc(m.telefone)}` : ""}${m.e_mail ? ` · ${UI.esc(m.e_mail)}` : ""}</div>
              <div class="entity-meta">${UI.esc([m.profissao ? `Profissão: ${m.profissao}` : "", m.escolaridade ? `Escolaridade: ${m.escolaridade}` : ""].filter(Boolean).join(" · ") || "—")}</div>
              <div class="badges-row"><span class="pill pill-green">${m.total_criancas} criança(s) vinculada(s)</span></div>
            </div>
            <div class="entity-actions">
              <button class="btn btn-edit" type="button">${UI.icons.edit} Editar</button>
              <button class="btn btn-delete" type="button">${UI.icons.trash} Excluir</button>
            </div>
          `;
          UI.bindCardClick(card, () => this.renderMembroDetail(root, m));
          card.querySelector(".btn-edit").onclick = () => this.renderMembroForm(root, m);
          card.querySelector(".btn-delete").onclick = async () => {
            const ok = await UI.confirm("Excluir Membro Familiar", `Deseja excluir "${m.nome}"?`);
            if (!ok) return;
            try {
              await API.del(`/api/membros-familiares/${encodeURIComponent(m.cpf)}`);
              UI.toast("Membro familiar excluído.", "success");
              this.renderList(root);
            } catch (err) {
              UI.toast(err.message, "error");
            }
          };
          listEl.appendChild(card);
        });
      } else {
        const items = this._relacoes.filter((r) => (r.tipo_relacao || "").toLowerCase().includes(q));
        countEl.textContent = `${items.length} de ${this._relacoes.length} relação(ões)`;
        if (!items.length) {
          listEl.innerHTML = `<div class="empty-state"><h3>Nenhuma relação cadastrada</h3><p>Exemplos: Mãe, Pai, Avó, Tio, Responsável Legal.</p></div>`;
          return;
        }
        items.forEach((r) => {
          const card = document.createElement("div");
          card.className = "entity-card";
          card.innerHTML = `
            <div class="entity-card-info">
              <div class="entity-card-title-row">
                <span class="entity-icon">🔗</span>
                <h3 class="entity-title">${UI.esc(r.tipo_relacao)}</h3>
              </div>
              <div class="entity-meta">ID #${r.id}</div>
            </div>
            <div class="entity-actions">
              <button class="btn btn-edit" type="button">${UI.icons.edit} Editar</button>
              <button class="btn btn-delete" type="button">${UI.icons.trash} Excluir</button>
            </div>
          `;
          UI.bindCardClick(card, () => this.renderRelacaoDetail(root, r));
          card.querySelector(".btn-edit").onclick = () => this.renderRelacaoForm(root, r);
          card.querySelector(".btn-delete").onclick = async () => {
            const ok = await UI.confirm("Excluir Relação", `Deseja excluir a relação "${r.tipo_relacao}"?`);
            if (!ok) return;
            try {
              await API.del(`/api/relacoes/${r.id}`);
              UI.toast("Relação excluída.", "success");
              this.renderList(root);
            } catch (err) {
              UI.toast(err.message, "error");
            }
          };
          listEl.appendChild(card);
        });
      }
    },

    async renderCriancaDetail(root, c) {
      root.innerHTML = UI.loadingHTML("Carregando detalhes da criança...");
      let familia = [];
      try {
        const res = await API.get(`/api/criancas/${encodeURIComponent(c.cpf)}/familia`);
        familia = res.items || [];
      } catch (err) {
        UI.toast(err.message, "error");
      }

      const badges = [];
      if (c.nome_frente) badges.push(`<span class="pill pill-blue">Frente: ${UI.esc(c.nome_frente)}</span>`);
      badges.push(`<span class="pill pill-green">${familia.length} familiar(es)</span>`);
      if (c.restricao_alimentar) badges.push(`<span class="pill pill-amber">Restrição: ${UI.esc(c.restricao_alimentar)}</span>`);

      const familiaHTML = familia.length
        ? `<div class="detail-sublist">${familia
            .map(
              (f) => `
                <div class="detail-subitem">
                  <div class="detail-subitem-main">
                    <span class="detail-subitem-title">${UI.esc(f.nome_membro || f.cpf_membrofamiliar)}</span>
                    <span class="detail-subitem-sub">CPF: ${UI.esc(f.cpf_membrofamiliar)}</span>
                  </div>
                  <div class="badges-row" style="margin-top:0;">
                    <span class="pill pill-blue">${UI.esc(f.tipo_relacao || "Familiar")}</span>
                    ${f.responsavel ? `<span class="pill pill-green">Responsável legal</span>` : ""}
                  </div>
                </div>
              `
            )
            .join("")}</div>`
        : `<div class="detail-empty">Nenhum membro familiar vinculado.</div>`;

      UI.renderDetailView(root, {
        title: c.nome,
        subtitle: `Criança · CPF ${c.cpf}`,
        icon: "🧒",
        badges,
        backLabel: "Voltar para Crianças",
        onBack: () => this._draw(root),
        sections: [
          ...UI.pessoaDetailSections(c),
          {
            title: "Dados da criança",
            fields: [
              { label: "Frente", value: c.nome_frente, col: 6 },
              { label: "Escola", value: c.escola, col: 6 },
              { label: "Grau de escolaridade", value: c.grau_escolaridade, col: 6 },
              { label: "Naturalidade", value: c.naturalidade, col: 6 },
              { label: "Tamanho (parte de cima)", value: c.tam_cima, col: 4 },
              { label: "Tamanho (parte de baixo)", value: c.tam_baixo, col: 4 },
              { label: "Tamanho do calçado", value: c.tam_calcado, col: 4 },
              { label: "Restrição alimentar", value: c.restricao_alimentar, col: 6 },
              { label: "Deficiência física/intelectual", value: c.deficiencia_fisica_intelectual, col: 6 },
              { label: "Programa governamental", value: c.programa_governamental, col: 12 },
            ],
          },
          {
            title: "Família vinculada",
            badge: `${familia.length} familiar(es)`,
            html: familiaHTML,
          },
        ],
      });
    },

    async renderMembroDetail(root, m) {
      root.innerHTML = UI.loadingHTML("Carregando detalhes do membro familiar...");
      let vinculos = [];
      try {
        const res = await API.get(`/api/membros-familiares/${encodeURIComponent(m.cpf)}/criancas`);
        vinculos = res.items || [];
      } catch (err) {
        UI.toast(err.message, "error");
      }

      const criancasHTML = vinculos.length
        ? `<div class="detail-sublist">${vinculos
            .map(
              (v) => `
                <div class="detail-subitem">
                  <div class="detail-subitem-main">
                    <span class="detail-subitem-title">${UI.esc(v.nome_crianca || v.cpf_crianca)}</span>
                    <span class="detail-subitem-sub">CPF: ${UI.esc(v.cpf_crianca)}</span>
                  </div>
                  <div class="badges-row" style="margin-top:0;">
                    <span class="pill pill-blue">${UI.esc(v.tipo_relacao || "Familiar")}</span>
                    ${v.responsavel ? `<span class="pill pill-green">Responsável legal</span>` : ""}
                  </div>
                </div>
              `
            )
            .join("")}</div>`
        : `<div class="detail-empty">Nenhuma criança vinculada.</div>`;

      UI.renderDetailView(root, {
        title: m.nome,
        subtitle: `Membro Familiar · CPF ${m.cpf}`,
        icon: "👨‍👩‍👧",
        badges: [`<span class="pill pill-green">${vinculos.length} criança(s) vinculada(s)</span>`],
        backLabel: "Voltar para Membros Familiares",
        onBack: () => this._draw(root),
        sections: [
          ...UI.pessoaDetailSections(m),
          {
            title: "Dados do familiar",
            fields: [
              { label: "Telefone", value: m.telefone, col: 6 },
              { label: "E-mail", value: m.e_mail, col: 6 },
              { label: "Profissão", value: m.profissao, col: 6 },
              { label: "Escolaridade", value: m.escolaridade, col: 6 },
            ],
          },
          {
            title: "Crianças vinculadas",
            badge: `${vinculos.length} vínculo(s)`,
            html: criancasHTML,
          },
        ],
      });
    },

    renderRelacaoDetail(root, r) {
      UI.renderDetailView(root, {
        title: r.tipo_relacao,
        subtitle: `Relação Familiar #${r.id}`,
        icon: "🔗",
        backLabel: "Voltar para Relações",
        onBack: () => this._draw(root),
        sections: [
          {
            title: "Dados da relação",
            fields: [
              { label: "ID", value: `#${r.id}`, col: 4 },
              { label: "Tipo de relação", value: r.tipo_relacao, col: 8 },
            ],
          },
        ],
      });
    },

    async renderCriancaForm(root, item) {
      window.App.setFormMode(() => this.renderList(root), "Voltar para Crianças");
      const editando = Boolean(item);
      let familiaAtual = [];
      if (editando) {
        const res = await API.get(`/api/criancas/${encodeURIComponent(item.cpf)}/familia`);
        familiaAtual = res.items;
      }
      const d = item || {};
      const tamCimaOpts = window.App.state.enums.tam_cima_enum || ["GG", "G", "M", "P", "PP"];

      root.innerHTML = `
        <div class="form-wrap">
          <div class="section-header">
            <div class="section-title-group">
              <h1>${editando ? "Editar Criança" : "Nova Criança"}</h1>
              <p>Os dados pessoais, da criança e da família são salvos em uma única transação</p>
            </div>
          </div>

          <div class="form-section">
            <div class="form-section-head"><h2 class="form-section-title">Dados pessoais</h2></div>
            ${UI.pessoaFieldsHTML("cri", d, editando)}
          </div>

          <div class="form-section">
            <div class="form-section-head"><h2 class="form-section-title">Dados da criança</h2></div>
            <div class="form-grid">
              <div class="field col-6">
                <label for="c-frente">Frente *</label>
                <select id="c-frente">${UI.optionsHTML(this._frentes, "id", (f) => f.nome, d.id_frente)}</select>
              </div>
              <div class="field col-6">
                <label for="c-escola">Escola</label>
                <input id="c-escola" type="text" value="${UI.esc(d.escola || "")}" />
              </div>
              <div class="field col-6">
                <label for="c-esc">Grau de escolaridade</label>
                <input id="c-esc" type="text" value="${UI.esc(d.grau_escolaridade || "")}" />
              </div>
              <div class="field col-6">
                <label for="c-nat">Naturalidade</label>
                <input id="c-nat" type="text" value="${UI.esc(d.naturalidade || "")}" />
              </div>
              <div class="field col-4">
                <label for="c-tc">Tamanho (parte de cima)</label>
                <select id="c-tc">${UI.optionsHTML(tamCimaOpts, null, null, d.tam_cima || "", "Não informado")}</select>
              </div>
              <div class="field col-4">
                <label for="c-tb">Tamanho (parte de baixo)</label>
                <input id="c-tb" type="number" min="0" value="${d.tam_baixo ?? ""}" />
              </div>
              <div class="field col-4">
                <label for="c-tcal">Tamanho do calçado</label>
                <input id="c-tcal" type="number" min="0" value="${d.tam_calcado ?? ""}" />
              </div>
              <div class="field col-6">
                <label for="c-rest">Restrição alimentar</label>
                <input id="c-rest" type="text" value="${UI.esc(d.restricao_alimentar || "")}" />
              </div>
              <div class="field col-6">
                <label for="c-def">Deficiência física/intelectual</label>
                <input id="c-def" type="text" value="${UI.esc(d.deficiencia_fisica_intelectual || "")}" />
              </div>
              <div class="field col-12">
                <label for="c-prog">Programa governamental</label>
                <input id="c-prog" type="text" value="${UI.esc(d.programa_governamental || "")}" />
              </div>
            </div>
          </div>

          <div class="form-section">
            <div class="form-section-head">
              <h2 class="form-section-title">Família * (obrigatório pelo menos 1 membro)</h2>
              <div style="display:flex;gap:8px;flex-wrap:wrap;">
                <button id="btn-add-new-mf" class="btn btn-soft" type="button">${UI.icons.plus} Novo Familiar</button>
                <button id="btn-add-link-mf" class="btn btn-secondary btn-sm" type="button">${UI.icons.plus} Vincular Existente</button>
              </div>
            </div>
            <div id="fam-rows" class="inline-rows"></div>
          </div>

          <div class="form-footer">
            <button id="btn-cancel" class="btn btn-secondary" type="button">Cancelar</button>
            <button id="btn-save" class="btn btn-primary" type="button">${UI.icons.save} Salvar Criança</button>
          </div>
        </div>
      `;

      const famContainer = document.getElementById("fam-rows");
      let rowCounter = 0;

      const END_FIELDS = ["rua", "numero", "bairro", "cidade", "estado", "cep"];
      const getCriancaEndereco = () => ({
        rua: document.getElementById("cri-rua").value.trim(),
        numero: document.getElementById("cri-numero").value.trim(),
        bairro: document.getElementById("cri-bairro").value.trim(),
        cidade: document.getElementById("cri-cidade").value.trim(),
        estado: document.getElementById("cri-estado").value.trim(),
        cep: document.getElementById("cri-cep").value.trim(),
      });

      const syncAllSameAddressRows = () => {
        const end = getCriancaEndereco();
        const resumo = UI.formatEnderecoResumo(end);
        famContainer.querySelectorAll('.inline-row-card[data-modo="novo"]').forEach((row) => {
          const chk = row.querySelector(".f-same-addr");
          const preview = row.querySelector(".same-address-preview");
          if (preview) preview.textContent = `📍 ${resumo}`;
          if (chk && chk.checked) {
            const pfx = row.dataset.prefix;
            END_FIELDS.forEach((f) => {
              const el = document.getElementById(`${pfx}-${f}`);
              if (el) el.value = end[f];
            });
          }
        });
      };

      END_FIELDS.forEach((f) => {
        const el = document.getElementById(`cri-${f}`);
        if (el) el.addEventListener("input", syncAllSameAddressRows);
      });

      const addExistingRow = (init = {}) => {
        const idx = ++rowCounter;
        const row = document.createElement("div");
        row.className = "inline-row-card";
        row.dataset.modo = "existente";
        row.innerHTML = `
          <div class="inline-row-head">
            <span class="inline-row-title">Vincular Familiar Existente</span>
            <button class="btn btn-remove-row" type="button" title="Remover">✕</button>
          </div>
          <div class="form-grid">
            <div class="field col-5" style="grid-column: span 5">
              <label>Membro Familiar *</label>
              <select class="f-cpf">${UI.optionsHTML(this._membros, "cpf", (m) => `${m.nome} (${m.cpf})`, init.cpf_membrofamiliar || "")}</select>
            </div>
            <div class="field col-4">
              <label>Relação *</label>
              <select class="f-rel">${UI.optionsHTML(this._relacoes, "id", (r) => r.tipo_relacao, init.relacao || "")}</select>
            </div>
            <div class="field col-3">
              <label>Responsável?</label>
              <div class="check-line"><label class="check-option"><input type="checkbox" class="f-resp" ${init.responsavel ? "checked" : ""} /> Sim</label></div>
            </div>
          </div>
        `;
        row.querySelector(".btn-remove-row").onclick = () => row.remove();
        famContainer.appendChild(row);
      };

      const addNewRow = () => {
        const idx = ++rowCounter;
        const pfx = `newmf-${idx}`;
        const endAtual = getCriancaEndereco();
        const row = document.createElement("div");
        row.className = "inline-row-card";
        row.dataset.modo = "novo";
        row.dataset.prefix = pfx;
        row.innerHTML = `
          <div class="inline-row-head">
            <span class="inline-row-title">Novo Membro Familiar (criado junto com a criança)</span>
            <button class="btn btn-remove-row" type="button" title="Remover">✕</button>
          </div>
          ${UI.pessoaDadosBasicosHTML(pfx, {}, false)}
          <div class="same-address-bar">
            <label class="check-option">
              <input type="checkbox" class="f-same-addr" checked />
              Usar mesmo endereço da criança
            </label>
            <span class="same-address-preview">📍 ${UI.esc(UI.formatEnderecoResumo(endAtual))}</span>
          </div>
          <div class="mf-addr-fields hidden">
            ${UI.pessoaEnderecoHTML(pfx, endAtual)}
          </div>
          <div class="form-grid" style="margin-top:12px;">
            <div class="field col-4">
              <label>Telefone</label>
              <input type="text" class="mf-tel" placeholder="(00) 00000-0000" />
            </div>
            <div class="field col-4">
              <label>E-mail</label>
              <input type="email" class="mf-email" />
            </div>
            <div class="field col-4">
              <label>Profissão</label>
              <input type="text" class="mf-prof" />
            </div>
            <div class="field col-4">
              <label>Escolaridade</label>
              <input type="text" class="mf-esc" />
            </div>
            <div class="field col-4">
              <label>Relação com a criança *</label>
              <select class="f-rel">${UI.optionsHTML(this._relacoes, "id", (r) => r.tipo_relacao, "")}</select>
            </div>
            <div class="field col-4">
              <label>Responsável legal?</label>
              <div class="check-line"><label class="check-option"><input type="checkbox" class="f-resp" checked /> Sim, é responsável</label></div>
            </div>
          </div>
        `;
        const chkSame = row.querySelector(".f-same-addr");
        const addrWrap = row.querySelector(".mf-addr-fields");
        const preview = row.querySelector(".same-address-preview");

        const toggleAddr = () => {
          const usarMesmo = chkSame.checked;
          addrWrap.classList.toggle("hidden", usarMesmo);
          preview.classList.toggle("hidden", !usarMesmo);
          if (usarMesmo) {
            syncAllSameAddressRows();
          }
        };
        chkSame.onchange = toggleAddr;
        row.querySelector(".btn-remove-row").onclick = () => row.remove();
        famContainer.appendChild(row);
      };

      if (familiaAtual.length) {
        familiaAtual.forEach((f) => addExistingRow(f));
      } else if (this._membros.length) {
        addExistingRow({});
      } else {
        addNewRow();
      }

      document.getElementById("btn-add-new-mf").onclick = addNewRow;
      document.getElementById("btn-add-link-mf").onclick = () => {
        if (!this._membros.length) return UI.toast("Ainda não há membros familiares cadastrados. Use '+ Novo Familiar'.", "info");
        addExistingRow({});
      };

      document.getElementById("btn-cancel").onclick = () => {
        window.App.clearFormMode();
        this.renderList(root);
      };

      document.getElementById("btn-save").onclick = async () => {
        const pessoaCrianca = UI.collectPessoa("cri");
        const familiares = [];
        famContainer.querySelectorAll(".inline-row-card").forEach((row) => {
          const modo = row.dataset.modo;
          const relacao = row.querySelector(".f-rel").value;
          const responsavel = row.querySelector(".f-resp").checked;
          if (modo === "novo") {
            const usarMesmo = Boolean(row.querySelector(".f-same-addr")?.checked);
            const pessoaMf = UI.collectPessoa(row.dataset.prefix);
            if (usarMesmo) {
              END_FIELDS.forEach((f) => {
                pessoaMf[f] = pessoaCrianca[f];
              });
            }
            familiares.push({
              modo: "novo",
              usar_mesmo_endereco: usarMesmo,
              pessoa: pessoaMf,
              membro: {
                telefone: row.querySelector(".mf-tel").value.trim() || null,
                e_mail: row.querySelector(".mf-email").value.trim() || null,
                profissao: row.querySelector(".mf-prof").value.trim() || null,
                escolaridade: row.querySelector(".mf-esc").value.trim() || null,
              },
              relacao,
              responsavel,
            });
          } else {
            familiares.push({
              modo: "existente",
              cpf_membrofamiliar: row.querySelector(".f-cpf").value,
              relacao,
              responsavel,
            });
          }
        });

        const payload = {
          editando,
          pessoa: pessoaCrianca,
          crianca: {
            id_frente: document.getElementById("c-frente").value,
            escola: document.getElementById("c-escola").value.trim(),
            grau_escolaridade: document.getElementById("c-esc").value.trim(),
            naturalidade: document.getElementById("c-nat").value.trim(),
            tam_cima: document.getElementById("c-tc").value || null,
            tam_baixo: document.getElementById("c-tb").value,
            tam_calcado: document.getElementById("c-tcal").value,
            restricao_alimentar: document.getElementById("c-rest").value.trim(),
            deficiencia_fisica_intelectual: document.getElementById("c-def").value.trim(),
            programa_governamental: document.getElementById("c-prog").value.trim(),
          },
          familiares,
        };

        try {
          await API.post("/api/criancas", payload);
          UI.toast("Criança salva com sucesso!", "success");
          window.App.clearFormMode();
          this.renderList(root);
        } catch (err) {
          UI.toast(err.message, "error");
        }
      };
    },

    async renderMembroForm(root, item) {
      window.App.setFormMode(() => this.renderList(root), "Voltar para Membros Familiares");
      const editando = Boolean(item);
      let vinculos = [];
      if (editando) {
        const res = await API.get(`/api/membros-familiares/${encodeURIComponent(item.cpf)}/criancas`);
        vinculos = res.items;
      }
      const d = item || {};

      root.innerHTML = `
        <div class="form-wrap">
          <div class="section-header">
            <div class="section-title-group">
              <h1>${editando ? "Editar Membro Familiar" : "Novo Membro Familiar"}</h1>
              <p>Obrigatório vincular pelo menos 1 criança</p>
            </div>
          </div>

          <div class="form-section">
            <div class="form-section-head"><h2 class="form-section-title">Dados pessoais</h2></div>
            ${UI.pessoaDadosBasicosHTML("mf", d, editando)}
            <div class="same-address-bar">
              <label class="check-option">
                <input id="mf-same-addr" type="checkbox" ${!editando ? "checked" : ""} />
                Usar mesmo endereço da criança
              </label>
              <span id="mf-same-addr-preview" class="same-address-preview"></span>
            </div>
            <div id="mf-addr-fields" class="${!editando ? "hidden" : ""}">
              ${UI.pessoaEnderecoHTML("mf", d)}
            </div>
          </div>

          <div class="form-section">
            <div class="form-section-head"><h2 class="form-section-title">Dados do familiar</h2></div>
            <div class="form-grid">
              <div class="field col-6"><label for="mf-tel">Telefone</label><input id="mf-tel" type="text" value="${UI.esc(d.telefone || "")}" /></div>
              <div class="field col-6"><label for="mf-email">E-mail</label><input id="mf-email" type="email" value="${UI.esc(d.e_mail || "")}" /></div>
              <div class="field col-6"><label for="mf-prof">Profissão</label><input id="mf-prof" type="text" value="${UI.esc(d.profissao || "")}" /></div>
              <div class="field col-6"><label for="mf-esc">Escolaridade</label><input id="mf-esc" type="text" value="${UI.esc(d.escolaridade || "")}" /></div>
            </div>
          </div>

          <div class="form-section">
            <div class="form-section-head">
              <h2 class="form-section-title">Crianças vinculadas * (mínimo 1)</h2>
              <button id="btn-add-c" class="btn btn-soft" type="button">${UI.icons.plus} Vincular Criança</button>
            </div>
            <div id="cri-rows" class="inline-rows"></div>
          </div>

          <div class="form-footer">
            <button id="btn-cancel" class="btn btn-secondary" type="button">Cancelar</button>
            <button id="btn-save" class="btn btn-primary" type="button">${UI.icons.save} Salvar Membro Familiar</button>
          </div>
        </div>
      `;

      const rowsEl = document.getElementById("cri-rows");
      const END_FIELDS = ["rua", "numero", "bairro", "cidade", "estado", "cep"];
      const chkSame = document.getElementById("mf-same-addr");
      const addrWrap = document.getElementById("mf-addr-fields");
      const previewEl = document.getElementById("mf-same-addr-preview");

      const getCriancaSelecionada = () => {
        const selects = Array.from(rowsEl.querySelectorAll(".v-cri"));
        for (const s of selects) {
          if (s.value) {
            return this._criancas.find((c) => c.cpf === s.value) || null;
          }
        }
        return null;
      };

      const syncMfEndereco = () => {
        const usarMesmo = chkSame.checked;
        addrWrap.classList.toggle("hidden", usarMesmo);
        previewEl.classList.toggle("hidden", !usarMesmo);
        const cri = getCriancaSelecionada();
        if (cri) {
          previewEl.textContent = `📍 ${UI.formatEnderecoResumo(cri)}`;
          if (usarMesmo) {
            END_FIELDS.forEach((f) => {
              const el = document.getElementById(`mf-${f}`);
              if (el) el.value = cri[f] ?? "";
            });
          }
        } else {
          previewEl.textContent = "📍 Selecione uma criança abaixo para copiar o endereço";
        }
      };

      chkSame.onchange = syncMfEndereco;

      const addRow = (init = {}) => {
        const row = document.createElement("div");
        row.className = "inline-row-card";
        row.innerHTML = `
          <div class="inline-row-head">
            <span class="inline-row-title">Vínculo com Criança</span>
            <button class="btn btn-remove-row" type="button">✕</button>
          </div>
          <div class="form-grid">
            <div class="field col-5" style="grid-column:span 5">
              <label>Criança *</label>
              <select class="v-cri">${UI.optionsHTML(this._criancas, "cpf", (c) => `${c.nome} (${c.cpf})`, init.cpf_crianca || "")}</select>
            </div>
            <div class="field col-4">
              <label>Relação *</label>
              <select class="v-rel">${UI.optionsHTML(this._relacoes, "id", (r) => r.tipo_relacao, init.relacao || "")}</select>
            </div>
            <div class="field col-3">
              <label>Responsável?</label>
              <div class="check-line"><label class="check-option"><input type="checkbox" class="v-resp" ${init.responsavel ? "checked" : ""} /> Sim</label></div>
            </div>
          </div>
        `;
        row.querySelector(".v-cri").onchange = syncMfEndereco;
        row.querySelector(".btn-remove-row").onclick = () => {
          row.remove();
          syncMfEndereco();
        };
        rowsEl.appendChild(row);
      };

      if (vinculos.length) vinculos.forEach(addRow);
      else addRow({});
      syncMfEndereco();

      document.getElementById("btn-add-c").onclick = () => addRow({});
      document.getElementById("btn-cancel").onclick = () => { window.App.clearFormMode(); this.renderList(root); };
      document.getElementById("btn-save").onclick = async () => {
        const criancas = [];
        rowsEl.querySelectorAll(".inline-row-card").forEach((r) => {
          criancas.push({
            cpf_crianca: r.querySelector(".v-cri").value,
            relacao: r.querySelector(".v-rel").value,
            responsavel: r.querySelector(".v-resp").checked,
          });
        });
        const pessoaMf = UI.collectPessoa("mf");
        if (chkSame.checked) {
          const cri = getCriancaSelecionada();
          if (cri) {
            END_FIELDS.forEach((f) => {
              pessoaMf[f] = cri[f] ?? null;
            });
          }
        }
        try {
          await API.post("/api/membros-familiares", {
            editando,
            pessoa: pessoaMf,
            membro: {
              telefone: document.getElementById("mf-tel").value.trim(),
              e_mail: document.getElementById("mf-email").value.trim(),
              profissao: document.getElementById("mf-prof").value.trim(),
              escolaridade: document.getElementById("mf-esc").value.trim(),
            },
            criancas,
          });
          UI.toast("Membro familiar salvo com sucesso!", "success");
          window.App.clearFormMode();
          this.renderList(root);
        } catch (err) {
          UI.toast(err.message, "error");
        }
      };
    },

    renderRelacaoForm(root, item) {
      window.App.setFormMode(() => this.renderList(root), "Voltar para Relações");
      root.innerHTML = `
        <div class="form-wrap">
          <div class="section-header">
            <div class="section-title-group"><h1>${item ? "Editar Relação Familiar" : "Nova Relação Familiar"}</h1></div>
          </div>
          <div class="form-section">
            <div class="form-grid">
              <div class="field col-12">
                <label for="rel-tipo">Tipo de relação *</label>
                <input id="rel-tipo" type="text" placeholder="Ex: Mãe, Pai, Avó, Tia, Responsável Legal" value="${UI.esc(item ? item.tipo_relacao : "")}" />
              </div>
            </div>
          </div>
          <div class="form-footer">
            <button id="btn-cancel" class="btn btn-secondary" type="button">Cancelar</button>
            <button id="btn-save" class="btn btn-primary" type="button">${UI.icons.save} Salvar Relação</button>
          </div>
        </div>
      `;
      document.getElementById("btn-cancel").onclick = () => { window.App.clearFormMode(); this.renderList(root); };
      document.getElementById("btn-save").onclick = async () => {
        const tipo_relacao = document.getElementById("rel-tipo").value.trim();
        try {
          if (item) await API.put(`/api/relacoes/${item.id}`, { tipo_relacao });
          else await API.post("/api/relacoes", { tipo_relacao });
          UI.toast("Relação salva com sucesso!", "success");
          window.App.clearFormMode();
          this.renderList(root);
        } catch (err) {
          UI.toast(err.message, "error");
        }
      };
    },
  };

  /* -------------------------------------------------------------------
     3. VOLUNTÁRIOS (Voluntários · Pendentes · Disponibilidades)
     ------------------------------------------------------------------- */
  window.App.Pages.voluntarios = {
    _tab: "voluntarios",
    _search: "",

    _getAprovados() {
      return (this._vols || []).filter((v) => v.status_aprovacao === "Aprovado");
    },

    _getPendentes() {
      return (this._vols || []).filter((v) => v.status_aprovacao !== "Aprovado");
    },

    async renderList(root) {
      root.innerHTML = UI.loadingHTML("Carregando voluntários...");
      const [vols, disps, fr] = await Promise.all([
        API.get("/api/voluntarios"),
        API.get("/api/disponibilidades"),
        API.get("/api/frentes"),
      ]);
      this._vols = vols.items;
      this._disps = disps.items;
      this._frentes = fr.items;
      this._draw(root);
      const aprovados = this._getAprovados();
      const pendentes = this._getPendentes();
      UI.setStatus(`${aprovados.length} aprovado(s) · ${pendentes.length} pendente(s) · ${this._disps.length} disponibilidade(s).`);
    },

    _draw(root) {
      const tab = this._tab;
      const aprovados = this._getAprovados();
      const pendentes = this._getPendentes();
      const isVolTab = tab === "voluntarios" || tab === "pendentes";
      let warning = "";
      if (isVolTab && !this._frentes.length) {
        warning = `<div class="warning-banner"><span>⚠️ Cadastre pelo menos 1 Frente antes de cadastrar voluntários.</span><button id="go-frentes" class="btn btn-sm btn-secondary" type="button">Ir para Frentes →</button></div>`;
      } else if (tab === "disponibilidades" && !aprovados.length) {
        warning = `<div class="warning-banner"><span>⚠️ É necessário ter pelo menos 1 Voluntário aprovado para registrar disponibilidades.</span></div>`;
      }

      root.innerHTML = `
        <div class="section-header">
          <div class="section-title-group">
            <h1>Voluntários</h1>
            <p>Equipe, aprovações, documentos e disponibilidade semanal</p>
          </div>
          <div class="section-actions">
            <button id="btn-refresh" class="btn btn-icon" type="button" title="Atualizar">${UI.icons.refresh}</button>
            <button id="btn-add" class="btn btn-fab" type="button">${UI.icons.plus} ${isVolTab ? "Novo Voluntário" : "Nova Disponibilidade"}</button>
          </div>
        </div>
        <div class="subtabs">
          <button class="subtab-btn ${tab === "voluntarios" ? "active" : ""}" data-tab="voluntarios" type="button">Voluntários (${aprovados.length})</button>
          <button class="subtab-btn ${tab === "pendentes" ? "active" : ""}" data-tab="pendentes" type="button">${pendentes.length > 0 ? `<span class="subtab-pending-dot"></span>` : ""}Pendentes (${pendentes.length})</button>
          <button class="subtab-btn ${tab === "disponibilidades" ? "active" : ""}" data-tab="disponibilidades" type="button">Disponibilidades (${this._disps.length})</button>
        </div>
        ${warning}
        <div class="toolbar-row">
          <div class="search-wrap">${UI.icons.search}<input id="search-box" class="search-input" type="text" placeholder="Buscar..." value="${UI.esc(this._search)}" /></div>
          <span class="count-label" id="count-label"></span>
        </div>
        <div class="cards-list" id="cards-list"></div>
      `;

      document.getElementById("btn-refresh").onclick = () => this.renderList(root);
      const gf = document.getElementById("go-frentes");
      if (gf) gf.onclick = () => window.App.openSection("frentes");
      root.querySelectorAll(".subtab-btn").forEach((b) => {
        b.onclick = () => { this._tab = b.dataset.tab; this._search = ""; this._draw(root); };
      });
      document.getElementById("btn-add").onclick = () => {
        if (isVolTab) {
          if (!this._frentes.length) return UI.toast("Cadastre pelo menos 1 Frente primeiro.", "error");
          this.renderVolForm(root, null);
        } else {
          if (!aprovados.length) return UI.toast("Aprove pelo menos 1 Voluntário antes de cadastrar disponibilidades.", "error");
          this.renderDispForm(root, null);
        }
      };
      document.getElementById("search-box").oninput = (e) => { this._search = e.target.value; this._drawCards(root); };
      this._drawCards(root);
    },

    _drawCards(root) {
      const listEl = document.getElementById("cards-list");
      const countEl = document.getElementById("count-label");
      const q = this._search.toLowerCase();
      listEl.innerHTML = "";

      if (this._tab === "voluntarios" || this._tab === "pendentes") {
        const isPendingTab = this._tab === "pendentes";
        const baseList = isPendingTab ? this._getPendentes() : this._getAprovados();
        const items = baseList.filter((v) =>
          `${v.nome} ${v.cpf} ${v.e_mail || ""} ${v.nome_frente || ""} ${v.status_aprovacao || ""}`.toLowerCase().includes(q)
        );
        countEl.textContent = `${items.length} de ${baseList.length} ${isPendingTab ? "pendente(s)" : "voluntário(s) aprovado(s)"}`;
        if (!items.length) {
          const pendentesCount = this._getPendentes().length;
          listEl.innerHTML = isPendingTab
            ? `<div class="empty-state"><h3>Nenhum voluntário pendente</h3><p>${q ? "Tente ajustar o termo da busca." : "Todos os voluntários estão aprovados no momento."}</p></div>`
            : `<div class="empty-state"><h3>Nenhum voluntário aprovado encontrado</h3><p>${q ? "Tente ajustar o termo da busca." : (pendentesCount > 0 ? `Há ${pendentesCount} voluntário(s) aguardando na aba "Pendentes".` : 'Clique em "+ Novo Voluntário" para cadastrar.')}</p></div>`;
          return;
        }
        items.forEach((v) => {
          const stClass =
            v.status_aprovacao === "Aprovado" ? "pill-green" :
            v.status_aprovacao === "Rejeitado" ? "pill-red" : "pill-amber";
          const card = document.createElement("div");
          card.className = "entity-card";
          card.innerHTML = `
            <div class="entity-card-info">
              <div class="entity-card-title-row">
                <span class="entity-icon">${v.lider ? "⭐" : "🤝"}</span>
                <h3 class="entity-title">${UI.esc(v.nome)}</h3>
              </div>
              <div class="entity-sub">CPF: ${UI.esc(v.cpf)}${v.nome_frente ? ` · Frente: ${UI.esc(v.nome_frente)}` : ""}</div>
              <div class="entity-meta">${UI.esc([v.e_mail, v.telefone].filter(Boolean).join(" · ") || "Sem contato")}</div>
              <div class="badges-row">
                <span class="pill ${stClass}">${UI.esc(v.status_aprovacao || "Pendente")}</span>
                ${v.lider ? `<span class="pill pill-blue">Líder</span>` : ""}
                ${v.tamanho_arquivo > 0 ? `<span class="pill pill-blue">📎 Anexo (${UI.formatBytes(v.tamanho_arquivo)})</span>` : ""}
              </div>
            </div>
            <div class="entity-actions">
              <button class="btn btn-edit" type="button">${UI.icons.edit} Editar</button>
              <button class="btn btn-delete" type="button">${UI.icons.trash} Excluir</button>
            </div>
          `;
          UI.bindCardClick(card, () => this.renderVolDetail(root, v));
          card.querySelector(".btn-edit").onclick = () => this.renderVolForm(root, v);
          card.querySelector(".btn-delete").onclick = async () => {
            const ok = await UI.confirm("Excluir Voluntário", `Deseja excluir "${v.nome}"?`);
            if (!ok) return;
            try {
              await API.del(`/api/voluntarios/${encodeURIComponent(v.cpf)}`);
              UI.toast("Voluntário excluído.", "success");
              this.renderList(root);
            } catch (err) {
              UI.toast(err.message, "error");
            }
          };
          listEl.appendChild(card);
        });
      } else {
        const items = this._disps.filter((d) =>
          `${d.nome_voluntario} ${d.dia_semana} ${d.nome_frente || ""}`.toLowerCase().includes(q)
        );
        countEl.textContent = `${items.length} de ${this._disps.length} disponibilidade(s)`;
        if (!items.length) {
          listEl.innerHTML = `<div class="empty-state"><h3>Nenhuma disponibilidade cadastrada</h3><p>Clique em "+ Nova Disponibilidade" para adicionar horários.</p></div>`;
          return;
        }
        items.forEach((d) => {
          const card = document.createElement("div");
          card.className = "entity-card";
          card.innerHTML = `
            <div class="entity-card-info">
              <div class="entity-card-title-row">
                <span class="entity-icon">🕒</span>
                <h3 class="entity-title">${UI.esc(d.nome_voluntario)}</h3>
              </div>
              <div class="entity-sub">${UI.esc(d.dia_semana)} · ${UI.esc(String(d.hora_i).slice(0, 5))} às ${UI.esc(String(d.hora_f).slice(0, 5))}</div>
              ${d.nome_frente ? `<div class="entity-meta">Frente: ${UI.esc(d.nome_frente)}</div>` : ""}
            </div>
            <div class="entity-actions">
              <button class="btn btn-edit" type="button">${UI.icons.edit} Editar</button>
              <button class="btn btn-delete" type="button">${UI.icons.trash} Excluir</button>
            </div>
          `;
          UI.bindCardClick(card, () => this.renderDispDetail(root, d));
          card.querySelector(".btn-edit").onclick = () => this.renderDispForm(root, d);
          card.querySelector(".btn-delete").onclick = async () => {
            const ok = await UI.confirm("Excluir Disponibilidade", `Remover horário de ${d.nome_voluntario} (${d.dia_semana})?`);
            if (!ok) return;
            try {
              await API.del(`/api/disponibilidades/${d.id}`);
              UI.toast("Disponibilidade excluída.", "success");
              this.renderList(root);
            } catch (err) {
              UI.toast(err.message, "error");
            }
          };
          listEl.appendChild(card);
        });
      }
    },

    renderVolDetail(root, v) {
      const stClass =
        v.status_aprovacao === "Aprovado" ? "pill-green" :
        v.status_aprovacao === "Rejeitado" ? "pill-red" : "pill-amber";
      const badges = [`<span class="pill ${stClass}">${UI.esc(v.status_aprovacao || "Pendente")}</span>`];
      if (v.lider) badges.push(`<span class="pill pill-blue">Líder</span>`);
      if (v.nome_frente) badges.push(`<span class="pill pill-blue">Frente: ${UI.esc(v.nome_frente)}</span>`);

      const dispsVol = (this._disps || []).filter((d) => d.cpf_pessoa === v.cpf);
      const dispsHTML = dispsVol.length
        ? `<div class="detail-sublist">${dispsVol
            .map(
              (d) => `
                <div class="detail-subitem">
                  <div class="detail-subitem-main">
                    <span class="detail-subitem-title">${UI.esc(d.dia_semana)}</span>
                    <span class="detail-subitem-sub">${UI.esc(String(d.hora_i).slice(0, 5))} às ${UI.esc(String(d.hora_f).slice(0, 5))}</span>
                  </div>
                </div>
              `
            )
            .join("")}</div>`
        : `<div class="detail-empty">Nenhuma disponibilidade semanal cadastrada para este voluntário.</div>`;

      const anexoHTML = v.tamanho_arquivo > 0
        ? `<div style="display:flex;align-items:center;gap:10px;flex-wrap:wrap;">
             <span>Arquivo salvo (${UI.esc(UI.formatBytes(v.tamanho_arquivo))})</span>
             <a class="btn btn-soft btn-sm" href="/api/voluntarios/${encodeURIComponent(v.cpf)}/arquivo" target="_blank">${UI.icons.download} Baixar</a>
           </div>`
        : `<span class="detail-value is-empty">Nenhum arquivo anexado</span>`;

      UI.renderDetailView(root, {
        title: v.nome,
        subtitle: `Voluntário · CPF ${v.cpf}`,
        icon: v.lider ? "⭐" : "🤝",
        badges,
        backLabel: this._tab === "pendentes" ? "Voltar para Pendentes" : "Voltar para Voluntários",
        onBack: () => this._draw(root),
        sections: [
          ...UI.pessoaDetailSections(v),
          {
            title: "Dados de voluntariado",
            fields: [
              { label: "Frente", value: v.nome_frente, col: 4 },
              {
                label: "Status de aprovação",
                col: 4,
                html: `<span class="pill ${stClass}">${UI.esc(v.status_aprovacao || "Pendente")}</span>`,
              },
              { label: "É líder da frente?", value: UI.formatBool(v.lider), col: 4 },
              { label: "E-mail", value: v.e_mail, col: 6 },
              { label: "Telefone", value: v.telefone, col: 6 },
              { label: "Data de emissão da certidão", value: v.data_emissao ? UI.formatDateBR(v.data_emissao) : "", col: 4 },
              { label: "Documento / Comprovante", col: 8, html: anexoHTML },
            ],
          },
          {
            title: "Disponibilidades cadastradas",
            badge: `${dispsVol.length} horário(s)`,
            html: dispsHTML,
          },
        ],
      });
    },

    renderDispDetail(root, d) {
      UI.renderDetailView(root, {
        title: d.nome_voluntario,
        subtitle: `Disponibilidade #${d.id} · ${d.dia_semana}`,
        icon: "🕒",
        backLabel: "Voltar para Disponibilidades",
        onBack: () => this._draw(root),
        sections: [
          {
            title: "Dados da disponibilidade",
            fields: [
              { label: "ID", value: `#${d.id}`, col: 3 },
              { label: "Voluntário", value: d.nome_voluntario, col: 9 },
              { label: "CPF do voluntário", value: d.cpf_pessoa, col: 6 },
              { label: "Frente", value: d.nome_frente, col: 6 },
              { label: "Dia da semana", value: d.dia_semana, col: 4 },
              { label: "Hora início", value: String(d.hora_i || "").slice(0, 5), col: 4 },
              { label: "Hora término", value: String(d.hora_f || "").slice(0, 5), col: 4 },
            ],
          },
        ],
      });
    },

    renderVolForm(root, item) {
      window.App.setFormMode(() => this.renderList(root), "Voltar para Voluntários");
      const editando = Boolean(item);
      const d = item || {};
      const statusOpts = window.App.state.enums.status_aprovacao_enum || [
        "Aprovado", "Aguardando aprovação", "Aguardando comprovante criminal", "Rejeitado",
      ];

      let fileState = { modified: !editando, base64: null, existingSize: d.tamanho_arquivo || 0, fileName: "" };

      root.innerHTML = `
        <div class="form-wrap">
          <div class="section-header">
            <div class="section-title-group"><h1>${editando ? "Editar Voluntário" : "Novo Voluntário"}</h1></div>
          </div>
          <div class="form-section">
            <div class="form-section-head"><h2 class="form-section-title">Dados pessoais</h2></div>
            ${UI.pessoaFieldsHTML("vol", d, editando)}
          </div>
          <div class="form-section">
            <div class="form-section-head"><h2 class="form-section-title">Dados de voluntariado</h2></div>
            <div class="form-grid">
              <div class="field col-6"><label for="v-email">E-mail</label><input id="v-email" type="email" value="${UI.esc(d.e_mail || "")}" /></div>
              <div class="field col-6"><label for="v-tel">Telefone</label><input id="v-tel" type="text" value="${UI.esc(d.telefone || "")}" /></div>
              <div class="field col-4"><label for="v-frente">Frente *</label><select id="v-frente">${UI.optionsHTML(this._frentes, "id", (f) => f.nome, d.id_frente)}</select></div>
              <div class="field col-4"><label for="v-status">Status de aprovação</label><select id="v-status">${UI.optionsHTML(statusOpts, null, null, d.status_aprovacao || "Aguardando aprovação", null)}</select></div>
              <div class="field col-4"><label for="v-emissao">Data emissão certidão</label><input id="v-emissao" type="date" value="${UI.esc((d.data_emissao || "").slice(0, 10))}" /></div>
              <div class="field col-12">
                <div class="check-line"><label class="check-option"><input id="v-lider" type="checkbox" ${d.lider ? "checked" : ""} /> É líder da frente</label></div>
              </div>
              <div class="field col-12">
                <label>Documento / Comprovante (BYTEA)</label>
                <div class="file-box">
                  <span id="v-file-info" class="file-box-info"></span>
                  <div class="file-box-actions">
                    <input id="v-file-input" type="file" class="hidden" />
                    <button id="v-file-pick" class="btn btn-secondary btn-sm" type="button">${UI.icons.upload} Selecionar arquivo</button>
                    <a id="v-file-dl" class="btn btn-soft btn-sm hidden" href="${editando ? `/api/voluntarios/${encodeURIComponent(d.cpf)}/arquivo` : "#"}" target="_blank">${UI.icons.download} Baixar</a>
                    <button id="v-file-clear" class="btn btn-delete btn-sm hidden" type="button">Remover</button>
                  </div>
                </div>
              </div>
            </div>
          </div>
          <div class="form-footer">
            <button id="btn-cancel" class="btn btn-secondary" type="button">Cancelar</button>
            <button id="btn-save" class="btn btn-primary" type="button">${UI.icons.save} Salvar Voluntário</button>
          </div>
        </div>
      `;

      const updateFileUI = () => {
        const info = document.getElementById("v-file-info");
        const dl = document.getElementById("v-file-dl");
        const clr = document.getElementById("v-file-clear");
        if (fileState.base64) {
          info.textContent = `Novo arquivo selecionado: ${fileState.fileName}`;
          dl.classList.add("hidden");
          clr.classList.remove("hidden");
        } else if (!fileState.modified && fileState.existingSize > 0) {
          info.textContent = `Arquivo salvo no banco (${UI.formatBytes(fileState.existingSize)})`;
          dl.classList.remove("hidden");
          clr.classList.remove("hidden");
        } else {
          info.textContent = "Nenhum arquivo anexado";
          dl.classList.add("hidden");
          clr.classList.add("hidden");
        }
      };
      updateFileUI();

      document.getElementById("v-file-pick").onclick = () => document.getElementById("v-file-input").click();
      document.getElementById("v-file-input").onchange = async (e) => {
        const f = e.target.files[0];
        if (!f) return;
        fileState.base64 = await UI.fileToBase64(f);
        fileState.fileName = `${f.name} (${UI.formatBytes(f.size)})`;
        fileState.modified = true;
        updateFileUI();
      };
      document.getElementById("v-file-clear").onclick = () => {
        fileState.base64 = null;
        fileState.fileName = "";
        fileState.modified = true;
        document.getElementById("v-file-input").value = "";
        updateFileUI();
      };

      document.getElementById("btn-cancel").onclick = () => { window.App.clearFormMode(); this.renderList(root); };
      document.getElementById("btn-save").onclick = async () => {
        const statusSalvo = document.getElementById("v-status").value;
        try {
          await API.post("/api/voluntarios", {
            editando,
            pessoa: UI.collectPessoa("vol"),
            voluntario: {
              e_mail: document.getElementById("v-email").value.trim(),
              telefone: document.getElementById("v-tel").value.trim(),
              id_frente: document.getElementById("v-frente").value,
              status_aprovacao: statusSalvo,
              data_emissao: document.getElementById("v-emissao").value || null,
              lider: document.getElementById("v-lider").checked,
              alterar_arquivo: fileState.modified,
              arquivo_base64: fileState.base64,
            },
          });
          this._tab = statusSalvo === "Aprovado" ? "voluntarios" : "pendentes";
          this._search = "";
          UI.toast("Voluntário salvo com sucesso!", "success");
          window.App.clearFormMode();
          this.renderList(root);
        } catch (err) {
          UI.toast(err.message, "error");
        }
      };
    },

    renderDispForm(root, item) {
      window.App.setFormMode(() => this.renderList(root), "Voltar para Disponibilidades");
      const d = item || {};
      const dias = window.App.state.enums.dia_semana_enum || [
        "Domingo", "Segunda", "Terça", "Quarta", "Quinta", "Sexta", "Sábado",
      ];
      const volsOpts = this._getAprovados().slice();
      if (d.cpf_pessoa && !volsOpts.some((v) => v.cpf === d.cpf_pessoa)) {
        const atual = (this._vols || []).find((v) => v.cpf === d.cpf_pessoa);
        if (atual) volsOpts.unshift(atual);
      }
      root.innerHTML = `
        <div class="form-wrap">
          <div class="section-header"><div class="section-title-group"><h1>${item ? "Editar Disponibilidade" : "Nova Disponibilidade"}</h1></div></div>
          <div class="form-section">
            <div class="form-grid">
              <div class="field col-12"><label for="d-vol">Voluntário *</label><select id="d-vol">${UI.optionsHTML(volsOpts, "cpf", (v) => `${v.nome} (${v.cpf})${v.status_aprovacao !== "Aprovado" ? ` — ${v.status_aprovacao || "Pendente"}` : ""}`, d.cpf_pessoa || "")}</select></div>
              <div class="field col-4"><label for="d-dia">Dia da semana *</label><select id="d-dia">${UI.optionsHTML(dias, null, null, d.dia_semana || "Sábado", null)}</select></div>
              <div class="field col-4"><label for="d-hi">Hora início *</label><input id="d-hi" type="time" value="${UI.esc(String(d.hora_i || "08:00").slice(0, 5))}" /></div>
              <div class="field col-4"><label for="d-hf">Hora término *</label><input id="d-hf" type="time" value="${UI.esc(String(d.hora_f || "12:00").slice(0, 5))}" /></div>
            </div>
          </div>
          <div class="form-footer">
            <button id="btn-cancel" class="btn btn-secondary" type="button">Cancelar</button>
            <button id="btn-save" class="btn btn-primary" type="button">${UI.icons.save} Salvar Disponibilidade</button>
          </div>
        </div>
      `;
      document.getElementById("btn-cancel").onclick = () => { window.App.clearFormMode(); this.renderList(root); };
      document.getElementById("btn-save").onclick = async () => {
        const payload = {
          cpf_pessoa: document.getElementById("d-vol").value,
          dia_semana: document.getElementById("d-dia").value,
          hora_i: document.getElementById("d-hi").value,
          hora_f: document.getElementById("d-hf").value,
        };
        try {
          if (item) await API.put(`/api/disponibilidades/${item.id}`, payload);
          else await API.post("/api/disponibilidades", payload);
          UI.toast("Disponibilidade salva!", "success");
          window.App.clearFormMode();
          this.renderList(root);
        } catch (err) {
          UI.toast(err.message, "error");
        }
      };
    },
  };
})();
