/* =====================================================================
   API Client, Helpers de UI, Formatação e Seção Reutilizável de Pessoa
   ===================================================================== */

window.App = window.App || {};

const API = {
  async request(url, options = {}) {
    const cfg = {
      headers: { "Content-Type": "application/json", ...(options.headers || {}) },
      ...options,
    };
    const resp = await fetch(url, cfg);
    let data = null;
    try {
      data = await resp.json();
    } catch {
      throw new Error(`Erro HTTP ${resp.status}`);
    }
    if (!resp.ok || (data && data.ok === false)) {
      throw new Error((data && data.error) || `Erro HTTP ${resp.status}`);
    }
    return data;
  },

  get(url) {
    return this.request(url, { method: "GET" });
  },

  post(url, body) {
    return this.request(url, { method: "POST", body: JSON.stringify(body || {}) });
  },

  put(url, body) {
    return this.request(url, { method: "PUT", body: JSON.stringify(body || {}) });
  },

  del(url) {
    return this.request(url, { method: "DELETE" });
  },
};

const UI = {
  esc(val) {
    if (val === null || val === undefined) return "";
    return String(val)
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;")
      .replace(/'/g, "&#39;");
  },

  formatDateBR(val) {
    if (!val) return "—";
    const s = String(val);
    if (s.includes("T")) {
      const [d, t] = s.split("T");
      const [y, m, day] = d.split("-");
      return `${day}/${m}/${y} ${t.slice(0, 5)}`;
    }
    if (/^\d{4}-\d{2}-\d{2}/.test(s)) {
      const [y, m, day] = s.slice(0, 10).split("-");
      return `${day}/${m}/${y}`;
    }
    return s;
  },

  formatReais(val) {
    const num = Number(val || 0);
    if (Number.isNaN(num)) return `R$ ${val}`;
    return num.toLocaleString("pt-BR", { style: "currency", currency: "BRL" });
  },

  nowDateTimeLocal() {
    const d = new Date();
    const pad = (n) => String(n).padStart(2, "0");
    return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}T${pad(d.getHours())}:${pad(d.getMinutes())}`;
  },

  formatBytes(n) {
    if (!n || n <= 0) return "";
    return n >= 1024 ? `${(n / 1024).toFixed(1)} KB` : `${n} B`;
  },

  fileToBase64(file) {
    return new Promise((resolve, reject) => {
      const reader = new FileReader();
      reader.onload = () => resolve(String(reader.result || ""));
      reader.onerror = () => reject(new Error("Falha ao ler arquivo."));
      reader.readAsDataURL(file);
    });
  },

  toast(msg, type = "info") {
    const box = document.getElementById("toast-container");
    const el = document.createElement("div");
    el.className = `toast toast-${type}`;
    el.textContent = msg;
    box.appendChild(el);
    setTimeout(() => {
      el.style.opacity = "0";
      el.style.transform = "translateY(8px)";
      el.style.transition = "180ms ease";
      setTimeout(() => el.remove(), 200);
    }, type === "error" ? 5000 : 3200);
  },

  setStatus(msg) {
    const el = document.getElementById("status-msg");
    if (el) el.textContent = msg;
  },

  confirm(title, message, okLabel = "Excluir") {
    return new Promise((resolve) => {
      const modal = document.getElementById("confirm-modal");
      document.getElementById("confirm-title").textContent = title;
      document.getElementById("confirm-message").textContent = message;
      const btnOk = document.getElementById("confirm-ok");
      const btnCancel = document.getElementById("confirm-cancel");
      btnOk.textContent = okLabel;
      modal.classList.remove("hidden");

      const close = (val) => {
        modal.classList.add("hidden");
        btnOk.onclick = null;
        btnCancel.onclick = null;
        modal.onclick = null;
        resolve(val);
      };

      btnOk.onclick = () => close(true);
      btnCancel.onclick = () => close(false);
      modal.onclick = (e) => {
        if (e.target === modal) close(false);
      };
    });
  },

  icons: {
    refresh: `<svg class="ico" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"><polyline points="23 4 23 10 17 10"/><path d="M20.49 15a9 9 0 1 1-2.12-9.36L23 10"/></svg>`,
    plus: `<svg class="ico" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round"><line x1="12" y1="5" x2="12" y2="19"/><line x1="5" y1="12" x2="19" y2="12"/></svg>`,
    edit: `<svg class="ico" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.1" stroke-linecap="round" stroke-linejoin="round"><path d="M11 4H4a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h14a2 2 0 0 0 2-2v-7"/><path d="M18.5 2.5a2.121 2.121 0 0 1 3 3L12 15l-4 1 1-4 9.5-9.5z"/></svg>`,
    trash: `<svg class="ico" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.1" stroke-linecap="round" stroke-linejoin="round"><polyline points="3 6 5 6 21 6"/><path d="M19 6l-1 14a2 2 0 0 1-2 2H8a2 2 0 0 1-2-2L5 6"/><path d="M10 11v6"/><path d="M14 11v6"/><path d="M9 6V4a1 1 0 0 1 1-1h4a1 1 0 0 1 1 1v2"/></svg>`,
    search: `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"><circle cx="11" cy="11" r="8"/><line x1="21" y1="21" x2="16.65" y2="16.65"/></svg>`,
    play: `<svg class="ico" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.3" stroke-linecap="round" stroke-linejoin="round"><polygon points="5 3 19 12 5 21 5 3"/></svg>`,
    save: `<svg class="ico" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.1" stroke-linecap="round" stroke-linejoin="round"><path d="M19 21H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h11l5 5v11a2 2 0 0 1-2 2z"/><polyline points="17 21 17 13 7 13 7 21"/><polyline points="7 3 7 8 15 8"/></svg>`,
    download: `<svg class="ico" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.1" stroke-linecap="round" stroke-linejoin="round"><path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4"/><polyline points="7 10 12 15 17 10"/><line x1="12" y1="15" x2="12" y2="3"/></svg>`,
    upload: `<svg class="ico" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.1" stroke-linecap="round" stroke-linejoin="round"><path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4"/><polyline points="17 8 12 3 7 8"/><line x1="12" y1="3" x2="12" y2="15"/></svg>`,
    back: `<svg class="ico" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.3" stroke-linecap="round" stroke-linejoin="round"><polyline points="15 18 9 12 15 6"/></svg>`,
  },

  formatSexo(val) {
    const s = String(val || "").toUpperCase();
    if (s === "F") return "Feminino";
    if (s === "M") return "Masculino";
    return "Não informado";
  },

  formatGeneroVestuario(val) {
    const s = String(val || "").toUpperCase();
    if (s === "F") return "Feminino (F)";
    if (s === "M") return "Masculino (M)";
    if (s === "U") return "Unissex (U)";
    return "Não informado";
  },

  formatBool(val) {
    return val ? "Sim" : "Não";
  },

  bindCardClick(card, onOpen) {
    card.classList.add("entity-card-clickable");
    card.setAttribute("role", "button");
    card.setAttribute("tabindex", "0");
    card.title = "Clique para ver os detalhes";
    card.addEventListener("click", (e) => {
      if (e.target.closest(".entity-actions, button, a, input, select, textarea")) return;
      onOpen();
    });
    card.addEventListener("keydown", (e) => {
      if (e.target !== card) return;
      if (e.key === "Enter" || e.key === " ") {
        e.preventDefault();
        onOpen();
      }
    });
  },

  detailFieldsHTML(fields) {
    return `
      <div class="detail-grid">
        ${fields
          .map((f) => {
            const colClass = f.col ? `col-${f.col}` : "col-4";
            if (f.html !== undefined) {
              return `
                <div class="detail-item ${colClass}">
                  <span class="detail-label">${this.esc(f.label)}</span>
                  <div class="detail-value">${f.html}</div>
                </div>
              `;
            }
            const raw = f.value;
            const empty = raw === null || raw === undefined || String(raw).trim() === "";
            return `
              <div class="detail-item ${colClass}">
                <span class="detail-label">${this.esc(f.label)}</span>
                <div class="detail-value ${empty ? "is-empty" : ""}">${empty ? "—" : this.esc(raw)}</div>
              </div>
            `;
          })
          .join("")}
      </div>
    `;
  },

  pessoaDetailSections(p) {
    const d = p || {};
    return [
      {
        title: "Dados pessoais",
        fields: [
          { label: "Nome completo", value: d.nome, col: 8 },
          { label: "CPF", value: d.cpf, col: 4 },
          { label: "Data de nascimento", value: d.data_nascimento ? this.formatDateBR(d.data_nascimento) : "", col: 4 },
          { label: "Sexo", value: this.formatSexo(d.sexo), col: 8 },
        ],
      },
      {
        title: "Endereço",
        fields: [
          { label: "Rua", value: d.rua, col: 8 },
          { label: "Número", value: d.numero, col: 4 },
          { label: "Bairro", value: d.bairro, col: 4 },
          { label: "Cidade", value: d.cidade, col: 4 },
          { label: "Estado (UF)", value: d.estado, col: 4 },
          { label: "CEP", value: d.cep, col: 4 },
        ],
      },
    ];
  },

  renderDetailView(root, { title, subtitle = "", icon = "📄", badges = [], backLabel = "Voltar", onBack, sections = [] }) {
    window.App.setFormMode(onBack, backLabel);
    const sectionsHTML = sections
      .map((sec) => {
        const body = sec.html !== undefined ? sec.html : this.detailFieldsHTML(sec.fields || []);
        const extra = sec.extraHtml || "";
        return `
          <div class="form-section detail-section">
            <div class="form-section-head">
              <h2 class="form-section-title">${this.esc(sec.title)}</h2>
              ${sec.badge ? `<span class="count-label">${this.esc(sec.badge)}</span>` : ""}
            </div>
            ${body}
            ${extra}
          </div>
        `;
      })
      .join("");

    root.innerHTML = `
      <div class="form-wrap detail-wrap">
        <div class="detail-header-card">
          <div class="detail-header-left">
            <div class="detail-header-icon" aria-hidden="true">${icon}</div>
            <div class="detail-header-text">
              <h1>${this.esc(title)}</h1>
              ${subtitle ? `<p>${this.esc(subtitle)}</p>` : ""}
              ${badges.length ? `<div class="badges-row">${badges.join("")}</div>` : ""}
            </div>
          </div>
        </div>
        ${sectionsHTML}
        <div class="form-footer">
          <button id="btn-detail-back" class="btn btn-secondary" type="button">${this.icons.back} Voltar</button>
        </div>
      </div>
    `;

    document.getElementById("btn-detail-back").onclick = () => {
      window.App.clearFormMode();
      onBack();
    };
    window.scrollTo({ top: 0, behavior: "instant" });
  },

  loadingHTML(text = "Carregando dados do Aiven...") {
    return `<div class="loading-box"><div class="spinner"></div><div>${this.esc(text)}</div></div>`;
  },

  pessoaDadosBasicosHTML(prefix, initial = {}, editando = false) {
    const d = initial || {};
    const sexo = String(d.sexo || "").toUpperCase();
    return `
      <div class="form-grid">
        <div class="field col-8">
          <label for="${prefix}-nome">Nome completo *</label>
          <input id="${prefix}-nome" type="text" placeholder="Digite o nome completo" value="${this.esc(d.nome || "")}" />
        </div>
        <div class="field col-4">
          <label for="${prefix}-cpf">CPF *</label>
          <input id="${prefix}-cpf" type="text" placeholder="Digite o CPF" value="${this.esc(d.cpf || "")}" ${editando ? "disabled" : ""} />
        </div>
        <div class="field col-4">
          <label for="${prefix}-nasc">Data de nascimento</label>
          <input id="${prefix}-nasc" type="date" value="${this.esc((d.data_nascimento || "").slice(0, 10))}" />
        </div>
        <div class="field col-8">
          <label>Sexo</label>
          <div class="radio-group">
            <label class="radio-option"><input type="radio" name="${prefix}-sexo" value="F" ${sexo === "F" ? "checked" : ""} /> Feminino</label>
            <label class="radio-option"><input type="radio" name="${prefix}-sexo" value="M" ${sexo === "M" ? "checked" : ""} /> Masculino</label>
            <label class="radio-option"><input type="radio" name="${prefix}-sexo" value="" ${sexo !== "F" && sexo !== "M" ? "checked" : ""} /> Não informado</label>
          </div>
        </div>
      </div>
    `;
  },

  pessoaEnderecoHTML(prefix, initial = {}) {
    const d = initial || {};
    return `
      <div class="form-grid" style="margin-top:12px;">
        <div class="field col-8">
          <label for="${prefix}-rua">Rua</label>
          <input id="${prefix}-rua" type="text" placeholder="Rua / Avenida" value="${this.esc(d.rua || "")}" />
        </div>
        <div class="field col-4">
          <label for="${prefix}-numero">Número</label>
          <input id="${prefix}-numero" type="text" placeholder="Nº" value="${d.numero !== null && d.numero !== undefined ? this.esc(d.numero) : ""}" />
        </div>
        <div class="field col-4">
          <label for="${prefix}-bairro">Bairro</label>
          <input id="${prefix}-bairro" type="text" placeholder="Bairro" value="${this.esc(d.bairro || "")}" />
        </div>
        <div class="field col-4">
          <label for="${prefix}-cidade">Cidade</label>
          <input id="${prefix}-cidade" type="text" placeholder="Cidade" value="${this.esc(d.cidade || "")}" />
        </div>
        <div class="field col-4">
          <label for="${prefix}-estado">Estado (UF)</label>
          <input id="${prefix}-estado" type="text" placeholder="UF (ex: SP)" value="${this.esc(d.estado || "")}" />
        </div>
        <div class="field col-4">
          <label for="${prefix}-cep">CEP</label>
          <input id="${prefix}-cep" type="text" placeholder="CEP" value="${this.esc(d.cep || "")}" />
        </div>
      </div>
    `;
  },

  pessoaFieldsHTML(prefix, initial = {}, editando = false) {
    return this.pessoaDadosBasicosHTML(prefix, initial, editando) + this.pessoaEnderecoHTML(prefix, initial);
  },

  formatEnderecoResumo(end) {
    if (!end) return "Endereço ainda não preenchido";
    const partes = [
      end.rua ? (end.numero ? `${end.rua}, ${end.numero}` : end.rua) : (end.numero ? `Nº ${end.numero}` : ""),
      end.bairro || "",
      [end.cidade, end.estado].filter(Boolean).join("/"),
      end.cep ? `CEP ${end.cep}` : "",
    ].filter(Boolean);
    return partes.length ? partes.join(" · ") : "Endereço ainda não preenchido";
  },

  collectPessoa(prefix) {
    const sexoEl = document.querySelector(`input[name="${prefix}-sexo"]:checked`);
    return {
      nome: document.getElementById(`${prefix}-nome`).value.trim(),
      cpf: document.getElementById(`${prefix}-cpf`).value.trim(),
      data_nascimento: document.getElementById(`${prefix}-nasc`).value || null,
      sexo: sexoEl ? sexoEl.value || null : null,
      rua: document.getElementById(`${prefix}-rua`).value.trim() || null,
      numero: document.getElementById(`${prefix}-numero`).value.trim() || null,
      bairro: document.getElementById(`${prefix}-bairro`).value.trim() || null,
      cidade: document.getElementById(`${prefix}-cidade`).value.trim() || null,
      estado: document.getElementById(`${prefix}-estado`).value.trim() || null,
      cep: document.getElementById(`${prefix}-cep`).value.trim() || null,
    };
  },

  optionsHTML(list, valueKey, labelFn, selectedVal = "", placeholder = "Selecione...") {
    let html = placeholder !== null ? `<option value="">${this.esc(placeholder)}</option>` : "";
    for (const item of list) {
      const val = typeof item === "object" ? item[valueKey] : item;
      const lbl = typeof item === "object" ? labelFn(item) : item;
      const sel = String(val) === String(selectedVal ?? "") ? "selected" : "";
      html += `<option value="${this.esc(val)}" ${sel}>${this.esc(lbl)}</option>`;
    }
    return html;
  },
};

window.App.API = API;
window.App.UI = UI;
