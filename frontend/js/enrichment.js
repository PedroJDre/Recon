(function () {
  const root = document.getElementById("enrichment");
  if (!root) {
    return;
  }

  const API = "/api/enrichment";
  const FIELDS = ["job_title", "industry", "country", "size_range"];
  let editingId = null;

  function el(tag, text) {
    const element = document.createElement(tag);
    if (text !== undefined) {
      element.textContent = text;
    }
    return element;
  }


  function metric(label, description) {
    const card = el("div");
    card.className = "kpi-card";

    const value = el("strong", "—");
    card.append(
      el("span", label),
      value,
      el("small", description)
    );

    return { card, value };
  }

  function panel(title, table, controls = []) {
    const container = el("div");
    container.className = "dashboard-panel";
    container.style.minHeight = "0";
    container.style.marginBottom = "18px";

    const heading = el("div");
    heading.className = "panel-heading";
    heading.append(title, ...controls);

    const wrapper = el("div");
    wrapper.className = "table-wrap";
    wrapper.append(table);

    container.append(heading, wrapper);
    return container;
  }

  function pageHeading(title, intro, category) {
    const header = el("div");
    header.className = "dashboard-heading";

    const text = el("div");
    const eyebrow = el("span", category);
    eyebrow.className = "eyebrow";

    text.append(eyebrow, title, intro);
    header.append(text);
    return header;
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

  async function request(url, options) {
    let response;
    try {
      response = await fetch(url, options);
    } catch {
      throw new Error("Cannot reach the API at " + url);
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

  // Page layout: rules section, then fit scores section.
  const title = el("h2", "Enrichment");
  const intro = el(
    "p",
    "ICP rules give points when a contact matches. " +
      "A contact's fit score is the sum of matching rules, capped at 100."
  );

  const rulesTitle = el("h3", "ICP rules");
  const form = el("form");
  const fieldSelect = el("select");
  fieldSelect.name = "field";
  for (const field of FIELDS) {
    const option = el("option", field);
    option.value = field;
    fieldSelect.append(option);
  }
  const valueInput = el("input");
  valueInput.name = "value";
  valueInput.placeholder = "Value (for example Fintech)";
  valueInput.required = true;
  const pointsInput = el("input");
  pointsInput.name = "points";
  pointsInput.type = "number";
  pointsInput.min = "0";
  pointsInput.max = "100";
  pointsInput.placeholder = "Points (0-100)";
  pointsInput.required = true;
  const save = el("button", "Add rule");
  save.type = "submit";
  const cancel = el("button", "Cancel");
  cancel.type = "button";
  cancel.hidden = true;
  form.append(fieldSelect, valueInput, pointsInput, save, cancel);

  const error = el("p");
  error.className = "error";
  const rulesTable = el("table");

  const scoresTitle = el("h3", "Contact fit scores");
  const refresh = el("button", "Recalculate scores");
  refresh.type = "button";
  const scoresTable = el("table");

  const ruleMetric = metric(
    "ICP rules", "Active scoring criteria"
  );
  const contactsMetric = metric(
    "Contacts scored", "Contacts evaluated against rules"
  );
  const averageMetric = metric(
    "Average fit score", "Mean score out of 100"
  );

  const stats = el("div");
  stats.className = "stats-grid";

  stats.append(
    ruleMetric.card,
    contactsMetric.card,
    averageMetric.card
  );

  root.replaceChildren(
    pageHeading(title, intro, "LEAD INTELLIGENCE"),
    stats,
    form,
    error,
    panel(rulesTitle, rulesTable),
    panel(scoresTitle, scoresTable, [refresh])
  );

  function showError(message) {
    error.textContent = message;
  }

  function resetForm() {
    editingId = null;
    form.reset();
    save.textContent = "Add rule";
    cancel.hidden = true;
  }

  function startEditing(rule) {
    editingId = rule.id;
    fieldSelect.value = rule.field;
    valueInput.value = rule.value;
    pointsInput.value = rule.points;
    save.textContent = "Save changes";
    cancel.hidden = false;
    showError("");
  }

  async function removeRule(rule) {
    if (!window.confirm("Delete the rule " + rule.field + " = " + rule.value + "?")) {
      return;
    }
    try {
      await request(API + "/" + rule.id, { method: "DELETE" });
      if (editingId === rule.id) {
        resetForm();
      }
      showError("");
      await load();
    } catch (problem) {
      showError(problem.message);
    }
  }

  function renderRules(rules) {
    ruleMetric.value.textContent = rules.length;
    const head = el("tr");
    for (const label of ["Field", "Value", "Points", ""]) {
      head.append(el("th", label));
    }
    const rows = rules.map((rule) => {
      const row = el("tr");
      row.append(el("td", rule.field), el("td", rule.value), el("td", "+" + rule.points));
      const edit = el("button", "Edit");
      edit.addEventListener("click", () => startEditing(rule));
      const remove = el("button", "Delete");
      remove.addEventListener("click", () => removeRule(rule));
      const actions = el("td");
      actions.append(edit, remove);
      row.append(actions);
      return row;
    });
    if (rows.length === 0) {
      const row = el("tr");
      row.append(el("td", "No rules yet. Add one above."));
      rows.push(row);
    }
    rulesTable.replaceChildren(head, ...rows);
  }

  // One score request per contact, then sort from best to worst fit.
  async function loadScores() {
    const contacts = await request("/api/contacts/");
    const results = [];
    for (const contact of contacts) {
      const result = await request(API + "/score/" + contact.id);
      results.push({ contact, result });
    }
    results.sort((a, b) => b.result.score - a.result.score);

    contactsMetric.value.textContent = results.length;

    const average = results.length
      ? results.reduce((sum, item) => sum + item.result.score, 0)
          / results.length
      : null;

    averageMetric.value.textContent =
      average === null ? "N/A" : average.toFixed(1);

    const head = el("tr");
    for (const label of ["Contact", "Job title", "Fit score", "Reasons"]) {
      head.append(el("th", label));
    }
    const rows = results.map(({ contact, result }) => {
      const row = el("tr");
      row.append(
        el("td", contact.first_name + " " + contact.last_name),
        el("td", contact.job_title),
        (() => {
          const cell = el("td");
          const score = el("span", result.score + " / 100");
          score.className = "score-label";
          cell.append(score);
          return cell;
        })(),
        el("td", result.reasons.length ? result.reasons.join(", ") : "No matching rules")
      );
      return row;
    });
    if (rows.length === 0) {
      const row = el("tr");
      row.append(el("td", "No contacts yet."));
      rows.push(row);
    }
    scoresTable.replaceChildren(head, ...rows);
  }

  async function load() {
    try {
      renderRules(await request(API + "/"));
      await loadScores();
      showError("");
    } catch (problem) {
      showError(problem.message);
    }
  }

  form.addEventListener("submit", async (event) => {
    event.preventDefault();
    const values = {
      field: fieldSelect.value,
      value: valueInput.value,
      points: Number(pointsInput.value),
    };
    const url = editingId === null ? API + "/" : API + "/" + editingId;
    const method = editingId === null ? "POST" : "PUT";
    try {
      await request(url, {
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

  refresh.addEventListener("click", load);

  window.addEventListener("recon:navigate", (event) => {
    if (event.detail.page === "enrichment") load();
  });

  if (!root.hidden) load();
})();
