/* =====================================================================
   Orquestrador Principal: Conexão, Tema Claro/Escuro, Menu 3×3 e Navegação
   ===================================================================== */

window.App = window.App || {};

(function () {
  const { API, UI } = window.App;

  const TILE_DEFS = [
    {
      key: "criancas",
      title: "Crianças",
      sub: "Crianças, familiares e relações",
      unit: "criança(s)",
      icon: `<svg viewBox="0 0 24 24" fill="none" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="5.5" r="2.8"/><path d="M5.5 9.5L12 12l6.5-2.5"/><path d="M12 12v5"/><path d="M12 17l-3.5 4.5"/><path d="M12 17l3.5 4.5"/></svg>`,
    },
    {
      key: "voluntarios",
      title: "Voluntários",
      sub: "Equipe e disponibilidades",
      unit: "voluntário(s)",
      icon: `<svg viewBox="0 0 24 24" fill="none" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M17 21v-2a4 4 0 0 0-4-4H5a4 4 0 0 0-4 4v2"/><circle cx="9" cy="7" r="4"/><path d="M23 21v-2a4 4 0 0 0-3-3.87"/><path d="M16 3.13a4 4 0 0 1 0 7.75"/></svg>`,
    },
    {
      key: "doacoes",
      title: "Doações",
      sub: "Dinheiro e produtos doados",
      unit: "doação(ões)",
      icon: `<svg viewBox="0 0 24 24" fill="none" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><polyline points="20 12 20 22 4 22 4 12"/><rect x="2" y="7" width="20" height="5" rx="1"/><line x1="12" y1="22" x2="12" y2="7"/><path d="M12 7H7.5a2.5 2.5 0 0 1 0-5C11 2 12 7 12 7z"/><path d="M12 7h4.5a2.5 2.5 0 0 0 0-5C13 2 12 7 12 7z"/></svg>`,
    },
    {
      key: "eventos",
      title: "Eventos",
      sub: "Escalação, pauta e despesas",
      unit: "evento(s)",
      icon: `<svg viewBox="0 0 24 24" fill="none" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><rect x="3" y="4" width="18" height="18" rx="3"/><line x1="16" y1="2" x2="16" y2="6"/><line x1="8" y1="2" x2="8" y2="6"/><line x1="3" y1="10" x2="21" y2="10"/><path d="M8 14h.01M12 14h.01M16 14h.01M8 18h.01M12 18h.01"/></svg>`,
    },
    {
      key: "despesas",
      title: "Despesas",
      sub: "Lançamentos e categorias",
      unit: "lançamento(s)",
      icon: `<svg viewBox="0 0 24 24" fill="none" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><rect x="2" y="5" width="20" height="14" rx="3"/><circle cx="12" cy="12" r="3"/><path d="M6 12h.01M18 12h.01"/></svg>`,
    },
    {
      key: "relatorios",
      title: "Relatórios",
      sub: "Executar e salvar consultas SQL",
      unit: "consulta(s)",
      icon: `<svg viewBox="0 0 24 24" fill="none" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><line x1="18" y1="20" x2="18" y2="10"/><line x1="12" y1="20" x2="12" y2="4"/><line x1="6" y1="20" x2="6" y2="14"/><line x1="2" y1="20" x2="22" y2="20"/></svg>`,
    },
    {
      key: "frentes",
      title: "Frentes",
      sub: "Unidades e dados bancários",
      unit: "frente(s)",
      icon: `<svg viewBox="0 0 24 24" fill="none" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M3 10.5L12 3l9 7.5"/><path d="M5 9.5V20a1 1 0 0 0 1 1h12a1 1 0 0 0 1-1V9.5"/><path d="M9 21v-6h6v6"/></svg>`,
    },
    {
      key: "produtos",
      title: "Produtos",
      sub: "Estoque, alimentos, roupas...",
      unit: "produto(s)",
      icon: `<svg viewBox="0 0 24 24" fill="none" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M21 16V8a2 2 0 0 0-1-1.73l-7-4a2 2 0 0 0-2 0l-7 4A2 2 0 0 0 3 8v8a2 2 0 0 0 1 1.73l7 4a2 2 0 0 0 2 0l7-4A2 2 0 0 0 21 16z"/><polyline points="3.27 6.96 12 12.01 20.73 6.96"/><line x1="12" y1="22.08" x2="12" y2="12"/></svg>`,
    },
    {
      key: "repasses",
      title: "Repasses",
      sub: "Entregas para crianças com saldo",
      unit: "repasse(s)",
      icon: `<svg viewBox="0 0 24 24" fill="none" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><rect x="1" y="3" width="15" height="13" rx="2"/><polygon points="16 8 20 8 23 11 23 16 16 16 16 8"/><circle cx="5.5" cy="18.5" r="2.5"/><circle cx="18.5" cy="18.5" r="2.5"/></svg>`,
    },
  ];

  const state = {
    conectado: false,
    dbname: "",
    host: "",
    enums: {},
    currentSection: "home",
    formBackHandler: null,
  };

  window.App.state = state;

  function applyTheme(dark) {
    document.documentElement.setAttribute("data-theme", dark ? "dark" : "light");
    document.getElementById("theme-label").textContent = dark ? "Escuro" : "Claro";
    localStorage.setItem("ruadoceu_theme", dark ? "dark" : "light");
  }

  function updateConnBadge(status) {
    const badge = document.getElementById("conn-badge");
    const txt = document.getElementById("conn-text");
    const discBtn = document.getElementById("btn-disconnect");
    badge.classList.remove("status-connected", "status-disconnected", "status-loading");
    if (status.conectado) {
      badge.classList.add("status-connected");
      txt.textContent = `Conectado (${status.dbname})`;
      if (discBtn) discBtn.classList.remove("hidden");
    } else {
      badge.classList.add("status-disconnected");
      txt.textContent = "Desconectado";
      if (discBtn) discBtn.classList.add("hidden");
    }
  }

  function setBackButton(visible, label = "Início") {
    const btn = document.getElementById("btn-back");
    btn.classList.toggle("hidden", !visible);
    document.getElementById("btn-back-label").textContent = label;
  }

  window.App.setFormMode = function (onBack, label = "Voltar") {
    state.formBackHandler = onBack;
    setBackButton(true, label);
  };

  window.App.clearFormMode = function () {
    state.formBackHandler = null;
    setBackButton(state.currentSection !== "home", "Início");
  };

  function renderOffline(erro, urlPreenchida = "") {
    const main = document.getElementById("app-main");
    setBackButton(false);
    main.innerHTML = `
      <div class="offline-card">
        <div class="connect-icon" aria-hidden="true">
          <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><ellipse cx="12" cy="5" rx="9" ry="3"/><path d="M21 12c0 1.66-4 3-9 3s-9-1.34-9-3"/><path d="M3 5v14c0 1.66 4 3 9 3s9-1.34 9-3V5"/></svg>
        </div>
        <h2>Conectar ao PostgreSQL (Aiven)</h2>
        <p>Cole a URL completa de conexão (Service URI) do Aiven para acessar o banco de dados.</p>

        <form id="connect-form" class="connect-form">
          ${erro ? `<div class="connect-error">${UI.esc(erro)}</div>` : ""}
          <div class="field">
            <label for="db-url-input">URL completa do banco (Service URI) *</label>
            <div class="url-input-wrap">
              <input
                id="db-url-input"
                type="password"
                autocomplete="off"
                spellcheck="false"
                placeholder="postgres://usuario:senha@host.aivencloud.com:porta/defaultdb?sslmode=require"
                value="${UI.esc(urlPreenchida)}"
              />
              <button id="btn-toggle-url" class="btn btn-secondary btn-sm" type="button" title="Mostrar ou ocultar URL">Mostrar</button>
            </div>
          </div>
          <button id="btn-connect" class="btn btn-primary" type="submit" style="width:100%;">
            ${UI.icons.play} Conectar ao Banco
          </button>
          <p class="connect-hint">🔒 A URL fica apenas na memória enquanto o servidor estiver aberto e não é salva em nenhum arquivo do projeto.</p>
        </form>
      </div>
    `;

    const input = document.getElementById("db-url-input");
    const toggleBtn = document.getElementById("btn-toggle-url");
    const submitBtn = document.getElementById("btn-connect");
    const form = document.getElementById("connect-form");

    toggleBtn.onclick = () => {
      const showing = input.type === "text";
      input.type = showing ? "password" : "text";
      toggleBtn.textContent = showing ? "Mostrar" : "Ocultar";
    };

    input.focus();

    form.onsubmit = async (e) => {
      e.preventDefault();
      const url = input.value.trim();
      if (!url) {
        UI.toast("Cole a URL completa do Aiven antes de conectar.", "error");
        input.focus();
        return;
      }
      submitBtn.disabled = true;
      submitBtn.textContent = "Conectando...";
      UI.setStatus("Testando conexão com o PostgreSQL Aiven...");
      try {
        const res = await API.post("/api/conectar", { url });
        state.conectado = res.conectado;
        state.dbname = res.dbname;
        state.host = res.host;
        state.enums = res.enums || {};
        updateConnBadge(res);
        UI.toast("Conectado ao PostgreSQL Aiven!", "success");
        await window.App.goHome();
      } catch (err) {
        updateConnBadge({ conectado: false });
        UI.toast(err.message, "error");
        UI.setStatus("Falha ao conectar ao banco.");
        renderOffline(err.message, url);
      }
    };
  }

  window.App.goHome = async function () {
    if (!state.conectado) return renderOffline();
    state.currentSection = "home";
    state.formBackHandler = null;
    setBackButton(false);

    const main = document.getElementById("app-main");
    main.innerHTML = `
      <section class="hero-header">
        <h1 class="hero-title">Olá! Bem-vindo ao Rua do Céu</h1>
        <p class="hero-subtitle">Qual área você quer gerenciar hoje?</p>
      </section>
      <section class="dashboard-grid" id="dashboard-grid">
        ${TILE_DEFS.map(
          (t) => `
          <button class="tile-btn tile-${t.key}" data-section="${t.key}" type="button">
            <div class="tile-top">
              <span class="tile-count" id="cnt-${t.key}">...</span>
              <span class="tile-icon-orb" aria-hidden="true">${t.icon}</span>
            </div>
            <div class="tile-bottom">
              <h2 class="tile-title">${t.title}</h2>
              <p class="tile-sub">${t.sub}</p>
            </div>
          </button>
        `
        ).join("")}
      </section>
    `;

    main.querySelectorAll(".tile-btn").forEach((btn) => {
      btn.onclick = () => window.App.openSection(btn.dataset.section);
    });
    UI.setStatus(`Conectado a ${state.dbname}@${state.host} — escolha uma ação.`);

    try {
      const { counts } = await API.get("/api/resumo");
      TILE_DEFS.forEach((t) => {
        const el = document.getElementById(`cnt-${t.key}`);
        if (el && counts[t.key] !== undefined) {
          el.textContent = `${counts[t.key]} ${t.unit}`;
        }
      });
    } catch {
      TILE_DEFS.forEach((t) => {
        const el = document.getElementById(`cnt-${t.key}`);
        if (el) el.textContent = "Abrir →";
      });
    }
  };

  window.App.openSection = async function (key) {
    if (!state.conectado) return renderOffline();
    const page = window.App.Pages[key];
    if (!page) return;
    state.currentSection = key;
    state.formBackHandler = null;
    setBackButton(true, "Início");
    const main = document.getElementById("app-main");
    try {
      await page.renderList(main);
    } catch (err) {
      UI.toast(err.message, "error");
      main.innerHTML = `<div class="offline-card"><h2>Erro ao carregar seção</h2><p>${UI.esc(err.message)}</p><button class="btn btn-primary" onclick="window.App.goHome()">Voltar ao Início</button></div>`;
    }
  };

  async function init() {
    const savedTheme = localStorage.getItem("ruadoceu_theme");
    applyTheme(savedTheme === "dark");

    document.getElementById("btn-theme").onclick = () => {
      const isDark = document.documentElement.getAttribute("data-theme") === "dark";
      applyTheme(!isDark);
    };

    document.getElementById("brand-home").onclick = () => window.App.goHome();
    document.getElementById("btn-disconnect").onclick = async () => {
      try {
        await API.post("/api/desconectar");
      } catch {
        // segue limpando o estado local mesmo se houver erro
      }
      state.conectado = false;
      state.dbname = "";
      state.host = "";
      state.enums = {};
      state.formBackHandler = null;
      updateConnBadge({ conectado: false });
      UI.toast("Desconectado. Informe a URL para conectar novamente.", "info");
      UI.setStatus("Aguardando URL de conexão do PostgreSQL Aiven.");
      renderOffline("");
    };
    document.getElementById("btn-back").onclick = () => {
      if (state.formBackHandler) {
        const fn = state.formBackHandler;
        window.App.clearFormMode();
        fn();
      } else {
        window.App.goHome();
      }
    };

    try {
      const res = await API.get("/api/status");
      state.conectado = res.conectado;
      state.dbname = res.dbname;
      state.host = res.host;
      state.enums = res.enums || {};
      updateConnBadge(res);
      if (res.conectado) {
        await window.App.goHome();
      } else {
        renderOffline(res.ultimo_erro);
      }
    } catch (err) {
      updateConnBadge({ conectado: false });
      renderOffline(err.message);
    }
  }

  document.addEventListener("DOMContentLoaded", init);
})();
