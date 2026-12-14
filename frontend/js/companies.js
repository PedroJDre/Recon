(function () {
  const root = document.getElementById("companies");
  if (!root) {
    return;
  }

  const API = "/api/companies";
  let editingId = null;
  let currentPage = 1;
  let searchTimer = null;
  let asked = 0;
  let pageSize = 10;

  function el(tag, text) {
    const element = document.createElement(tag);
    if (text !== undefined) {
      element.textContent = text;
    }
    return element;
  }

  function describeError(body, status) {
    if (body && typeof body.detail === "string") {
      return body.detail;
    }
    if (body && Array.isArray(body.detail)) {
      return body.detail
        .map((item) => item.loc.slice(1).join(".") + ": " + item.msg)
        .join("; ");
    }
    return "The request failed (" + status + ")";
  }

  async function send(path, options) {
    let response;
    try {
      response = await fetch(API + path, options);
    } catch {
      throw new Error("Cannot reach the API at " + API);
    }
    const body = response.status === 204
      ? null : await response.json().catch(() => null);
    if (!response.ok) {
      throw new Error(describeError(body, response.status));
    }
    return { body, total: Number(response.headers.get("X-Total-Count")) };
  }

  async function request(path, options) {
    return (await send(path, options)).body;
  }

  const title = el("div");
  title.className = "dashboard-heading";

  const heading = el("div");

  heading.append(
    el("h2", "Companies"),
    el("p", "Explore and manage your target companies.")
  );

  title.append(heading);
  const summary = el("div");
  const form = el("form");
  const error = el("p");
  error.className = "error";
  const table = el("table");

  const fields = [
    ["name", "Name", true],
    ["website", "Website", false],
    ["industry", "Industry", true],
    ["country", "Country", true],
    ["size_range", "Size (for example 11-50)", true],
  ];
  for (const [name, placeholder, required] of fields) {
    const input = el("input");
    input.name = name;
    input.placeholder = placeholder;
    input.required = required;
    form.append(input);
  }
  const save = el("button", "Add");
  save.type = "submit";
  const cancel = el("button", "Cancel");
  cancel.type = "button";
  cancel.hidden = true;
  form.append(save, cancel);

  summary.hidden = true;
  summary.style.marginBottom = "20px";

  const summaryMessage = el("p");
  summaryMessage.className = "error";
  summaryMessage.hidden = true;

  const stats = el("div");
  stats.className = "stats-grid";

  function metric(label, description) {
    const card = el("div");
    card.className = "kpi-card";
    const value = el("strong", "—");
    card.append(
      el("span", label),
      value,
      el("small", description)
    );
    stats.append(card);
    return value;
  }

  const totalValue = metric(
    "Total companies", "Companies in your directory"
  );
  const averageValue = metric(
    "Estimated average size", "Employees per company"
  );
  const countriesValue = metric(
    "Countries", "Geographic coverage"
  );

  const charts = el("div");
  charts.className = "dashboard-grid";
  charts.style.gridTemplateColumns =
    "repeat(auto-fit, minmax(min(100%, 300px), 1fr))";

  function chartPanel(label) {
    const panel = el("div");
    panel.className = "dashboard-panel";

    const heading = el("div");
    heading.className = "panel-heading";
    heading.append(
      el("h3", label),
      el("p", "Top 6 categories")
    );

    const container = el("div");
    const details = el("details");
    const list = el("ul");

    details.append(el("summary", "Full distribution"), list);
    panel.append(heading, container, details);
    charts.append(panel);

    return { container, list };
  }

  const industryChart = chartPanel("Companies by industry");
  const countryChart = chartPanel("Companies by country");

  summary.append(stats, charts);

  const directory = el("div");
  directory.className = "dashboard-panel";

  const directoryHeading = el("div");
  directoryHeading.className = "panel-heading";
  directoryHeading.append(el("h3", "Company directory"));

  const filters = el("div");
  filters.className = "filters";

  const search = el("input");
  search.type = "search";
  search.placeholder = "Search company, industry, country...";
  search.setAttribute("aria-label", "Search companies");

  const clear = el("button", "Clear search");
  clear.type = "button";
  filters.append(search, clear);

  const count = el("p");

  const addCompany = el("button", "+ Add company");
  addCompany.type = "button";
  addCompany.className = "secondary-button";
  addCompany.setAttribute("aria-expanded", "false");
  title.append(addCompany);

  form.hidden = true;

  addCompany.addEventListener("click", () => {
    resetForm();
    form.hidden = false;
    cancel.hidden = false;
    addCompany.setAttribute("aria-expanded", "true");
    showError("");
    form.scrollIntoView({ block: "nearest" });
    form.elements.name.focus();
  });

  const pagination = el("div");
  pagination.className = "filters";
  pagination.style.marginTop = "15px";
  pagination.style.alignItems = "center";

  const sizeSelect = el("select");
  sizeSelect.setAttribute("aria-label", "Companies per page");

  for (const size of [10, 25, 50]) {
    const option = el("option", String(size));
    option.value = String(size);
    sizeSelect.append(option);
  }

  const previous = el("button", "Previous");
  previous.type = "button";

  const next = el("button", "Next");
  next.type = "button";

  const pageInfo = el("span");

  pagination.append(
    el("span", "Page size"),
    sizeSelect,
    previous,
    pageInfo,
    next
  );

  sizeSelect.addEventListener("change", () => {
    pageSize = Number(sizeSelect.value);
    currentPage = 1;
    applyFilters();
  });

  previous.addEventListener("click", () => {
    currentPage -= 1;
    applyFilters();
  });

  next.addEventListener("click", () => {
    currentPage += 1;
    applyFilters();
  });

  const wrapper = el("div");
  wrapper.className = "table-wrap";
  wrapper.append(table);

  directory.append(
    directoryHeading, filters, count, wrapper, pagination
  );

  root.replaceChildren(
    title, summaryMessage, summary, form, error, directory
  );

  // The server keeps the companies: each page asks only for the rows it shows.
  async function applyFilters() {
    const ask = ++asked;
    const query = new URLSearchParams({
      skip: String((currentPage - 1) * pageSize),
      limit: String(pageSize),
    });
    const text = search.value.trim();
    if (text) query.set("q", text);
    let page;
    try {
      page = await send("/?" + query);
    } catch (problem) {
      showError(problem.message);
      return;
    }
    if (ask !== asked) return;
    const total = page.total;
    const totalPages = Math.max(1, Math.ceil(total / pageSize));
    if (currentPage > totalPages) {
      currentPage = totalPages;
      applyFilters();
      return;
    }
    const start = (currentPage - 1) * pageSize;
    const end = start + page.body.length;

    renderTable(page.body);

    pageInfo.textContent = `Page ${currentPage.toLocaleString("en-US")} of ` +
      totalPages.toLocaleString("en-US");
    previous.disabled = currentPage <= 1;
    next.disabled = currentPage >= totalPages;

    count.textContent = total
      ? `Showing ${(start + 1).toLocaleString("en-US")}-` +
        `${end.toLocaleString("en-US")} of ${total.toLocaleString("en-US")} companies`
      : "No matching companies";
  }

  search.addEventListener("input", () => {
    currentPage = 1;
    clearTimeout(searchTimer);
    searchTimer = setTimeout(applyFilters, 250);
  });

  clear.addEventListener("click", () => {
    search.value = "";
    currentPage = 1;
    applyFilters();
  });

  function showError(message) {
    error.textContent = message;
  }

  function resetForm() {
    editingId = null;
    form.reset();
    save.textContent = "Add";
    cancel.hidden = true;
    form.hidden = true;
    addCompany.setAttribute("aria-expanded", "false");
  }

  function renderCounts(panel, counts) {
    const entries = Object.entries(counts)
      .sort((a, b) => b[1] - a[1] || a[0].localeCompare(b[0]));

    panel.list.replaceChildren(
      ...entries.map(([label, count]) =>
        el("li", `${label}: ${count}`)
      )
    );

    if (!entries.length) {
      panel.container.replaceChildren(el("p", "No data available."));
      return;
    }

    const top = entries.slice(0, 6);

    if (!window.ReconCharts?.industries(panel.container, top)) {
      const fallback = el("ul");
      for (const [label, count] of top) {
        fallback.append(el("li", `${label}: ${count}`));
      }
      panel.container.replaceChildren(fallback);
    }
  }

  function renderSummary(data) {
    summary.hidden = false;
    summaryMessage.hidden = true;

    totalValue.textContent = data.total.toLocaleString("en-US");

    averageValue.textContent =
      data.average_size == null
        ? "N/A"
        : Number(data.average_size).toLocaleString("en-GB", {
            maximumFractionDigits: 1,
          });

    countriesValue.textContent =
      Object.keys(data.by_country).length;

    renderCounts(industryChart, data.by_industry);
    renderCounts(countryChart, data.by_country);
  }

  function startEditing(company) {
    editingId = company.id;
    form.hidden = false;
    addCompany.setAttribute("aria-expanded", "true");
    form.scrollIntoView({ block: "nearest" });
    form.elements.name.focus();
    for (const [name] of fields) {
      form.elements[name].value = company[name] === null ? "" : company[name];
    }
    save.textContent = "Save changes";
    cancel.hidden = false;
    showError("");
  }

  async function removeCompany(company) {
    if (!window.confirm("Delete " + company.name + "?")) {
      return;
    }
    try {
      await request("/" + company.id, { method: "DELETE" });
      if (editingId === company.id) {
        resetForm();
      }
      showError("");
      await load();
    } catch (problem) {
      showError(problem.message);
    }
  }

  function renderTable(companies) {
    const head = el("tr");
    for (const label of ["Name", "Website", "Industry", "Country", "Size"]) {
      head.append(el("th", label));
    }
    head.append(el("th"));
    const rows = companies.map((company) => {
      const row = el("tr");
      for (const key of ["name", "website", "industry", "country", "size_range"]) {
        row.append(el("td", company[key] === null ? "" : company[key]));
      }
      const edit = el("button", "Edit");
      edit.addEventListener("click", () => startEditing(company));
      const remove = el("button", "Delete");
      remove.addEventListener("click", () => removeCompany(company));
      const actions = el("td");
      actions.append(edit, remove);
      row.append(actions);
      return row;
    });
    if (!rows.length) {
      const row = el("tr");
      const cell = el("td", "No matching companies.");
      cell.colSpan = 6;
      cell.className = "empty-state";
      row.append(cell);
      rows.push(row);
    }

    const thead = el("thead");
    thead.append(head);

    const tbody = el("tbody");
    tbody.append(...rows);

    table.replaceChildren(thead, tbody);
  }

  async function load() {
    try {
      showError("");
      await applyFilters();

      try {
        const data = await request("/summary");
        renderSummary(data);
      } catch {
        summary.hidden = true;
        summaryMessage.textContent = "Market summary unavailable.";
        summaryMessage.hidden = false;
      }
    } catch (problem) {
      showError(problem.message);
    }
  }

  form.addEventListener("submit", async (event) => {
    event.preventDefault();
    const values = Object.fromEntries(new FormData(form));
    values.website = values.website.trim() === "" ? null : values.website;
    const path = editingId === null ? "/" : "/" + editingId;
    const method = editingId === null ? "POST" : "PUT";
    try {
      await request(path, {
        method,
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(values),
      });
      resetForm();
      showError("");
      await load();
    } catch (problem) {
      showError(problem.message);
    }
  });

  cancel.addEventListener("click", () => {
    resetForm();
    showError("");
  });

  window.addEventListener("recon:navigate", (event) => {
    if (event.detail.page === "companies") load();
  });

  if (!root.hidden) load();
})();
