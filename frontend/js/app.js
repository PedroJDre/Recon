
(function () {
  const links = document.querySelectorAll("[data-page]");
  const pages = document.querySelectorAll(".page");

  // Shared icon system.
  const icons = {
    dashboard: '<rect x="3" y="3" width="7" height="9" rx="1"/><rect x="14" y="3" width="7" height="5" rx="1"/><rect x="14" y="12" width="7" height="9" rx="1"/><rect x="3" y="16" width="7" height="5" rx="1"/>',
    map: '<circle cx="12" cy="12" r="9"/><path d="M3 12h18M12 3c5 5 5 13 0 18M12 3c-5 5-5 13 0 18"/>',
    companies: '<rect x="4" y="3" width="16" height="18" rx="2"/><path d="M9 21v-4h6v4M8 7h2m4 0h2M8 11h2m4 0h2"/>',
    contacts: '<circle cx="9" cy="8" r="3"/><path d="M3 21v-3a6 6 0 0 1 12 0v3M16 5a3 3 0 0 1 0 6m2 3a5 5 0 0 1 3 4v3"/>',
    enrichment: '<circle cx="12" cy="12" r="9"/><circle cx="12" cy="12" r="5"/><circle cx="12" cy="12" r="1"/>',
    outreach: '<rect x="3" y="5" width="18" height="14" rx="2"/><path d="m3 7 9 6 9-6"/>',
    pipeline: '<rect x="3" y="4" width="5" height="16" rx="1"/><rect x="10" y="4" width="5" height="10" rx="1"/><rect x="17" y="4" width="4" height="13" rx="1"/>',
    sourcing: '<ellipse cx="12" cy="5" rx="9" ry="3"/><path d="M3 5v14c0 4 18 4 18 0V5M3 12c0 4 18 4 18 0"/>',
    users: '<circle cx="12" cy="8" r="4"/><path d="M4 21v-2a8 8 0 0 1 16 0v2"/>',
    search: '<circle cx="10" cy="10" r="6"/><path d="m15 15 6 6"/>',
    moon: '<path d="M20 15A9 9 0 0 1 9 4a9 9 0 1 0 11 11Z"/>',
    sun: '<circle cx="12" cy="12" r="4"/><path d="M12 2v2m0 16v2M2 12h2m16 0h2M5 5l2 2m10 10 2 2M19 5l-2 2M7 17l-2 2"/>',
    refresh: '<path d="M20 7v5h-5M4 17v-5h5"/><path d="M5 8a8 8 0 0 1 14-1l1 5M4 12l1 5a8 8 0 0 0 14-1"/>',
    arrow: '<path d="m9 6 6 6-6 6"/>',
    radar: '<circle cx="12" cy="12" r="9"/><circle cx="12" cy="12" r="5"/><path d="m12 12 7-7"/><circle cx="12" cy="12" r="1"/>',
  };

  function icon(name) {
    return `<svg viewBox="0 0 24 24" fill="none"
      stroke="currentColor" stroke-width="1.7"
      stroke-linecap="round" stroke-linejoin="round"
      aria-hidden="true">${icons[name] || ""}</svg>`;
  }

  // A text box that finds companies or contacts on the server while you type,
  // instead of a list with every one of them. The chosen id goes in `hidden`.
  let finders = 0;
  function finder(input, hidden, { path, label, onPick = () => {} }) {
    const list = document.createElement("datalist");
    list.id = "recon-finder-" + ++finders;
    input.setAttribute("list", list.id);
    input.autocomplete = "off";
    input.after(list);
    let found = new Map();
    let timer;
    let asked = 0;

    function pick(item) {
      const value = item ? String(item.id) : "";
      if (hidden.value === value) return;
      hidden.value = value;
      onPick(item);
    }

    input.addEventListener("input", () => {
      const text = input.value.trim();
      const match = found.get(text);
      pick(match || null);
      clearTimeout(timer);
      if (match || text.length < 2) return;
      timer = setTimeout(async () => {
        const ask = ++asked;
        try {
          const response = await fetch(path + encodeURIComponent(text));
          const items = response.ok ? await response.json() : [];
          if (ask !== asked) return;
          found = new Map(items.map((item) => [label(item), item]));
          list.replaceChildren(...[...found.keys()].map((key) => new Option(key)));
          const exact = found.get(input.value.trim());
          if (exact) pick(exact);
        } catch {
          // Typing again tries again.
        }
      }, 200);
    });

    return {
      set(item) {
        input.value = item ? label(item) : "";
        if (item) found.set(label(item), item);
        pick(item);
      },
    };
  }

  const companyLabel = (company) => `${company.name} (${company.country})`;
  const contactLabel = (contact) =>
    `${contact.first_name} ${contact.last_name}, ${contact.job_title} #${contact.id}`;

  window.Recon = { icon, finder, companyLabel, contactLabel };

  // Sidebar navigation.
  const navigation = Array.from(links, (link) => ({
    page: link.dataset.page,
    label: link.textContent.trim(),
    link,
  }));

  for (const item of navigation) {
    item.link.innerHTML =
      `${icon(item.page)}<span>${item.label}</span>`;
  }

  document.querySelector(".brand-mark").innerHTML = icon("radar");

  function navigate() {
    const requested = window.location.hash.slice(1);
    const active = navigation.find(
      (item) => item.page === requested
    ) || navigation[0];

    for (const page of pages) {
      page.hidden = page.id !== active.page;
    }

    for (const item of navigation) {
      if (item.page === active.page) {
        item.link.setAttribute("aria-current", "page");
      } else {
        item.link.removeAttribute("aria-current");
      }
    }

    document.getElementById("page-title").textContent = active.label;
    document.title = `${active.label} | Recon`;

    window.scrollTo(0, 0);

    window.dispatchEvent(new CustomEvent("recon:navigate", {
      detail: { page: active.page },
    }));
  }

  // Header controls.
  const toolbar = document.createElement("div");
  toolbar.className = "toolbar";

  toolbar.innerHTML = `
    <button class="icon-button" id="refresh-button"
      title="Refresh workspace" aria-label="Refresh workspace">
      ${icon("refresh")}
    </button>
    <button class="icon-button" id="theme-button"
      title="Switch theme" aria-label="Switch theme">
    </button>
    <span class="workspace-avatar" title="Recon workspace">R</span>
  `;

  document.querySelector(".workspace-label").replaceWith(toolbar);

  // Light and dark themes.
  const themeButton = document.getElementById("theme-button");

  function setTheme(theme) {
    document.documentElement.dataset.theme = theme;
    localStorage.setItem("recon-theme", theme);

    themeButton.innerHTML = icon(theme === "dark" ? "sun" : "moon");
    themeButton.setAttribute("aria-pressed", String(theme === "dark"));
  }

  setTheme(localStorage.getItem("recon-theme") === "dark"
    ? "dark" : "light");

  themeButton.addEventListener("click", () => {
    setTheme(document.documentElement.dataset.theme === "dark"
      ? "light" : "dark");
  });

  document.getElementById("refresh-button")
    .addEventListener("click", () => window.location.reload());

  // Keyboard-accessible command palette.
  const palette = document.createElement("dialog");
  palette.className = "command-palette";
  palette.setAttribute("aria-label", "Quick navigation");

  palette.innerHTML = `
    <div class="command-input">
      ${icon("search")}
      <input placeholder="Jump to a module..."
        aria-label="Find a module" autocomplete="off">
      <kbd>Esc</kbd>
    </div>
    <div class="command-results"></div>
    <div class="command-footer">
      Recon Workspace
      <span>Enter to navigate</span>
    </div>
  `;

  document.body.append(palette);

  const search = palette.querySelector("input");
  const results = palette.querySelector(".command-results");

  function goTo(page) {
    window.location.hash = page;
    palette.close();
  }

  function renderCommands() {
    const query = search.value.toLowerCase().trim();

    const matches = navigation.filter(
      (item) => item.label.toLowerCase().includes(query)
    );

    results.replaceChildren();

    for (const item of matches) {
      const button = document.createElement("button");
      button.type = "button";
      button.className = "command-item";
      button.innerHTML = `${icon(item.page)}
        <span>${item.label}</span>${icon("arrow")}`;

      button.addEventListener("click", () => goTo(item.page));
      results.append(button);
    }

    if (!matches.length) {
      const message = document.createElement("p");
      message.className = "command-empty";
      message.textContent = "No matching modules.";
      results.append(message);
    }
  }

  function openPalette() {
    if (palette.open) return;
    search.value = "";
    renderCommands();
    palette.showModal();
    search.focus();
  }

  search.addEventListener("input", renderCommands);

  search.addEventListener("keydown", (event) => {
    if (event.key === "Enter") {
      event.preventDefault();
      results.querySelector("button")?.click();
    }

    if (event.key === "ArrowDown") {
      event.preventDefault();
      results.querySelector("button")?.focus();
    }
  });

  palette.addEventListener("click", (event) => {
    if (event.target === palette) palette.close();
  });

  document.addEventListener("keydown", (event) => {
    if ((event.ctrlKey || event.metaKey)
        && event.key.toLowerCase() === "k") {
      event.preventDefault();

      if (palette.open) palette.close();
      else openPalette();
    }
  });

  // API connection status.
  async function checkConnection() {
    const dot = document.getElementById("connection-dot");
    const status = document.getElementById("connection-status");

    try {
      const response = await fetch("/api/health");
      if (!response.ok) throw new Error("API unavailable");

      dot.className = "connection-dot online";
      status.textContent = "API connected";
    } catch {
      dot.className = "connection-dot offline";
      status.textContent = "API unavailable";
    }
  }

  window.addEventListener("hashchange", navigate);
  window.addEventListener("focus", checkConnection);

  navigate();
  checkConnection();
})();
