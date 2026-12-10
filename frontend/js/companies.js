(function () {
  const root = document.getElementById("companies");
  if (!root) {
    return;
  }

  const API = "/api/companies";
  let editingId = null;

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

  async function request(path, options) {
    let response;
    try {
      response = await fetch(API + path, options);
    } catch {
      throw new Error("Cannot reach the API at " + API);
    }
    if (response.status === 204) {
      return null;
    }
    const body = await response.json().catch(() => null);
    if (!response.ok) {
      throw new Error(describeError(body, response.status));
    }
    return body;
  }

  const title = el("h2", "Companies");
  const summary = el("div");
  const form = el("form");
  const error = el("p");
  error.style.color = "crimson";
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

  root.replaceChildren(title, summary, form, error, table);

  function showError(message) {
    error.textContent = message;
  }

  function resetForm() {
    editingId = null;
    form.reset();
    save.textContent = "Add";
    cancel.hidden = true;
  }

  function renderCounts(heading, counts) {
    const block = el("div");
    block.append(el("h3", heading));
    const list = el("ul");
    for (const [label, count] of Object.entries(counts)) {
      list.append(el("li", label + ": " + count));
    }
    block.append(list);
    return block;
  }

  function renderSummary(data) {
    const average =
      data.average_size === null ? "no data" : String(data.average_size);
    summary.replaceChildren(
      el("p", data.total + " companies, average size " + average),
      renderCounts("By industry", data.by_industry),
      renderCounts("By country", data.by_country),
    );
  }

  function startEditing(company) {
    editingId = company.id;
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
    table.replaceChildren(head, ...rows);
  }

  async function load() {
    try {
      const companies = await request("/");
      renderTable(companies);
      showError("");

      try {
        const data = await request("/summary");
        renderSummary(data);
      } catch {
        summary.replaceChildren(
          el("p", "Market summary unavailable.")
        );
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

  load();
})();
