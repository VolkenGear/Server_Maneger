/**
 * Carrega o conteúdo editável de content/site.json
 * e preenche os elementos com data-content no HTML.
 */
async function loadSiteContent() {
  try {
    const response = await fetch("./content/site.json");
    if (!response.ok) throw new Error("Não foi possível carregar o conteúdo");
    const data = await response.json();

    // Título e meta
    if (data.title) document.title = data.title;
    const metaDesc = document.querySelector('meta[name="description"]');
    if (metaDesc && data.description) metaDesc.setAttribute("content", data.description);

    // Helper
    const set = (selector, value, attr = "textContent") => {
      const el = document.querySelector(selector);
      if (el && value != null) {
        if (attr === "href") el.setAttribute("href", value);
        else el[attr] = value;
      }
    };

    // Hero
    if (data.hero) {
      set("[data-content='hero.badge']", data.hero.badge);
      set("[data-content='hero.title']", data.hero.title);
      set("[data-content='hero.subtitle']", data.hero.subtitle);
      set("[data-content='hero.btn_primary']", data.hero.btn_primary);
      set("[data-content='hero.btn_primary']", data.hero.btn_primary_link, "href");
      set("[data-content='hero.btn_secondary']", data.hero.btn_secondary);
      set("[data-content='hero.note']", data.hero.note);
    }

    // Recursos - título e descrição
    if (data.recursos) {
      set("[data-content='recursos.title']", data.recursos.title);
      set("[data-content='recursos.description']", data.recursos.description);

      // Cards de recursos
      const grid = document.querySelector("[data-content='recursos.items']");
      if (grid && Array.isArray(data.recursos.items)) {
        const cards = grid.querySelectorAll(".card");
        data.recursos.items.forEach((item, i) => {
          if (cards[i]) {
            const h3 = cards[i].querySelector("h3");
            const p = cards[i].querySelector("p");
            if (h3) h3.textContent = item.title;
            if (p) p.textContent = item.description;
          }
        });
      }
    }

    // Como começar
    if (data.como_comecar) {
      set("[data-content='como_comecar.title']", data.como_comecar.title);
      set("[data-content='como_comecar.description']", data.como_comecar.description);
      set("[data-content='como_comecar.callout']", data.como_comecar.callout);

      if (data.como_comecar.passo1) {
        set("[data-content='como_comecar.passo1.title']", data.como_comecar.passo1.title);
        const list1 = document.querySelector("[data-content='como_comecar.passo1.steps']");
        if (list1 && Array.isArray(data.como_comecar.passo1.steps)) {
          list1.innerHTML = data.como_comecar.passo1.steps
            .map((s) => `<li>${s}</li>`)
            .join("");
        }
      }
      if (data.como_comecar.passo2) {
        set("[data-content='como_comecar.passo2.title']", data.como_comecar.passo2.title);
        const list2 = document.querySelector("[data-content='como_comecar.passo2.steps']");
        if (list2 && Array.isArray(data.como_comecar.passo2.steps)) {
          list2.innerHTML = data.como_comecar.passo2.steps
            .map((s) => `<li>${s}</li>`)
            .join("");
        }
      }
    }

    // Segurança
    if (data.seguranca) {
      set("[data-content='seguranca.title']", data.seguranca.title);
      set("[data-content='seguranca.description']", data.seguranca.description);
      const list = document.querySelector("[data-content='seguranca.items']");
      if (list && Array.isArray(data.seguranca.items)) {
        list.innerHTML = data.seguranca.items
          .map((item) => `<li>${item}</li>`)
          .join("");
      }
    }

    // Devs
    if (data.devs) {
      set("[data-content='devs.title']", data.devs.title);
      set("[data-content='devs.description']", data.devs.description);
      set("[data-content='devs.note']", data.devs.note);
      const codeEl = document.getElementById("dev-cmd");
      if (codeEl && data.devs.commands) {
        codeEl.textContent = data.devs.commands;
      }
    }

    // Footer
    if (data.footer) {
      set("[data-content='footer.text']", data.footer.text);
      set("[data-content='footer.repo']", data.footer.repo_link, "href");
      set("[data-content='footer.releases']", data.footer.releases_link, "href");
    }

    console.log("[content-loader] Conteúdo carregado com sucesso");
  } catch (err) {
    console.warn("[content-loader] Usando conteúdo estático do HTML:", err.message);
  }
}

document.addEventListener("DOMContentLoaded", loadSiteContent);
