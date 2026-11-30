/* =====================================================================
   Páginas Operacionais: Produtos, Doações, Repasses, Eventos, Despesas e Relatórios SQL
   ===================================================================== */

window.App = window.App || {};
window.App.Pages = window.App.Pages || {};

(function () {
  const { API, UI } = window.App;

  /* -------------------------------------------------------------------
     4. PRODUTOS
     ------------------------------------------------------------------- */
  window.App.Pages.produtos = {
    _filter: "Todos",
    _search: "",

    async renderList(root) {
      root.innerHTML = UI.loadingHTML("Carregando produtos e saldos...");
      const { items } = await API.get("/api/produtos");
      this._items = items;
      this._draw(root);
      UI.setStatus(`${items.length} produto(s) carregado(s).`);
    },

    _draw(root) {
      const tipos = ["Todos", "Alimento", "Vestuario", "Brinquedo", "Limpeza", "Outro"];
      root.innerHTML = `
        <div class="section-header">
          <div class="section-title-group">
            <h1>Produtos & Estoque</h1>
            <p>Especializações de produto com saldo disponível calculado em tempo real</p>
          </div>
          <div class="section-actions">
            <button id="btn-refresh" class="btn btn-icon" type="button" title="Atualizar">${UI.icons.refresh}</button>
            <button id="btn-add" class="btn btn-fab" type="button">${UI.icons.plus} Novo Produto</button>
          </div>
        </div>
        <div class="subtabs">
          ${tipos.map((t) => `<button class="subtab-btn ${this._filter === t ? "active" : ""}" data-tipo="${t}" type="button">${t}</button>`).join("")}
        </div>
        <div class="toolbar-row">
          <div class="search-wrap">${UI.icons.search}<input id="search-box" class="search-input" type="text" placeholder="Buscar produto..." value="${UI.esc(this._search)}" /></div>
          <span class="count-label" id="count-label"></span>
        </div>
        <div class="cards-list" id="cards-list"></div>
      `;

      document.getElementById("btn-refresh").onclick = () => this.renderList(root);
      document.getElementById("btn-add").onclick = () => this.renderForm(root, null);
      root.querySelectorAll(".subtab-btn").forEach((b) => {
        b.onclick = () => { this._filter = b.dataset.tipo; this._draw(root); };
      });
      document.getElementById("search-box").oninput = (e) => { this._search = e.target.value; this._drawCards(root); };
      this._drawCards(root);
    },

    _drawCards(root) {
      const listEl = document.getElementById("cards-list");
      const countEl = document.getElementById("count-label");
      const q = this._search.toLowerCase();
      const filtered = this._items.filter((p) => {
        const matchTipo =
          this._filter === "Todos" ||
          p.tipo_produto === this._filter ||
          (this._filter === "Outro" && p.tipo_produto.toLowerCase().startsWith("outro"));
        const matchQ = `${p.descricao} ${p.tipo_produto}`.toLowerCase().includes(q);
        return matchTipo && matchQ;
      });
      countEl.textContent = `${filtered.length} de ${this._items.length} produto(s)`;
      listEl.innerHTML = "";
      if (!filtered.length) {
        listEl.innerHTML = `<div class="empty-state"><h3>Nenhum produto encontrado</h3><p>Clique em "+ Novo Produto" para cadastrar.</p></div>`;
        return;
      }

      const iconMap = { Alimento: "🥫", Vestuario: "👕", Brinquedo: "🧸", Limpeza: "🧼" };
      filtered.forEach((p) => {
        let extra = "";
        if (p.tipo_produto === "Alimento") extra = [p.alimento_unidade, p.alimento_qtd_unitaria ? `Qtd unit.: ${p.alimento_qtd_unitaria}` : ""].filter(Boolean).join(" · ");
        else if (p.tipo_produto === "Vestuario") extra = [p.vestuario_tamanho ? `Tam: ${p.vestuario_tamanho}` : "", p.vestuario_genero ? `Gênero: ${p.vestuario_genero}` : ""].filter(Boolean).join(" · ");
        else if (p.tipo_produto === "Brinquedo") extra = p.brinquedo_faixa_etaria ? `Faixa etária: ${p.brinquedo_faixa_etaria}` : "";
        else if (p.tipo_produto === "Limpeza") extra = [p.limpeza_unidade, p.limpeza_qtd_unitaria ? `Qtd unit.: ${p.limpeza_qtd_unitaria}` : ""].filter(Boolean).join(" · ");

        const saldoClass = p.saldo_disponivel > 0 ? "pill-green" : (p.saldo_disponivel === 0 ? "pill-amber" : "pill-red");
        const card = document.createElement("div");
        card.className = "entity-card";
        card.innerHTML = `
          <div class="entity-card-info">
            <div class="entity-card-title-row">
              <span class="entity-icon">${iconMap[p.tipo_produto] || "📦"}</span>
              <h3 class="entity-title">${UI.esc(p.descricao)}</h3>
            </div>
            <div class="entity-sub">Base: ${p.qtd_estoque} · Doado: +${p.total_doado} · Repassado: -${p.total_repassado}</div>
            ${extra ? `<div class="entity-meta">${UI.esc(extra)}</div>` : ""}
            <div class="badges-row">
              <span class="pill pill-blue">${UI.esc(p.tipo_produto)}</span>
              <span class="pill ${saldoClass}">Saldo disponível: ${p.saldo_disponivel}</span>
            </div>
          </div>
          <div class="entity-actions">
            <button class="btn btn-edit" type="button">${UI.icons.edit} Editar</button>
            <button class="btn btn-delete" type="button">${UI.icons.trash} Excluir</button>
          </div>
        `;
        UI.bindCardClick(card, () => this.renderDetail(root, p));
        card.querySelector(".btn-edit").onclick = () => this.renderForm(root, p);
        card.querySelector(".btn-delete").onclick = async () => {
          const ok = await UI.confirm("Excluir Produto", `Deseja excluir o produto "${p.descricao}"?`);
          if (!ok) return;
          try {
            await API.del(`/api/produtos/${p.id}`);
            UI.toast("Produto excluído.", "success");
            this.renderList(root);
          } catch (err) {
            UI.toast(err.message, "error");
          }
        };
        listEl.appendChild(card);
      });
    },

    renderDetail(root, p) {
      const iconMap = { Alimento: "🥫", Vestuario: "👕", Brinquedo: "🧸", Limpeza: "🧼" };
      const saldoClass = p.saldo_disponivel > 0 ? "pill-green" : (p.saldo_disponivel === 0 ? "pill-amber" : "pill-red");
      const sections = [
        {
          title: "Dados gerais do produto",
          fields: [
            { label: "ID", value: `#${p.id}`, col: 3 },
            { label: "Descrição", value: p.descricao, col: 9 },
            { label: "Categoria", value: p.tipo_produto, col: 4 },
            { label: "Estoque inicial (base)", value: String(p.qtd_estoque ?? 0), col: 4 },
            {
              label: "Saldo disponível",
              col: 4,
              html: `<span class="pill ${saldoClass}">${UI.esc(p.saldo_disponivel)}</span>`,
            },
            { label: "Total doado", value: `+${p.total_doado ?? 0}`, col: 6 },
            { label: "Total repassado", value: `-${p.total_repassado ?? 0}`, col: 6 },
          ],
        },
      ];

      if (p.tipo_produto === "Alimento") {
        sections.push({
          title: "Detalhes de Alimento",
          fields: [
            { label: "Unidade de medida", value: p.alimento_unidade, col: 6 },
            { label: "Quantidade unitária", value: p.alimento_qtd_unitaria, col: 6 },
          ],
        });
      } else if (p.tipo_produto === "Vestuario") {
        sections.push({
          title: "Detalhes de Vestuário",
          fields: [
            { label: "Tamanho", value: p.vestuario_tamanho, col: 6 },
            { label: "Gênero", value: UI.formatGeneroVestuario(p.vestuario_genero), col: 6 },
          ],
        });
      } else if (p.tipo_produto === "Brinquedo") {
        sections.push({
          title: "Detalhes de Brinquedo",
          fields: [
            { label: "Faixa etária", value: p.brinquedo_faixa_etaria, col: 12 },
          ],
        });
      } else if (p.tipo_produto === "Limpeza") {
        sections.push({
          title: "Detalhes de Limpeza",
          fields: [
            { label: "Unidade de medida", value: p.limpeza_unidade, col: 6 },
            { label: "Quantidade unitária", value: p.limpeza_qtd_unitaria, col: 6 },
          ],
        });
      }

      UI.renderDetailView(root, {
        title: p.descricao,
        subtitle: `Produto #${p.id} · ${p.tipo_produto}`,
        icon: iconMap[p.tipo_produto] || "📦",
        badges: [
          `<span class="pill pill-blue">${UI.esc(p.tipo_produto)}</span>`,
          `<span class="pill ${saldoClass}">Saldo disponível: ${UI.esc(p.saldo_disponivel)}</span>`,
        ],
        backLabel: "Voltar para Produtos",
        onBack: () => this._draw(root),
        sections,
      });
    },

    renderForm(root, item) {
      window.App.setFormMode(() => this.renderList(root), "Voltar para Produtos");
      const editando = Boolean(item);
      const d = item || {};
      const tipos = window.App.state.enums.tipo_produto_enum || ["Alimento", "Vestuario", "Brinquedo", "Limpeza", "Outro"];
      const tipoAtual = d.tipo_produto || (this._filter !== "Todos" ? this._filter : tipos[0]);

      root.innerHTML = `
        <div class="form-wrap">
          <div class="section-header"><div class="section-title-group"><h1>${editando ? "Editar Produto" : "Novo Produto"}</h1></div></div>
          <div class="form-section">
            <div class="form-section-head"><h2 class="form-section-title">Dados gerais do produto</h2></div>
            <div class="form-grid">
              <div class="field col-8"><label for="p-desc">Descrição *</label><input id="p-desc" type="text" value="${UI.esc(d.descricao || "")}" placeholder="Ex: Arroz 5kg, Camiseta Infantil..." /></div>
              <div class="field col-4"><label for="p-est">Estoque inicial (base)</label><input id="p-est" type="number" min="0" value="${d.qtd_estoque ?? 0}" /></div>
              <div class="field col-6">
                <label for="p-tipo">Categoria (tipo_produto) *</label>
                <select id="p-tipo" ${editando ? "disabled" : ""}>${UI.optionsHTML(tipos, null, null, tipoAtual, null)}</select>
              </div>
            </div>
          </div>
          <div id="p-spec-box" class="form-section"></div>
          <div class="form-footer">
            <button id="btn-cancel" class="btn btn-secondary" type="button">Cancelar</button>
            <button id="btn-save" class="btn btn-primary" type="button">${UI.icons.save} Salvar Produto</button>
          </div>
        </div>
      `;

      const renderSpec = () => {
        const tipo = document.getElementById("p-tipo").value;
        const box = document.getElementById("p-spec-box");
        if (tipo === "Alimento" || tipo === "Limpeza") {
          const un = tipo === "Alimento" ? d.alimento_unidade : d.limpeza_unidade;
          const qu = tipo === "Alimento" ? d.alimento_qtd_unitaria : d.limpeza_qtd_unitaria;
          box.classList.remove("hidden");
          box.innerHTML = `
            <div class="form-section-head"><h2 class="form-section-title">Detalhes de ${UI.esc(tipo)}</h2></div>
            <div class="form-grid">
              <div class="field col-6"><label for="p-un">Unidade de medida</label><input id="p-un" type="text" placeholder="Ex: kg, L, un, pacote" value="${UI.esc(un || "")}" /></div>
              <div class="field col-6"><label for="p-qu">Quantidade unitária</label><input id="p-qu" type="number" min="0" value="${qu ?? ""}" /></div>
            </div>
          `;
        } else if (tipo === "Vestuario") {
          box.classList.remove("hidden");
          box.innerHTML = `
            <div class="form-section-head"><h2 class="form-section-title">Detalhes de Vestuário</h2></div>
            <div class="form-grid">
              <div class="field col-6"><label for="p-tam">Tamanho</label><input id="p-tam" type="text" placeholder="Ex: P, M, G, 8 anos" value="${UI.esc(d.vestuario_tamanho || "")}" /></div>
              <div class="field col-6">
                <label for="p-gen">Gênero</label>
                <select id="p-gen">
                  <option value="" ${!d.vestuario_genero ? "selected" : ""}>Não informado</option>
                  <option value="F" ${d.vestuario_genero === "F" ? "selected" : ""}>Feminino (F)</option>
                  <option value="M" ${d.vestuario_genero === "M" ? "selected" : ""}>Masculino (M)</option>
                  <option value="U" ${d.vestuario_genero === "U" ? "selected" : ""}>Unissex (U)</option>
                </select>
              </div>
            </div>
          `;
        } else if (tipo === "Brinquedo") {
          box.classList.remove("hidden");
          box.innerHTML = `
            <div class="form-section-head"><h2 class="form-section-title">Detalhes de Brinquedo</h2></div>
            <div class="form-grid">
              <div class="field col-12"><label for="p-faixa">Faixa etária</label><input id="p-faixa" type="text" placeholder="Ex: 3 a 6 anos" value="${UI.esc(d.brinquedo_faixa_etaria || "")}" /></div>
            </div>
          `;
        } else {
          box.classList.add("hidden");
          box.innerHTML = "";
        }
      };
      renderSpec();
      document.getElementById("p-tipo").onchange = renderSpec;

      document.getElementById("btn-cancel").onclick = () => { window.App.clearFormMode(); this.renderList(root); };
      document.getElementById("btn-save").onclick = async () => {
        const tipo = document.getElementById("p-tipo").value;
        const payload = {
          id: item ? item.id : null,
          descricao: document.getElementById("p-desc").value.trim(),
          qtd_estoque: document.getElementById("p-est").value,
          tipo_produto: tipo,
        };
        if (tipo === "Alimento" || tipo === "Limpeza") {
          payload.unidade_medida = document.getElementById("p-un").value.trim();
          payload.qtd_unitaria = document.getElementById("p-qu").value;
        } else if (tipo === "Vestuario") {
          payload.tamanho = document.getElementById("p-tam").value.trim();
          payload.genero = document.getElementById("p-gen").value;
        } else if (tipo === "Brinquedo") {
          payload.faixa_etaria = document.getElementById("p-faixa").value.trim();
        }
        try {
          await API.post("/api/produtos", payload);
          UI.toast("Produto salvo com sucesso!", "success");
          window.App.clearFormMode();
          this.renderList(root);
        } catch (err) {
          UI.toast(err.message, "error");
        }
      };
    },
  };

  /* -------------------------------------------------------------------
     5. DOAÇÕES (Dinheiro ou Produto)
     ------------------------------------------------------------------- */
  window.App.Pages.doacoes = {
    _filter: "Todas",
    _search: "",

    async renderList(root) {
      root.innerHTML = UI.loadingHTML("Carregando doações...");
      const [doa, fr, prod] = await Promise.all([
        API.get("/api/doacoes"),
        API.get("/api/frentes"),
        API.get("/api/produtos"),
      ]);
      this._items = doa.items;
      this._frentes = fr.items;
      this._produtos = prod.items;
      this._draw(root);
      UI.setStatus(`${this._items.length} doação(ões) carregada(s).`);
    },

    _draw(root) {
      const warning = !this._frentes.length
        ? `<div class="warning-banner"><span>⚠️ Cadastre pelo menos 1 Frente antes de registrar doações.</span><button id="go-frentes" class="btn btn-sm btn-secondary" type="button">Ir para Frentes →</button></div>`
        : "";
      root.innerHTML = `
        <div class="section-header">
          <div class="section-title-group">
            <h1>Doações</h1>
            <p>Entradas em dinheiro e doações de produtos para o estoque</p>
          </div>
          <div class="section-actions">
            <button id="btn-refresh" class="btn btn-icon" type="button" title="Atualizar">${UI.icons.refresh}</button>
            <button id="btn-add" class="btn btn-fab" type="button">${UI.icons.plus} Nova Doação</button>
          </div>
        </div>
        <div class="subtabs">
          ${["Todas", "Dinheiro", "Produto"].map((t) => `<button class="subtab-btn ${this._filter === t ? "active" : ""}" data-f="${t}" type="button">${t}</button>`).join("")}
        </div>
        ${warning}
        <div class="toolbar-row">
          <div class="search-wrap">${UI.icons.search}<input id="search-box" class="search-input" type="text" placeholder="Buscar por frente ou tipo..." value="${UI.esc(this._search)}" /></div>
          <span class="count-label" id="count-label"></span>
        </div>
        <div class="cards-list" id="cards-list"></div>
      `;
      document.getElementById("btn-refresh").onclick = () => this.renderList(root);
      const gf = document.getElementById("go-frentes");
      if (gf) gf.onclick = () => window.App.openSection("frentes");
      root.querySelectorAll(".subtab-btn").forEach((b) => {
        b.onclick = () => { this._filter = b.dataset.f; this._draw(root); };
      });
      document.getElementById("btn-add").onclick = () => {
        if (!this._frentes.length) return UI.toast("Cadastre pelo menos 1 Frente primeiro.", "error");
        this.renderForm(root, null);
      };
      document.getElementById("search-box").oninput = (e) => { this._search = e.target.value; this._drawCards(root); };
      this._drawCards(root);
    },

    _drawCards(root) {
      const listEl = document.getElementById("cards-list");
      const countEl = document.getElementById("count-label");
      const q = this._search.toLowerCase();
      const filtered = this._items.filter((d) => {
        const mf = this._filter === "Todas" || d.tipo_doacao === this._filter;
        const mq = `${d.nome_frente || ""} ${d.tipo_doacao} ${UI.formatDateBR(d.data)}`.toLowerCase().includes(q);
        return mf && mq;
      });
      countEl.textContent = `${filtered.length} de ${this._items.length} doação(ões)`;
      listEl.innerHTML = "";
      if (!filtered.length) {
        listEl.innerHTML = `<div class="empty-state"><h3>Nenhuma doação encontrada</h3><p>Clique em "+ Nova Doação" para registrar.</p></div>`;
        return;
      }
      filtered.forEach((d) => {
        const isMoney = d.tipo_doacao === "Dinheiro";
        const titulo = isMoney
          ? `Doação em Dinheiro — ${UI.formatReais(d.valor_dinheiro)}`
          : `Doação de Produtos — ${d.qtd_itens} item(ns) (${d.total_unidades} un.)`;
        const card = document.createElement("div");
        card.className = "entity-card";
        card.innerHTML = `
          <div class="entity-card-info">
            <div class="entity-card-title-row">
              <span class="entity-icon">${isMoney ? "💵" : "🎁"}</span>
              <h3 class="entity-title">${UI.esc(titulo)}</h3>
            </div>
            <div class="entity-sub">Data: ${UI.formatDateBR(d.data)}${d.nome_frente ? ` · Frente: ${UI.esc(d.nome_frente)}` : ""}</div>
            <div class="badges-row">
              <span class="pill ${isMoney ? "pill-green" : "pill-blue"}">${UI.esc(d.tipo_doacao)}</span>
              <span class="pill pill-blue">#${d.id}</span>
            </div>
          </div>
          <div class="entity-actions">
            <button class="btn btn-edit" type="button">${UI.icons.edit} Editar</button>
            <button class="btn btn-delete" type="button">${UI.icons.trash} Excluir</button>
          </div>
        `;
        UI.bindCardClick(card, () => this.renderDetail(root, d));
        card.querySelector(".btn-edit").onclick = () => this.renderForm(root, d);
        card.querySelector(".btn-delete").onclick = async () => {
          const ok = await UI.confirm("Excluir Doação", `Deseja excluir a doação #${d.id}?`);
          if (!ok) return;
          try {
            await API.del(`/api/doacoes/${d.id}`);
            UI.toast("Doação excluída.", "success");
            this.renderList(root);
          } catch (err) {
            UI.toast(err.message, "error");
          }
        };
        listEl.appendChild(card);
      });
    },

    async renderDetail(root, d) {
      const isMoney = d.tipo_doacao === "Dinheiro";
      let itens = [];
      if (!isMoney) {
        root.innerHTML = UI.loadingHTML("Carregando itens da doação...");
        try {
          const res = await API.get(`/api/doacoes/${d.id}/itens`);
          itens = res.items || [];
        } catch (err) {
          UI.toast(err.message, "error");
        }
      }

      const sections = [
        {
          title: "Dados da Doação",
          fields: [
            { label: "ID", value: `#${d.id}`, col: 3 },
            {
              label: "Tipo de doação",
              col: 3,
              html: `<span class="pill ${isMoney ? "pill-green" : "pill-blue"}">${UI.esc(d.tipo_doacao)}</span>`,
            },
            { label: "Data e hora", value: UI.formatDateBR(d.data), col: 3 },
            { label: "Frente", value: d.nome_frente, col: 3 },
          ],
        },
      ];

      if (isMoney) {
        sections.push({
          title: "Valor em Dinheiro",
          fields: [
            { label: "Valor doado", value: UI.formatReais(d.valor_dinheiro), col: 12 },
          ],
        });
      } else {
        const itensHTML = itens.length
          ? `<div class="detail-sublist">${itens
              .map(
                (it) => `
                  <div class="detail-subitem">
                    <div class="detail-subitem-main">
                      <span class="detail-subitem-title">${UI.esc(it.descricao || `Produto #${it.id_produto}`)}</span>
                      <span class="detail-subitem-sub">Produto #${UI.esc(it.id_produto)}</span>
                    </div>
                    <span class="pill pill-blue">${UI.esc(it.qtd)} un.</span>
                  </div>
                `
              )
              .join("")}</div>`
          : `<div class="detail-empty">Nenhum produto registrado nesta doação.</div>`;

        sections.push({
          title: "Produtos Doados",
          badge: `${itens.length} item(ns) · ${d.total_unidades ?? 0} un.`,
          html: itensHTML,
        });
      }

      const titulo = isMoney
        ? `Doação em Dinheiro — ${UI.formatReais(d.valor_dinheiro)}`
        : `Doação de Produtos #${d.id}`;

      UI.renderDetailView(root, {
        title: titulo,
        subtitle: `Doação #${d.id} · ${UI.formatDateBR(d.data)}`,
        icon: isMoney ? "💵" : "🎁",
        badges: [
          `<span class="pill ${isMoney ? "pill-green" : "pill-blue"}">${UI.esc(d.tipo_doacao)}</span>`,
          d.nome_frente ? `<span class="pill pill-blue">Frente: ${UI.esc(d.nome_frente)}</span>` : "",
        ].filter(Boolean),
        backLabel: "Voltar para Doações",
        onBack: () => this._draw(root),
        sections,
      });
    },

    async renderForm(root, item) {
      window.App.setFormMode(() => this.renderList(root), "Voltar para Doações");
      let itensAtuais = [];
      if (item && item.tipo_doacao === "Produto") {
        const res = await API.get(`/api/doacoes/${item.id}/itens`);
        itensAtuais = res.items;
      }
      const d = item || {};
      const tipoInit = d.tipo_doacao || "Dinheiro";

      root.innerHTML = `
        <div class="form-wrap">
          <div class="section-header"><div class="section-title-group"><h1>${item ? `Editar Doação #${item.id}` : "Nova Doação"}</h1></div></div>
          <div class="form-section">
            <div class="form-grid">
              <div class="field col-4"><label for="do-data">Data e hora *</label><input id="do-data" type="datetime-local" value="${UI.esc(d.data || UI.nowDateTimeLocal())}" /></div>
              <div class="field col-4"><label for="do-frente">Frente *</label><select id="do-frente">${UI.optionsHTML(this._frentes, "id", (f) => f.nome, d.id_frente)}</select></div>
              <div class="field col-4">
                <label>Tipo de doação *</label>
                <div class="radio-group">
                  <label class="radio-option"><input type="radio" name="do-tipo" value="Dinheiro" ${tipoInit === "Dinheiro" ? "checked" : ""} /> Dinheiro</label>
                  <label class="radio-option"><input type="radio" name="do-tipo" value="Produto" ${tipoInit === "Produto" ? "checked" : ""} /> Produto</label>
                </div>
              </div>
            </div>
          </div>

          <div id="do-money-sec" class="form-section">
            <div class="form-section-head"><h2 class="form-section-title">Valor em Dinheiro</h2></div>
            <div class="form-grid">
              <div class="field col-6"><label for="do-val">Valor (R$) *</label><input id="do-val" type="text" placeholder="Ex: 150,00" value="${d.valor_dinheiro != null ? UI.esc(String(d.valor_dinheiro).replace(".", ",")) : ""}" /></div>
            </div>
          </div>

          <div id="do-prod-sec" class="form-section">
            <div class="form-section-head">
              <h2 class="form-section-title">Produtos Doados *</h2>
              <button id="btn-add-item" class="btn btn-soft" type="button">${UI.icons.plus} Adicionar Produto</button>
            </div>
            ${!this._produtos.length ? `<div class="warning-banner"><span>⚠️ Cadastre produtos primeiro para registrar doações de itens.</span><button id="go-prod" class="btn btn-sm btn-secondary" type="button">Ir para Produtos →</button></div>` : ""}
            <div id="do-items" class="inline-rows"></div>
          </div>

          <div class="form-footer">
            <button id="btn-cancel" class="btn btn-secondary" type="button">Cancelar</button>
            <button id="btn-save" class="btn btn-primary" type="button">${UI.icons.save} Salvar Doação</button>
          </div>
        </div>
      `;

      const gp = document.getElementById("go-prod");
      if (gp) gp.onclick = () => { window.App.clearFormMode(); window.App.openSection("produtos"); };

      const rowsEl = document.getElementById("do-items");
      const addItemRow = (init = {}) => {
        const row = document.createElement("div");
        row.className = "inline-row-card";
        row.innerHTML = `
          <div class="form-grid" style="align-items:end;">
            <div class="field col-8">
              <label>Produto *</label>
              <select class="i-prod">${UI.optionsHTML(this._produtos, "id", (p) => `${p.descricao} (${p.tipo_produto} · saldo: ${p.saldo_disponivel})`, init.id_produto || "")}</select>
            </div>
            <div class="field col-3">
              <label>Quantidade *</label>
              <input type="number" min="1" class="i-qtd" value="${init.qtd || 1}" />
            </div>
            <div class="field col-1" style="grid-column:span 1;align-items:flex-end;">
              <button class="btn btn-remove-row" type="button" title="Remover">✕</button>
            </div>
          </div>
        `;
        row.querySelector(".btn-remove-row").onclick = () => row.remove();
        rowsEl.appendChild(row);
      };

      if (itensAtuais.length) itensAtuais.forEach(addItemRow);
      else if (this._produtos.length) addItemRow({});

      document.getElementById("btn-add-item").onclick = () => {
        if (!this._produtos.length) return UI.toast("Cadastre pelo menos 1 Produto primeiro.", "error");
        addItemRow({});
      };

      const toggleTipo = () => {
        const t = document.querySelector('input[name="do-tipo"]:checked').value;
        document.getElementById("do-money-sec").classList.toggle("hidden", t !== "Dinheiro");
        document.getElementById("do-prod-sec").classList.toggle("hidden", t !== "Produto");
      };
      toggleTipo();
      root.querySelectorAll('input[name="do-tipo"]').forEach((r) => (r.onchange = toggleTipo));

      document.getElementById("btn-cancel").onclick = () => { window.App.clearFormMode(); this.renderList(root); };
      document.getElementById("btn-save").onclick = async () => {
        const tipo = document.querySelector('input[name="do-tipo"]:checked').value;
        const itens = [];
        rowsEl.querySelectorAll(".inline-row-card").forEach((r) => {
          itens.push({ id_produto: r.querySelector(".i-prod").value, qtd: r.querySelector(".i-qtd").value });
        });
        try {
          await API.post("/api/doacoes", {
            id: item ? item.id : null,
            data: document.getElementById("do-data").value,
            id_frente: document.getElementById("do-frente").value,
            tipo_doacao: tipo,
            valor_dinheiro: document.getElementById("do-val").value,
            itens,
          });
          UI.toast("Doação salva com sucesso!", "success");
          window.App.clearFormMode();
          this.renderList(root);
        } catch (err) {
          UI.toast(err.message, "error");
        }
      };
    },
  };

  /* -------------------------------------------------------------------
     6. REPASSES (Com validação de saldo disponível)
     ------------------------------------------------------------------- */
  window.App.Pages.repasses = {
    _search: "",

    async renderList(root) {
      root.innerHTML = UI.loadingHTML("Carregando repasses...");
      const [rep, cri, prod] = await Promise.all([
        API.get("/api/repasses"),
        API.get("/api/criancas"),
        API.get("/api/produtos"),
      ]);
      this._items = rep.items;
      this._criancas = cri.items;
      this._produtos = prod.items;
      this._draw(root);
      UI.setStatus(`${this._items.length} repasse(s) carregado(s).`);
    },

    _draw(root) {
      const warning = (!this._criancas.length || !this._produtos.length)
        ? `<div class="warning-banner"><span>⚠️ Para registrar um repasse, é necessário ter pelo menos 1 Criança e 1 Produto com saldo positivo.</span></div>`
        : "";
      root.innerHTML = `
        <div class="section-header">
          <div class="section-title-group">
            <h1>Repasses</h1>
            <p>Entregas de produtos para crianças com validação automática de estoque</p>
          </div>
          <div class="section-actions">
            <button id="btn-refresh" class="btn btn-icon" type="button" title="Atualizar">${UI.icons.refresh}</button>
            <button id="btn-add" class="btn btn-fab" type="button">${UI.icons.plus} Novo Repasse</button>
          </div>
        </div>
        ${warning}
        <div class="toolbar-row">
          <div class="search-wrap">${UI.icons.search}<input id="search-box" class="search-input" type="text" placeholder="Buscar por criança ou frente..." value="${UI.esc(this._search)}" /></div>
          <span class="count-label" id="count-label"></span>
        </div>
        <div class="cards-list" id="cards-list"></div>
      `;
      document.getElementById("btn-refresh").onclick = () => this.renderList(root);
      document.getElementById("btn-add").onclick = () => {
        if (!this._criancas.length) return UI.toast("Cadastre pelo menos 1 Criança primeiro.", "error");
        if (!this._produtos.length) return UI.toast("Cadastre pelo menos 1 Produto primeiro.", "error");
        this.renderForm(root, null);
      };
      document.getElementById("search-box").oninput = (e) => { this._search = e.target.value; this._drawCards(root); };
      this._drawCards(root);
    },

    _drawCards(root) {
      const listEl = document.getElementById("cards-list");
      const countEl = document.getElementById("count-label");
      const q = this._search.toLowerCase();
      const filtered = this._items.filter((r) =>
        `${r.nome_crianca || ""} ${r.nome_frente || ""} ${UI.formatDateBR(r.data)}`.toLowerCase().includes(q)
      );
      countEl.textContent = `${filtered.length} de ${this._items.length} repasse(s)`;
      listEl.innerHTML = "";
      if (!filtered.length) {
        listEl.innerHTML = `<div class="empty-state"><h3>Nenhum repasse encontrado</h3><p>Clique em "+ Novo Repasse" para registrar uma entrega.</p></div>`;
        return;
      }
      filtered.forEach((r) => {
        const card = document.createElement("div");
        card.className = "entity-card";
        card.innerHTML = `
          <div class="entity-card-info">
            <div class="entity-card-title-row">
              <span class="entity-icon">🚚</span>
              <h3 class="entity-title">Repasse para ${UI.esc(r.nome_crianca || r.cpf_pessoa)}</h3>
            </div>
            <div class="entity-sub">Data: ${UI.formatDateBR(r.data)}${r.nome_frente ? ` · Frente: ${UI.esc(r.nome_frente)}` : ""}</div>
            <div class="badges-row">
              <span class="pill pill-blue">${r.qtd_itens} produto(s) · ${r.total_unidades} unidade(s)</span>
              <span class="pill pill-green">#${r.id}</span>
            </div>
          </div>
          <div class="entity-actions">
            <button class="btn btn-edit" type="button">${UI.icons.edit} Editar</button>
            <button class="btn btn-delete" type="button">${UI.icons.trash} Excluir</button>
          </div>
        `;
        UI.bindCardClick(card, () => this.renderDetail(root, r));
        card.querySelector(".btn-edit").onclick = () => this.renderForm(root, r);
        card.querySelector(".btn-delete").onclick = async () => {
          const ok = await UI.confirm("Excluir Repasse", `Deseja excluir o repasse #${r.id}? O estoque dos itens será restaurado automaticamente.`);
          if (!ok) return;
          try {
            await API.del(`/api/repasses/${r.id}`);
            UI.toast("Repasse excluído.", "success");
            this.renderList(root);
          } catch (err) {
            UI.toast(err.message, "error");
          }
        };
        listEl.appendChild(card);
      });
    },

    async renderDetail(root, r) {
      root.innerHTML = UI.loadingHTML("Carregando itens do repasse...");
      let itens = [];
      try {
        const res = await API.get(`/api/repasses/${r.id}/itens`);
        itens = res.items || [];
      } catch (err) {
        UI.toast(err.message, "error");
      }

      const itensHTML = itens.length
        ? `<div class="detail-sublist">${itens
            .map(
              (it) => `
                <div class="detail-subitem">
                  <div class="detail-subitem-main">
                    <span class="detail-subitem-title">${UI.esc(it.descricao || `Produto #${it.id_produto}`)}</span>
                    <span class="detail-subitem-sub">Produto #${UI.esc(it.id_produto)}</span>
                  </div>
                  <span class="pill pill-green">${UI.esc(it.qtd)} un.</span>
                </div>
              `
            )
            .join("")}</div>`
        : `<div class="detail-empty">Nenhum produto registrado neste repasse.</div>`;

      UI.renderDetailView(root, {
        title: `Repasse para ${r.nome_crianca || r.cpf_pessoa}`,
        subtitle: `Repasse #${r.id} · ${UI.formatDateBR(r.data)}`,
        icon: "🚚",
        badges: [
          `<span class="pill pill-blue">${itens.length} produto(s) · ${r.total_unidades ?? 0} unidade(s)</span>`,
          r.nome_frente ? `<span class="pill pill-green">Frente: ${UI.esc(r.nome_frente)}</span>` : "",
        ].filter(Boolean),
        backLabel: "Voltar para Repasses",
        onBack: () => this._draw(root),
        sections: [
          {
            title: "Dados do Repasse",
            fields: [
              { label: "ID", value: `#${r.id}`, col: 3 },
              { label: "Data e hora", value: UI.formatDateBR(r.data), col: 3 },
              { label: "Frente", value: r.nome_frente, col: 6 },
              { label: "Criança beneficiária", value: r.nome_crianca, col: 8 },
              { label: "CPF da criança", value: r.cpf_pessoa, col: 4 },
            ],
          },
          {
            title: "Produtos do Repasse",
            badge: `${itens.length} item(ns) · ${r.total_unidades ?? 0} un.`,
            html: itensHTML,
          },
        ],
      });
    },

    async renderForm(root, item) {
      window.App.setFormMode(() => this.renderList(root), "Voltar para Repasses");
      const urlProd = item ? `/api/produtos?exclude_repasse_id=${item.id}` : "/api/produtos";
      const [prodRes, itensRes] = await Promise.all([
        API.get(urlProd),
        item ? API.get(`/api/repasses/${item.id}/itens`) : Promise.resolve({ items: [] }),
      ]);
      const produtosSaldo = prodRes.items;
      const itensAtuais = itensRes.items;
      const d = item || {};

      root.innerHTML = `
        <div class="form-wrap">
          <div class="section-header"><div class="section-title-group"><h1>${item ? `Editar Repasse #${item.id}` : "Novo Repasse"}</h1><p>Regra: quantidade <= estoque base + doações - repasses</p></div></div>
          <div class="form-section">
            <div class="form-grid">
              <div class="field col-5" style="grid-column:span 5"><label for="r-data">Data e hora *</label><input id="r-data" type="datetime-local" value="${UI.esc(d.data || UI.nowDateTimeLocal())}" /></div>
              <div class="field col-7" style="grid-column:span 7"><label for="r-cri">Criança beneficiária *</label><select id="r-cri">${UI.optionsHTML(this._criancas, "cpf", (c) => `${c.nome} (${c.cpf})`, d.cpf_pessoa || "")}</select></div>
            </div>
          </div>
          <div class="form-section">
            <div class="form-section-head">
              <h2 class="form-section-title">Produtos do Repasse *</h2>
              <button id="btn-add-item" class="btn btn-soft" type="button">${UI.icons.plus} Adicionar Produto</button>
            </div>
            <div id="r-items" class="inline-rows"></div>
          </div>
          <div class="form-footer">
            <button id="btn-cancel" class="btn btn-secondary" type="button">Cancelar</button>
            <button id="btn-save" class="btn btn-primary" type="button">${UI.icons.save} Salvar Repasse</button>
          </div>
        </div>
      `;

      const rowsEl = document.getElementById("r-items");
      const addRow = (init = {}) => {
        const row = document.createElement("div");
        row.className = "inline-row-card";
        row.innerHTML = `
          <div class="form-grid" style="align-items:end;">
            <div class="field col-8">
              <label>Produto (com saldo disponível) *</label>
              <select class="i-prod">${UI.optionsHTML(produtosSaldo, "id", (p) => `${p.descricao} — disponível: ${p.saldo_disponivel}`, init.id_produto || "")}</select>
            </div>
            <div class="field col-3">
              <label>Quantidade *</label>
              <input type="number" min="1" class="i-qtd" value="${init.qtd || 1}" />
            </div>
            <div class="field col-1" style="grid-column:span 1;align-items:flex-end;">
              <button class="btn btn-remove-row" type="button">✕</button>
            </div>
          </div>
        `;
        row.querySelector(".btn-remove-row").onclick = () => row.remove();
        rowsEl.appendChild(row);
      };

      if (itensAtuais.length) itensAtuais.forEach(addRow);
      else addRow({});

      document.getElementById("btn-add-item").onclick = () => addRow({});
      document.getElementById("btn-cancel").onclick = () => { window.App.clearFormMode(); this.renderList(root); };
      document.getElementById("btn-save").onclick = async () => {
        const itens = [];
        rowsEl.querySelectorAll(".inline-row-card").forEach((r) => {
          itens.push({ id_produto: r.querySelector(".i-prod").value, qtd: r.querySelector(".i-qtd").value });
        });
        try {
          await API.post("/api/repasses", {
            id: item ? item.id : null,
            data: document.getElementById("r-data").value,
            cpf_pessoa: document.getElementById("r-cri").value,
            itens,
          });
          UI.toast("Repasse salvo com sucesso!", "success");
          window.App.clearFormMode();
          this.renderList(root);
        } catch (err) {
          UI.toast(err.message, "error");
        }
      };
    },
  };

  /* -------------------------------------------------------------------
     7. EVENTOS (Escalação + Pauta + Despesas + Imagem)
     ------------------------------------------------------------------- */
  window.App.Pages.eventos = {
    _search: "",

    async renderList(root) {
      root.innerHTML = UI.loadingHTML("Carregando eventos...");
      const [ev, fr, vols, cris, cats, imgs] = await Promise.all([
        API.get("/api/eventos"),
        API.get("/api/frentes"),
        API.get("/api/voluntarios"),
        API.get("/api/criancas"),
        API.get("/api/categorias-despesa"),
        API.get("/api/imagens"),
      ]);
      this._items = ev.items;
      this._frentes = fr.items;
      this._vols = vols.items;
      this._criancas = cris.items;
      this._cats = cats.items;
      this._imagens = imgs.items;
      this._draw(root);
      UI.setStatus(`${this._items.length} evento(s) carregado(s).`);
    },

    _draw(root) {
      const warning = !this._frentes.length
        ? `<div class="warning-banner"><span>⚠️ Cadastre pelo menos 1 Frente antes de criar eventos.</span><button id="go-frentes" class="btn btn-sm btn-secondary" type="button">Ir para Frentes →</button></div>`
        : "";
      root.innerHTML = `
        <div class="section-header">
          <div class="section-title-group">
            <h1>Eventos</h1>
            <p>Organização integrada com voluntários escalados, pauta de crianças e despesas</p>
          </div>
          <div class="section-actions">
            <button id="btn-refresh" class="btn btn-icon" type="button" title="Atualizar">${UI.icons.refresh}</button>
            <button id="btn-add" class="btn btn-fab" type="button">${UI.icons.plus} Novo Evento</button>
          </div>
        </div>
        ${warning}
        <div class="toolbar-row">
          <div class="search-wrap">${UI.icons.search}<input id="search-box" class="search-input" type="text" placeholder="Buscar evento..." value="${UI.esc(this._search)}" /></div>
          <span class="count-label" id="count-label"></span>
        </div>
        <div class="cards-list" id="cards-list"></div>
      `;
      document.getElementById("btn-refresh").onclick = () => this.renderList(root);
      const gf = document.getElementById("go-frentes");
      if (gf) gf.onclick = () => window.App.openSection("frentes");
      document.getElementById("btn-add").onclick = () => {
        if (!this._frentes.length) return UI.toast("Cadastre pelo menos 1 Frente primeiro.", "error");
        this.renderForm(root, null);
      };
      document.getElementById("search-box").oninput = (e) => { this._search = e.target.value; this._drawCards(root); };
      this._drawCards(root);
    },

    _drawCards(root) {
      const listEl = document.getElementById("cards-list");
      const countEl = document.getElementById("count-label");
      const q = this._search.toLowerCase();
      const filtered = this._items.filter((e) =>
        `${e.nome} ${e.nome_frente || ""} ${e.cidade || ""}`.toLowerCase().includes(q)
      );
      countEl.textContent = `${filtered.length} de ${this._items.length} evento(s)`;
      listEl.innerHTML = "";
      if (!filtered.length) {
        listEl.innerHTML = `<div class="empty-state"><h3>Nenhum evento encontrado</h3><p>Clique em "+ Novo Evento" para criar.</p></div>`;
        return;
      }
      filtered.forEach((e) => {
        const local = [e.rua, e.numero ? `nº ${e.numero}` : "", e.bairro, e.cidade, e.estado].filter(Boolean).join(", ");
        const card = document.createElement("div");
        card.className = "entity-card";
        card.innerHTML = `
          <div class="entity-card-info">
            <div class="entity-card-title-row">
              <span class="entity-icon">${e.especial ? "✨" : "📅"}</span>
              <h3 class="entity-title">${UI.esc(e.nome)}</h3>
            </div>
            <div class="entity-sub">${UI.formatDateBR(e.data_hora)}${e.nome_frente ? ` · Frente: ${UI.esc(e.nome_frente)}` : ""}</div>
            ${local ? `<div class="entity-meta">Local: ${UI.esc(local)}</div>` : ""}
            <div class="badges-row">
              ${e.especial ? `<span class="pill pill-amber">Especial</span>` : ""}
              <span class="pill pill-green">${e.total_voluntarios} voluntário(s)</span>
              <span class="pill pill-blue">${e.total_criancas} criança(s)</span>
              <span class="pill pill-blue">${e.total_despesas} despesa(s)</span>
            </div>
          </div>
          <div class="entity-actions">
            <button class="btn btn-edit" type="button">${UI.icons.edit} Editar</button>
            <button class="btn btn-delete" type="button">${UI.icons.trash} Excluir</button>
          </div>
        `;
        UI.bindCardClick(card, () => this.renderDetail(root, e));
        card.querySelector(".btn-edit").onclick = () => this.renderForm(root, e);
        card.querySelector(".btn-delete").onclick = async () => {
          const ok = await UI.confirm("Excluir Evento", `Deseja excluir o evento "${e.nome}"?`);
          if (!ok) return;
          try {
            await API.del(`/api/eventos/${e.id}`);
            UI.toast("Evento excluído.", "success");
            this.renderList(root);
          } catch (err) {
            UI.toast(err.message, "error");
          }
        };
        listEl.appendChild(card);
      });
    },

    async renderDetail(root, e) {
      root.innerHTML = UI.loadingHTML("Carregando detalhes do evento...");
      let rel = { voluntarios: [], pauta: [], despesas: [] };
      try {
        const res = await API.get(`/api/eventos/${e.id}/relacoes`);
        rel = res.relacoes || rel;
      } catch (err) {
        UI.toast(err.message, "error");
      }

      const volByCpf = new Map((this._vols || []).map((v) => [v.cpf, v]));
      const criByCpf = new Map((this._criancas || []).map((c) => [c.cpf, c]));
      const catById = new Map((this._cats || []).map((c) => [String(c.id), c.categoria]));

      const volsHTML = rel.voluntarios.length
        ? `<div class="detail-sublist">${rel.voluntarios
            .map((v) => {
              const found = volByCpf.get(v.cpf_pessoa);
              return `
                <div class="detail-subitem">
                  <div class="detail-subitem-main">
                    <span class="detail-subitem-title">${UI.esc(found ? found.nome : v.cpf_pessoa)}</span>
                    <span class="detail-subitem-sub">CPF: ${UI.esc(v.cpf_pessoa)}</span>
                  </div>
                  ${found && found.lider ? `<span class="pill pill-blue">Líder</span>` : ""}
                </div>
              `;
            })
            .join("")}</div>`
        : `<div class="detail-empty">Nenhum voluntário escalado para este evento.</div>`;

      const pautaHTML = rel.pauta.length
        ? `<div class="detail-sublist">${rel.pauta
            .map((p) => {
              const found = criByCpf.get(p.cpf_pessoa);
              const compClass =
                p.comportamento === "Bom" ? "pill-green" :
                p.comportamento === "Péssimo" ? "pill-red" :
                p.comportamento === "Ruim" ? "pill-amber" : "pill-blue";
              return `
                <div class="detail-subitem">
                  <div class="detail-subitem-main">
                    <span class="detail-subitem-title">${UI.esc(found ? found.nome : p.cpf_pessoa)}</span>
                    <span class="detail-subitem-sub">CPF: ${UI.esc(p.cpf_pessoa)}</span>
                  </div>
                  <span class="pill ${compClass}">${UI.esc(p.comportamento || "Não avaliado")}</span>
                </div>
              `;
            })
            .join("")}</div>`
        : `<div class="detail-empty">Nenhuma criança na pauta deste evento.</div>`;

      const totalDesp = rel.despesas.reduce((acc, item) => acc + Number(item.valor || 0), 0);
      const despsHTML = rel.despesas.length
        ? `<div class="detail-sublist">${rel.despesas
            .map((dp) => {
              const cat = catById.get(String(dp.id_categoriadespesa)) || `Categoria #${dp.id_categoriadespesa}`;
              return `
                <div class="detail-subitem">
                  <div class="detail-subitem-main">
                    <span class="detail-subitem-title">${UI.esc(dp.descricao || cat)}</span>
                    <span class="detail-subitem-sub">${UI.esc(cat)} · ${UI.formatDateBR(dp.data)}</span>
                  </div>
                  <span class="pill pill-blue">${UI.formatReais(dp.valor)}</span>
                </div>
              `;
            })
            .join("")}</div>`
        : `<div class="detail-empty">Nenhuma despesa vinculada a este evento.</div>`;

      const sections = [
        {
          title: "Dados do Evento",
          fields: [
            { label: "ID", value: `#${e.id}`, col: 3 },
            { label: "Nome do evento", value: e.nome, col: 9 },
            { label: "Frente", value: e.nome_frente, col: 4 },
            { label: "Data e hora", value: UI.formatDateBR(e.data_hora), col: 4 },
            { label: "Evento especial?", value: UI.formatBool(e.especial), col: 4 },
            { label: "Programação", value: e.programacao, col: 12 },
          ],
        },
        {
          title: "Local do Evento",
          fields: [
            { label: "Rua", value: e.rua, col: 8 },
            { label: "Número", value: e.numero, col: 4 },
            { label: "Bairro", value: e.bairro, col: 4 },
            { label: "Cidade", value: e.cidade, col: 4 },
            { label: "Estado (UF)", value: e.estado, col: 4 },
          ],
        },
      ];

      if (e.id_imagem) {
        sections.push({
          title: "Imagem do Evento",
          badge: `Imagem #${e.id_imagem}`,
          html: `
            <div class="detail-image-wrap">
              <img class="detail-image-preview" src="/api/imagens/${encodeURIComponent(e.id_imagem)}" alt="Imagem do evento ${UI.esc(e.nome)}" />
              <a class="btn btn-soft btn-sm" href="/api/imagens/${encodeURIComponent(e.id_imagem)}?download=1" target="_blank">${UI.icons.download} Baixar imagem</a>
            </div>
          `,
        });
      }

      sections.push(
        {
          title: "Voluntários Escalados",
          badge: `${rel.voluntarios.length} voluntário(s)`,
          html: volsHTML,
        },
        {
          title: "Pauta de Crianças",
          badge: `${rel.pauta.length} criança(s)`,
          html: pautaHTML,
        },
        {
          title: "Despesas do Evento",
          badge: rel.despesas.length ? `${rel.despesas.length} despesa(s) · Total ${UI.formatReais(totalDesp)}` : "0 despesas",
          html: despsHTML,
        }
      );

      UI.renderDetailView(root, {
        title: e.nome,
        subtitle: `Evento #${e.id} · ${UI.formatDateBR(e.data_hora)}`,
        icon: e.especial ? "✨" : "📅",
        badges: [
          e.especial ? `<span class="pill pill-amber">Especial</span>` : "",
          e.nome_frente ? `<span class="pill pill-blue">Frente: ${UI.esc(e.nome_frente)}</span>` : "",
          `<span class="pill pill-green">${rel.voluntarios.length} voluntário(s)</span>`,
          `<span class="pill pill-blue">${rel.pauta.length} criança(s)</span>`,
        ].filter(Boolean),
        backLabel: "Voltar para Eventos",
        onBack: () => this._draw(root),
        sections,
      });
    },

    async renderForm(root, item) {
      window.App.setFormMode(() => this.renderList(root), "Voltar para Eventos");
      let rel = { voluntarios: [], pauta: [], despesas: [] };
      if (item) {
        const res = await API.get(`/api/eventos/${item.id}/relacoes`);
        rel = res.relacoes;
      }
      const d = item || {};
      const compOpts = window.App.state.enums.comportamento_enum || ["Bom", "Ruim", "Péssimo"];
      let selectedImageId = d.id_imagem || "";

      root.innerHTML = `
        <div class="form-wrap">
          <div class="section-header"><div class="section-title-group"><h1>${item ? `Editar Evento` : "Novo Evento"}</h1></div></div>

          <div class="form-section">
            <div class="form-section-head"><h2 class="form-section-title">Dados do Evento</h2></div>
            <div class="form-grid">
              <div class="field col-8"><label for="e-nome">Nome do evento *</label><input id="e-nome" type="text" value="${UI.esc(d.nome || "")}" /></div>
              <div class="field col-4"><label for="e-frente">Frente *</label><select id="e-frente">${UI.optionsHTML(this._frentes, "id", (f) => f.nome, d.id_frente)}</select></div>
              <div class="field col-4"><label for="e-data">Data e hora</label><input id="e-data" type="datetime-local" value="${UI.esc(d.data_hora || UI.nowDateTimeLocal())}" /></div>
              <div class="field col-4"><label>Evento especial?</label><div class="check-line"><label class="check-option"><input id="e-esp" type="checkbox" ${d.especial ? "checked" : ""} /> Sim, evento especial</label></div></div>
              <div class="field col-4">
                <label for="e-img">Imagem do evento</label>
                <div style="display:flex;gap:6px;">
                  <select id="e-img" style="flex:1;"></select>
                  <input id="e-img-file" type="file" accept="image/*" class="hidden" />
                  <button id="e-img-up" class="btn btn-soft btn-sm" type="button" title="Enviar nova imagem">${UI.icons.upload}</button>
                </div>
              </div>
              <div class="field col-12"><label for="e-prog">Programação</label><textarea id="e-prog" placeholder="Detalhes da programação...">${UI.esc(d.programacao || "")}</textarea></div>
              <div class="field col-8"><label for="e-rua">Rua</label><input id="e-rua" type="text" value="${UI.esc(d.rua || "")}" /></div>
              <div class="field col-4"><label for="e-num">Número</label><input id="e-num" type="text" value="${d.numero ?? ""}" /></div>
              <div class="field col-4"><label for="e-bairro">Bairro</label><input id="e-bairro" type="text" value="${UI.esc(d.bairro || "")}" /></div>
              <div class="field col-4"><label for="e-cid">Cidade</label><input id="e-cid" type="text" value="${UI.esc(d.cidade || "")}" /></div>
              <div class="field col-4"><label for="e-uf">Estado (UF)</label><input id="e-uf" type="text" value="${UI.esc(d.estado || "")}" /></div>
            </div>
          </div>

          <div class="form-section">
            <div class="form-section-head">
              <h2 class="form-section-title">Voluntários Escalados</h2>
              <button id="btn-add-vol" class="btn btn-soft" type="button">${UI.icons.plus} Escalar Voluntário</button>
            </div>
            <div id="ev-vols" class="inline-rows"></div>
          </div>

          <div class="form-section">
            <div class="form-section-head">
              <h2 class="form-section-title">Pauta de Crianças</h2>
              <button id="btn-add-pauta" class="btn btn-soft" type="button">${UI.icons.plus} Adicionar Criança</button>
            </div>
            <div id="ev-pauta" class="inline-rows"></div>
          </div>

          <div class="form-section">
            <div class="form-section-head">
              <h2 class="form-section-title">Despesas do Evento</h2>
              <button id="btn-add-desp" class="btn btn-soft" type="button">${UI.icons.plus} Adicionar Despesa</button>
            </div>
            <div id="ev-desps" class="inline-rows"></div>
          </div>

          <div class="form-footer">
            <button id="btn-cancel" class="btn btn-secondary" type="button">Cancelar</button>
            <button id="btn-save" class="btn btn-primary" type="button">${UI.icons.save} Salvar Evento</button>
          </div>
        </div>
      `;

      const refreshImgSelect = () => {
        const sel = document.getElementById("e-img");
        sel.innerHTML = UI.optionsHTML(
          this._imagens,
          "id",
          (im) => `Imagem #${im.id} (${UI.formatBytes(im.tamanho_bytes)})`,
          selectedImageId,
          "Sem imagem"
        );
      };
      refreshImgSelect();
      document.getElementById("e-img").onchange = (e) => (selectedImageId = e.target.value);
      document.getElementById("e-img-up").onclick = () => document.getElementById("e-img-file").click();
      document.getElementById("e-img-file").onchange = async (e) => {
        const f = e.target.files[0];
        if (!f) return;
        try {
          const b64 = await UI.fileToBase64(f);
          const res = await API.post("/api/imagens", { arquivo_base64: b64 });
          this._imagens.unshift({ id: res.id, tamanho_bytes: res.tamanho_bytes });
          selectedImageId = String(res.id);
          refreshImgSelect();
          UI.toast(`Imagem #${res.id} enviada!`, "success");
        } catch (err) {
          UI.toast(err.message, "error");
        }
      };

      const volsEl = document.getElementById("ev-vols");
      const volsAprovados = (this._vols || []).filter((v) => v.status_aprovacao === "Aprovado");
      const addVolRow = (cpf = "") => {
        const opts = volsAprovados.slice();
        if (cpf && !opts.some((v) => v.cpf === cpf)) {
          const atual = (this._vols || []).find((v) => v.cpf === cpf);
          if (atual) opts.unshift(atual);
        }
        const row = document.createElement("div");
        row.className = "inline-row-card";
        row.innerHTML = `
          <div style="display:flex;gap:10px;align-items:center;">
            <select class="ev-v-cpf" style="flex:1;padding:10px;border-radius:10px;border:1px solid var(--border-strong);background:var(--surface);color:var(--text);">
              ${UI.optionsHTML(opts, "cpf", (v) => `${v.nome} (${v.cpf})${v.status_aprovacao !== "Aprovado" ? ` — ${v.status_aprovacao || "Pendente"}` : ""}`, cpf)}
            </select>
            <button class="btn btn-remove-row" type="button">✕</button>
          </div>
        `;
        row.querySelector(".btn-remove-row").onclick = () => row.remove();
        volsEl.appendChild(row);
      };
      rel.voluntarios.forEach((v) => addVolRow(v.cpf_pessoa));
      document.getElementById("btn-add-vol").onclick = () => {
        if (!volsAprovados.length) return UI.toast("Nenhum voluntário aprovado disponível para escalação.", "info");
        addVolRow();
      };

      const pautaEl = document.getElementById("ev-pauta");
      const addPautaRow = (init = {}) => {
        const row = document.createElement("div");
        row.className = "inline-row-card";
        row.innerHTML = `
          <div class="form-grid" style="align-items:end;">
            <div class="field col-7" style="grid-column:span 7">
              <label>Criança *</label>
              <select class="ev-p-cpf">${UI.optionsHTML(this._criancas, "cpf", (c) => `${c.nome} (${c.cpf})`, init.cpf_pessoa || "")}</select>
            </div>
            <div class="field col-4">
              <label>Comportamento</label>
              <select class="ev-p-comp">${UI.optionsHTML(compOpts, null, null, init.comportamento || "", "Não avaliado")}</select>
            </div>
            <div class="field col-1" style="grid-column:span 1;align-items:flex-end;">
              <button class="btn btn-remove-row" type="button">✕</button>
            </div>
          </div>
        `;
        row.querySelector(".btn-remove-row").onclick = () => row.remove();
        pautaEl.appendChild(row);
      };
      rel.pauta.forEach(addPautaRow);
      document.getElementById("btn-add-pauta").onclick = () => {
        if (!this._criancas.length) return UI.toast("Nenhuma criança cadastrada.", "info");
        addPautaRow();
      };

      const despsEl = document.getElementById("ev-desps");
      const addDespRow = (init = {}) => {
        const row = document.createElement("div");
        row.className = "inline-row-card";
        row.dataset.id = init.id || "";
        row.innerHTML = `
          <div class="form-grid" style="align-items:end;">
            <div class="field col-3"><label>Data/Hora</label><input type="datetime-local" class="ev-d-data" value="${UI.esc(init.data || document.getElementById("e-data").value || UI.nowDateTimeLocal())}" /></div>
            <div class="field col-2" style="grid-column:span 2"><label>Valor (R$) *</label><input type="text" class="ev-d-val" placeholder="0,00" value="${init.valor != null ? UI.esc(String(init.valor).replace(".", ",")) : ""}" /></div>
            <div class="field col-3"><label>Categoria *</label><select class="ev-d-cat">${UI.optionsHTML(this._cats, "id", (c) => c.categoria, init.id_categoriadespesa || "")}</select></div>
            <div class="field col-3"><label>Descrição</label><input type="text" class="ev-d-desc" value="${UI.esc(init.descricao || "")}" /></div>
            <div class="field col-1" style="grid-column:span 1;align-items:flex-end;"><button class="btn btn-remove-row" type="button">✕</button></div>
          </div>
        `;
        row.querySelector(".btn-remove-row").onclick = () => row.remove();
        despsEl.appendChild(row);
      };
      rel.despesas.forEach(addDespRow);
      document.getElementById("btn-add-desp").onclick = () => {
        if (!this._cats.length) return UI.toast("Cadastre categorias em 'Despesas' primeiro.", "info");
        addDespRow();
      };

      document.getElementById("btn-cancel").onclick = () => { window.App.clearFormMode(); this.renderList(root); };
      document.getElementById("btn-save").onclick = async () => {
        const voluntarios = Array.from(volsEl.querySelectorAll(".ev-v-cpf")).map((s) => s.value);
        const pauta = Array.from(pautaEl.querySelectorAll(".inline-row-card")).map((r) => ({
          cpf_pessoa: r.querySelector(".ev-p-cpf").value,
          comportamento: r.querySelector(".ev-p-comp").value || null,
        }));
        const despesas = Array.from(despsEl.querySelectorAll(".inline-row-card")).map((r) => ({
          id: r.dataset.id || null,
          data: r.querySelector(".ev-d-data").value,
          valor: r.querySelector(".ev-d-val").value,
          id_categoriadespesa: r.querySelector(".ev-d-cat").value,
          descricao: r.querySelector(".ev-d-desc").value.trim(),
        }));
        try {
          await API.post("/api/eventos", {
            id: item ? item.id : null,
            nome: document.getElementById("e-nome").value.trim(),
            id_frente: document.getElementById("e-frente").value,
            data_hora: document.getElementById("e-data").value || null,
            especial: document.getElementById("e-esp").checked,
            id_imagem: document.getElementById("e-img").value || null,
            programacao: document.getElementById("e-prog").value.trim(),
            rua: document.getElementById("e-rua").value.trim(),
            numero: document.getElementById("e-num").value.trim(),
            bairro: document.getElementById("e-bairro").value.trim(),
            cidade: document.getElementById("e-cid").value.trim(),
            estado: document.getElementById("e-uf").value.trim(),
            voluntarios,
            pauta,
            despesas,
          });
          UI.toast("Evento salvo com sucesso!", "success");
          window.App.clearFormMode();
          this.renderList(root);
        } catch (err) {
          UI.toast(err.message, "error");
        }
      };
    },
  };

  /* -------------------------------------------------------------------
     8. DESPESAS (Lançamentos · Categorias de Despesa)
     ------------------------------------------------------------------- */
  window.App.Pages.despesas = {
    _tab: "despesas",
    _search: "",

    async renderList(root) {
      root.innerHTML = UI.loadingHTML("Carregando despesas...");
      const [desp, cats, fr, evs] = await Promise.all([
        API.get("/api/despesas"),
        API.get("/api/categorias-despesa"),
        API.get("/api/frentes"),
        API.get("/api/eventos"),
      ]);
      this._desps = desp.items;
      this._cats = cats.items;
      this._frentes = fr.items;
      this._eventos = evs.items;
      this._draw(root);
      UI.setStatus(`${this._desps.length} despesa(s) · ${this._cats.length} categoria(s).`);
    },

    _draw(root) {
      const tab = this._tab;
      const warning = tab === "despesas" && (!this._frentes.length || !this._cats.length)
        ? `<div class="warning-banner"><span>⚠️ Para lançar despesas, cadastre pelo menos 1 Frente e 1 Categoria de Despesa.</span></div>`
        : "";

      root.innerHTML = `
        <div class="section-header">
          <div class="section-title-group">
            <h1>Despesas</h1>
            <p>Lançamentos financeiros, comprovantes e categorias</p>
          </div>
          <div class="section-actions">
            <button id="btn-refresh" class="btn btn-icon" type="button" title="Atualizar">${UI.icons.refresh}</button>
            <button id="btn-add" class="btn btn-fab" type="button">${UI.icons.plus} ${tab === "despesas" ? "Nova Despesa" : "Nova Categoria"}</button>
          </div>
        </div>
        <div class="subtabs">
          <button class="subtab-btn ${tab === "despesas" ? "active" : ""}" data-tab="despesas" type="button">Lançamentos (${this._desps.length})</button>
          <button class="subtab-btn ${tab === "categorias" ? "active" : ""}" data-tab="categorias" type="button">Categorias (${this._cats.length})</button>
        </div>
        ${warning}
        <div class="toolbar-row">
          <div class="search-wrap">${UI.icons.search}<input id="search-box" class="search-input" type="text" placeholder="Buscar..." value="${UI.esc(this._search)}" /></div>
          <span class="count-label" id="count-label"></span>
        </div>
        <div class="cards-list" id="cards-list"></div>
      `;

      document.getElementById("btn-refresh").onclick = () => this.renderList(root);
      root.querySelectorAll(".subtab-btn").forEach((b) => {
        b.onclick = () => { this._tab = b.dataset.tab; this._search = ""; this._draw(root); };
      });
      document.getElementById("btn-add").onclick = () => {
        if (tab === "despesas") {
          if (!this._frentes.length) return UI.toast("Cadastre pelo menos 1 Frente primeiro.", "error");
          if (!this._cats.length) return UI.toast("Cadastre pelo menos 1 Categoria na aba 'Categorias'.", "error");
          this.renderDespForm(root, null);
        } else {
          this.renderCatForm(root, null);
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

      if (this._tab === "despesas") {
        const items = this._desps.filter((d) =>
          `${d.descricao || ""} ${d.nome_categoria || ""} ${d.nome_frente || ""} ${d.nome_evento || ""}`.toLowerCase().includes(q)
        );
        countEl.textContent = `${items.length} de ${this._desps.length} lançamento(s)`;
        if (!items.length) {
          listEl.innerHTML = `<div class="empty-state"><h3>Nenhuma despesa encontrada</h3><p>Clique em "+ Nova Despesa" para lançar.</p></div>`;
          return;
        }
        items.forEach((d) => {
          const card = document.createElement("div");
          card.className = "entity-card";
          card.innerHTML = `
            <div class="entity-card-info">
              <div class="entity-card-title-row">
                <span class="entity-icon">💸</span>
                <h3 class="entity-title">${UI.formatReais(d.valor)}${d.descricao ? ` — ${UI.esc(d.descricao)}` : ""}</h3>
              </div>
              <div class="entity-sub">Data: ${UI.formatDateBR(d.data)}${d.nome_frente ? ` · Frente: ${UI.esc(d.nome_frente)}` : ""}</div>
              <div class="badges-row">
                ${d.nome_categoria ? `<span class="pill pill-blue">${UI.esc(d.nome_categoria)}</span>` : ""}
                ${d.nome_evento ? `<span class="pill pill-amber">Evento: ${UI.esc(d.nome_evento)}</span>` : ""}
                ${d.tamanho_comprovante > 0 ? `<span class="pill pill-green">📎 Comprovante (${UI.formatBytes(d.tamanho_comprovante)})</span>` : ""}
              </div>
            </div>
            <div class="entity-actions">
              <button class="btn btn-edit" type="button">${UI.icons.edit} Editar</button>
              <button class="btn btn-delete" type="button">${UI.icons.trash} Excluir</button>
            </div>
          `;
          UI.bindCardClick(card, () => this.renderDespDetail(root, d));
          card.querySelector(".btn-edit").onclick = () => this.renderDespForm(root, d);
          card.querySelector(".btn-delete").onclick = async () => {
            const ok = await UI.confirm("Excluir Despesa", `Excluir a despesa #${d.id} (${UI.formatReais(d.valor)})?`);
            if (!ok) return;
            try {
              await API.del(`/api/despesas/${d.id}`);
              UI.toast("Despesa excluída.", "success");
              this.renderList(root);
            } catch (err) {
              UI.toast(err.message, "error");
            }
          };
          listEl.appendChild(card);
        });
      } else {
        const items = this._cats.filter((c) => (c.categoria || "").toLowerCase().includes(q));
        countEl.textContent = `${items.length} de ${this._cats.length} categoria(s)`;
        if (!items.length) {
          listEl.innerHTML = `<div class="empty-state"><h3>Nenhuma categoria encontrada</h3><p>Ex: Alimentação, Transporte, Material Pedagógico.</p></div>`;
          return;
        }
        items.forEach((c) => {
          const card = document.createElement("div");
          card.className = "entity-card";
          card.innerHTML = `
            <div class="entity-card-info">
              <div class="entity-card-title-row"><span class="entity-icon">🏷️</span><h3 class="entity-title">${UI.esc(c.categoria)}</h3></div>
              <div class="entity-meta">ID #${c.id}</div>
            </div>
            <div class="entity-actions">
              <button class="btn btn-edit" type="button">${UI.icons.edit} Editar</button>
              <button class="btn btn-delete" type="button">${UI.icons.trash} Excluir</button>
            </div>
          `;
          UI.bindCardClick(card, () => this.renderCatDetail(root, c));
          card.querySelector(".btn-edit").onclick = () => this.renderCatForm(root, c);
          card.querySelector(".btn-delete").onclick = async () => {
            const ok = await UI.confirm("Excluir Categoria", `Deseja excluir a categoria "${c.categoria}"?`);
            if (!ok) return;
            try {
              await API.del(`/api/categorias-despesa/${c.id}`);
              UI.toast("Categoria excluída.", "success");
              this.renderList(root);
            } catch (err) {
              UI.toast(err.message, "error");
            }
          };
          listEl.appendChild(card);
        });
      }
    },

    renderDespDetail(root, d) {
      const compHTML = d.tamanho_comprovante > 0
        ? `<div style="display:flex;align-items:center;gap:10px;flex-wrap:wrap;">
             <span>Comprovante salvo (${UI.esc(UI.formatBytes(d.tamanho_comprovante))})</span>
             <a class="btn btn-soft btn-sm" href="/api/despesas/${encodeURIComponent(d.id)}/comprovante" target="_blank">${UI.icons.download} Baixar</a>
           </div>`
        : `<span class="detail-value is-empty">Nenhum comprovante anexado</span>`;

      UI.renderDetailView(root, {
        title: `${UI.formatReais(d.valor)}${d.descricao ? ` — ${d.descricao}` : ""}`,
        subtitle: `Despesa #${d.id} · ${UI.formatDateBR(d.data)}`,
        icon: "💸",
        badges: [
          d.nome_categoria ? `<span class="pill pill-blue">${UI.esc(d.nome_categoria)}</span>` : "",
          d.nome_frente ? `<span class="pill pill-green">Frente: ${UI.esc(d.nome_frente)}</span>` : "",
          d.nome_evento ? `<span class="pill pill-amber">Evento: ${UI.esc(d.nome_evento)}</span>` : "",
        ].filter(Boolean),
        backLabel: "Voltar para Despesas",
        onBack: () => this._draw(root),
        sections: [
          {
            title: "Dados da Despesa",
            fields: [
              { label: "ID", value: `#${d.id}`, col: 3 },
              { label: "Data e hora", value: UI.formatDateBR(d.data), col: 3 },
              { label: "Valor", value: UI.formatReais(d.valor), col: 3 },
              { label: "Categoria", value: d.nome_categoria, col: 3 },
              { label: "Frente", value: d.nome_frente, col: 6 },
              { label: "Evento vinculado", value: d.nome_evento || "Nenhum evento", col: 6 },
              { label: "Descrição", value: d.descricao, col: 12 },
              { label: "Comprovante", col: 12, html: compHTML },
            ],
          },
        ],
      });
    },

    renderCatDetail(root, c) {
      UI.renderDetailView(root, {
        title: c.categoria,
        subtitle: `Categoria de Despesa #${c.id}`,
        icon: "🏷️",
        backLabel: "Voltar para Categorias",
        onBack: () => this._draw(root),
        sections: [
          {
            title: "Dados da Categoria",
            fields: [
              { label: "ID", value: `#${c.id}`, col: 4 },
              { label: "Nome da categoria", value: c.categoria, col: 8 },
            ],
          },
        ],
      });
    },

    renderDespForm(root, item) {
      window.App.setFormMode(() => this.renderList(root), "Voltar para Despesas");
      const editando = Boolean(item);
      const d = item || {};
      let fileState = { modified: !editando, base64: null, existingSize: d.tamanho_comprovante || 0, fileName: "" };

      root.innerHTML = `
        <div class="form-wrap">
          <div class="section-header"><div class="section-title-group"><h1>${editando ? `Editar Despesa #${item.id}` : "Nova Despesa"}</h1></div></div>
          <div class="form-section">
            <div class="form-grid">
              <div class="field col-4"><label for="dp-data">Data e hora *</label><input id="dp-data" type="datetime-local" value="${UI.esc(d.data || UI.nowDateTimeLocal())}" /></div>
              <div class="field col-4"><label for="dp-val">Valor (R$) *</label><input id="dp-val" type="text" placeholder="Ex: 85,50" value="${d.valor != null ? UI.esc(String(d.valor).replace(".", ",")) : ""}" /></div>
              <div class="field col-4"><label for="dp-cat">Categoria *</label><select id="dp-cat">${UI.optionsHTML(this._cats, "id", (c) => c.categoria, d.id_categoriadespesa)}</select></div>
              <div class="field col-6"><label for="dp-frente">Frente *</label><select id="dp-frente">${UI.optionsHTML(this._frentes, "id", (f) => f.nome, d.id_frente)}</select></div>
              <div class="field col-6"><label for="dp-ev">Evento vinculado (opcional)</label><select id="dp-ev">${UI.optionsHTML(this._eventos, "id", (e) => `${e.nome} (${UI.formatDateBR(e.data_hora)})`, d.id_evento || "", "Nenhum evento")}</select></div>
              <div class="field col-12"><label for="dp-desc">Descrição</label><input id="dp-desc" type="text" value="${UI.esc(d.descricao || "")}" /></div>
              <div class="field col-12">
                <label>Comprovante (BYTEA)</label>
                <div class="file-box">
                  <span id="dp-file-info" class="file-box-info"></span>
                  <div class="file-box-actions">
                    <input id="dp-file-input" type="file" class="hidden" />
                    <button id="dp-file-pick" class="btn btn-secondary btn-sm" type="button">${UI.icons.upload} Selecionar comprovante</button>
                    <a id="dp-file-dl" class="btn btn-soft btn-sm hidden" href="${editando ? `/api/despesas/${d.id}/comprovante` : "#"}" target="_blank">${UI.icons.download} Baixar</a>
                    <button id="dp-file-clear" class="btn btn-delete btn-sm hidden" type="button">Remover</button>
                  </div>
                </div>
              </div>
            </div>
          </div>
          <div class="form-footer">
            <button id="btn-cancel" class="btn btn-secondary" type="button">Cancelar</button>
            <button id="btn-save" class="btn btn-primary" type="button">${UI.icons.save} Salvar Despesa</button>
          </div>
        </div>
      `;

      const updateFileUI = () => {
        const info = document.getElementById("dp-file-info");
        const dl = document.getElementById("dp-file-dl");
        const clr = document.getElementById("dp-file-clear");
        if (fileState.base64) {
          info.textContent = `Novo arquivo: ${fileState.fileName}`;
          dl.classList.add("hidden");
          clr.classList.remove("hidden");
        } else if (!fileState.modified && fileState.existingSize > 0) {
          info.textContent = `Comprovante salvo (${UI.formatBytes(fileState.existingSize)})`;
          dl.classList.remove("hidden");
          clr.classList.remove("hidden");
        } else {
          info.textContent = "Nenhum comprovante anexado";
          dl.classList.add("hidden");
          clr.classList.add("hidden");
        }
      };
      updateFileUI();

      document.getElementById("dp-file-pick").onclick = () => document.getElementById("dp-file-input").click();
      document.getElementById("dp-file-input").onchange = async (e) => {
        const f = e.target.files[0];
        if (!f) return;
        fileState.base64 = await UI.fileToBase64(f);
        fileState.fileName = `${f.name} (${UI.formatBytes(f.size)})`;
        fileState.modified = true;
        updateFileUI();
      };
      document.getElementById("dp-file-clear").onclick = () => {
        fileState.base64 = null;
        fileState.fileName = "";
        fileState.modified = true;
        document.getElementById("dp-file-input").value = "";
        updateFileUI();
      };

      document.getElementById("btn-cancel").onclick = () => { window.App.clearFormMode(); this.renderList(root); };
      document.getElementById("btn-save").onclick = async () => {
        try {
          await API.post("/api/despesas", {
            id: item ? item.id : null,
            data: document.getElementById("dp-data").value,
            valor: document.getElementById("dp-val").value,
            id_categoriadespesa: document.getElementById("dp-cat").value,
            id_frente: document.getElementById("dp-frente").value,
            id_evento: document.getElementById("dp-ev").value || null,
            descricao: document.getElementById("dp-desc").value.trim(),
            alterar_comprovante: fileState.modified,
            comprovante_base64: fileState.base64,
          });
          UI.toast("Despesa salva com sucesso!", "success");
          window.App.clearFormMode();
          this.renderList(root);
        } catch (err) {
          UI.toast(err.message, "error");
        }
      };
    },

    renderCatForm(root, item) {
      window.App.setFormMode(() => this.renderList(root), "Voltar para Categorias");
      root.innerHTML = `
        <div class="form-wrap">
          <div class="section-header"><div class="section-title-group"><h1>${item ? "Editar Categoria" : "Nova Categoria de Despesa"}</h1></div></div>
          <div class="form-section">
            <div class="form-grid">
              <div class="field col-12"><label for="cat-nome">Nome da categoria *</label><input id="cat-nome" type="text" placeholder="Ex: Alimentação, Transporte, Eventos" value="${UI.esc(item ? item.categoria : "")}" /></div>
            </div>
          </div>
          <div class="form-footer">
            <button id="btn-cancel" class="btn btn-secondary" type="button">Cancelar</button>
            <button id="btn-save" class="btn btn-primary" type="button">${UI.icons.save} Salvar Categoria</button>
          </div>
        </div>
      `;
      document.getElementById("btn-cancel").onclick = () => { window.App.clearFormMode(); this.renderList(root); };
      document.getElementById("btn-save").onclick = async () => {
        const categoria = document.getElementById("cat-nome").value.trim();
        try {
          if (item) await API.put(`/api/categorias-despesa/${item.id}`, { categoria });
          else await API.post("/api/categorias-despesa", { categoria });
          UI.toast("Categoria salva!", "success");
          window.App.clearFormMode();
          this.renderList(root);
        } catch (err) {
          UI.toast(err.message, "error");
        }
      };
    },
  };

  /* -------------------------------------------------------------------
     9. RELATÓRIOS SQL
     ------------------------------------------------------------------- */
  window.App.Pages.relatorios = {
    _selectedIdx: -1,
    _lastResult: null,

    async renderList(root) {
      root.innerHTML = UI.loadingHTML("Carregando consultas SQL...");
      const { items } = await API.get("/api/relatorios/consultas");
      this._consultas = items;
      this._selectedIdx = items.length ? 0 : -1;
      this._draw(root);
      UI.setStatus(`${items.length} consulta(s) salva(s) em saved_queries.json.`);
    },

    _draw(root) {
      const atual = this._selectedIdx >= 0 ? this._consultas[this._selectedIdx] : { nome: "", sql: "" };
      root.innerHTML = `
        <div class="section-header">
          <div class="section-title-group">
            <h1>Relatórios SQL</h1>
            <p>Escreva, execute e salve consultas diretamente no PostgreSQL (Aiven)</p>
          </div>
        </div>
        <div class="sql-layout">
          <aside class="sql-sidebar">
            <div style="display:flex;align-items:center;justify-content:space-between;gap:8px;">
              <strong style="font-size:14px;">Consultas Salvas</strong>
              <button id="sql-new" class="btn btn-soft btn-sm" type="button">${UI.icons.plus} Nova</button>
            </div>
            <div id="sql-saved-list" class="sql-saved-list"></div>
            <button id="sql-del" class="btn btn-delete btn-sm" style="width:100%;" type="button" ${this._selectedIdx < 0 ? "disabled" : ""}>${UI.icons.trash} Excluir selecionada</button>
          </aside>

          <div class="sql-workspace">
            <div class="form-section">
              <div class="form-grid" style="margin-bottom:12px;">
                <div class="field col-12">
                  <label for="sql-nome">Nome da consulta</label>
                  <input id="sql-nome" type="text" placeholder="Ex: Fluxo de caixa mensal" value="${UI.esc(atual.nome || "")}" />
                </div>
              </div>
              <div class="field" style="margin-bottom:14px;">
                <label for="sql-code">Código SQL (Ctrl+Enter para executar)</label>
                <textarea id="sql-code" class="sql-editor" spellcheck="false" placeholder="SELECT * FROM Frente;">${UI.esc(atual.sql || "")}</textarea>
              </div>
              <div style="display:flex;align-items:center;justify-content:space-between;gap:10px;flex-wrap:wrap;">
                <div style="display:flex;gap:8px;flex-wrap:wrap;">
                  <button id="sql-run" class="btn btn-primary" type="button">${UI.icons.play} Executar SQL</button>
                  <button id="sql-save" class="btn btn-secondary" type="button">${UI.icons.save} Salvar SQL</button>
                  <button id="sql-clear" class="btn btn-ghost" type="button">Limpar</button>
                </div>
                <button id="sql-csv" class="btn btn-soft btn-sm hidden" type="button">${UI.icons.download} Exportar CSV</button>
              </div>
            </div>

            <div class="form-section" id="sql-result-card">
              <div class="form-section-head">
                <h2 class="form-section-title">Resultado</h2>
                <span id="sql-resumo" class="count-label">Pronto para executar</span>
              </div>
              <div id="sql-result-body">
                <div class="empty-state" style="padding:28px;">
                  <p>Selecione uma consulta salva ou digite um SQL acima e clique em <strong>Executar SQL</strong>.</p>
                </div>
              </div>
            </div>
          </div>
        </div>
      `;

      const listEl = document.getElementById("sql-saved-list");
      this._consultas.forEach((c, idx) => {
        const btn = document.createElement("button");
        btn.type = "button";
        btn.className = `sql-saved-item ${idx === this._selectedIdx ? "active" : ""}`;
        btn.textContent = c.nome;
        btn.onclick = () => {
          this._selectedIdx = idx;
          this._draw(root);
        };
        listEl.appendChild(btn);
      });

      document.getElementById("sql-new").onclick = () => {
        this._selectedIdx = -1;
        this._draw(root);
        document.getElementById("sql-nome").focus();
      };

      document.getElementById("sql-del").onclick = async () => {
        if (this._selectedIdx < 0) return;
        const c = this._consultas[this._selectedIdx];
        const ok = await UI.confirm("Excluir Consulta Salva", `Deseja remover "${c.nome}"?`);
        if (!ok) return;
        try {
          const res = await API.del(`/api/relatorios/consultas/${this._selectedIdx}`);
          this._consultas = res.items;
          this._selectedIdx = this._consultas.length ? 0 : -1;
          UI.toast("Consulta removida.", "success");
          this._draw(root);
        } catch (err) {
          UI.toast(err.message, "error");
        }
      };

      document.getElementById("sql-save").onclick = async () => {
        const nome = document.getElementById("sql-nome").value.trim();
        const sql = document.getElementById("sql-code").value.trim();
        try {
          const res = await API.post("/api/relatorios/consultas", { nome, sql });
          this._consultas = res.items;
          this._selectedIdx = this._consultas.findIndex((x) => x.nome.toLowerCase() === nome.toLowerCase());
          UI.toast("Consulta salva em saved_queries.json!", "success");
          this._draw(root);
        } catch (err) {
          UI.toast(err.message, "error");
        }
      };

      document.getElementById("sql-clear").onclick = () => {
        document.getElementById("sql-code").value = "";
        document.getElementById("sql-code").focus();
      };

      const runQuery = async () => {
        const sql = document.getElementById("sql-code").value;
        const bodyEl = document.getElementById("sql-result-body");
        const resumoEl = document.getElementById("sql-resumo");
        const csvBtn = document.getElementById("sql-csv");
        bodyEl.innerHTML = UI.loadingHTML("Executando SQL no Aiven...");
        try {
          const res = await API.post("/api/relatorios/executar", { sql });
          this._lastResult = res;
          resumoEl.textContent = res.resumo;
          UI.setStatus(res.resumo);
          if (res.colunas.length) {
            csvBtn.classList.remove("hidden");
            const head = res.colunas.map((c) => `<th>${UI.esc(c)}</th>`).join("");
            const rows = res.linhas
              .map((r) => `<tr>${r.map((v) => `<td>${v === null ? '<span style="color:var(--text-muted)">NULL</span>' : UI.esc(v)}</td>`).join("")}</tr>`)
              .join("");
            bodyEl.innerHTML = `<div class="table-scroll"><table class="sql-table"><thead><tr>${head}</tr></thead><tbody>${rows || `<tr><td colspan="${res.colunas.length}" style="text-align:center;color:var(--text-muted);padding:20px;">Nenhum registro retornado.</td></tr>`}</tbody></table></div>`;
          } else {
            csvBtn.classList.add("hidden");
            bodyEl.innerHTML = `<div class="empty-state" style="padding:24px;"><h3>✅ ${UI.esc(res.resumo)}</h3></div>`;
          }
        } catch (err) {
          csvBtn.classList.add("hidden");
          resumoEl.textContent = "Erro na execução";
          bodyEl.innerHTML = `<div class="warning-banner" style="background:var(--danger-soft);border-color:rgba(220,38,38,.4);color:var(--danger-text);margin:0;">${UI.esc(err.message)}</div>`;
        }
      };

      document.getElementById("sql-run").onclick = runQuery;
      document.getElementById("sql-code").addEventListener("keydown", (e) => {
        if ((e.ctrlKey || e.metaKey) && e.key === "Enter") {
          e.preventDefault();
          runQuery();
        }
      });

      document.getElementById("sql-csv").onclick = () => {
        if (!this._lastResult || !this._lastResult.colunas.length) return;
        const escCsv = (v) => `"${String(v ?? "").replace(/"/g, '""')}"`;
        const lines = [
          this._lastResult.colunas.map(escCsv).join(";"),
          ...this._lastResult.linhas.map((r) => r.map(escCsv).join(";")),
        ];
        const blob = new Blob(["\ufeff" + lines.join("\n")], { type: "text/csv;charset=utf-8;" });
        const a = document.createElement("a");
        a.href = URL.createObjectURL(blob);
        a.download = "relatorio_rua_do_ceu.csv";
        a.click();
      };
    },
  };
})();
