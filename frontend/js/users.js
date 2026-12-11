(function () {
  const root = document.getElementById("users");
  if (!root) {
    return;
  }

  const API = "/api/users";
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

  const title = el("h2", "Users");
  const intro = el("p", "Manage team members registered in Recon.");
  const form = el("form");
  const nameInput = el("input");
  nameInput.name = "name";
  nameInput.placeholder = "Name";
  nameInput.required = true;
  const emailInput = el("input");
  emailInput.name = "email";
  emailInput.type = "email";
  emailInput.placeholder = "Email";
  emailInput.required = true;
  const save = el("button", "Add user");
  save.type = "submit";
  const cancel = el("button", "Cancel");
  cancel.type = "button";
  cancel.hidden = true;
  form.append(nameInput, emailInput, save, cancel);

  const error = el("p");
  error.className = "error";
  const count = el("p");
  const table = el("table");

  const totalMetric = metric(
    "Total users", "Registered team members"
  );
  const domainMetric = metric(
    "Email domains", "Distinct email domains"
  );

  const stats = el("div");
  stats.className = "stats-grid";
  stats.append(totalMetric.card, domainMetric.card);

  const domainList = el("ul");
  const distribution = el("details");
  distribution.style.marginBottom = "18px";
  distribution.append(
    el("summary", "Email domain distribution"),
    domainList
  );

  root.replaceChildren(
    pageHeading(title, intro, "TEAM MANAGEMENT"),
    stats,
    distribution,
    form,
    error,
    count,
    panel(el("h3", "Team directory"), table)
  );

  function showError(message) {
    error.textContent = message;
  }

  function resetForm() {
    editingId = null;
    form.reset();
    save.textContent = "Add user";
    cancel.hidden = true;
  }

  function startEditing(user) {
    editingId = user.id;
    nameInput.value = user.name;
    emailInput.value = user.email;
    save.textContent = "Save changes";
    cancel.hidden = false;
    showError("");
  }

  async function removeUser(user) {
    if (!window.confirm("Delete " + user.name + "?")) {
      return;
    }
    try {
      await request("/" + user.id, { method: "DELETE" });
      if (editingId === user.id) {
        resetForm();
      }
      showError("");
      await load();
    } catch (problem) {
      showError(problem.message);
    }
  }

  function renderTable(users) {
    count.textContent = users.length + (users.length === 1 ? " user" : " users");
    const head = el("tr");
    for (const label of ["Name", "Email", ""]) {
      head.append(el("th", label));
    }
    const rows = users.map((user) => {
      const row = el("tr");
      row.append(el("td", user.name), el("td", user.email));
      const edit = el("button", "Edit");
      edit.addEventListener("click", () => startEditing(user));
      const remove = el("button", "Delete");
      remove.addEventListener("click", () => removeUser(user));
      const actions = el("td");
      actions.append(edit, remove);
      row.append(actions);
      return row;
    });
    if (rows.length === 0) {
      const row = el("tr");
      row.append(el("td", "No users yet. Add one above."));
      rows.push(row);
    }
    table.replaceChildren(head, ...rows);
  }

  function renderSummary(data) {
    const domains = Object.entries(data.by_domain)
      .sort((a, b) => b[1] - a[1]);

    totalMetric.value.textContent = data.total_users;
    domainMetric.value.textContent = domains.length;

    domainList.replaceChildren(
      ...domains.map(([domain, total]) =>
        el("li", domain + ": " + total)
      )
    );

    if (!domains.length) {
      domainList.append(el("li", "No domains available."));
    }
  }

  async function load() {
    try {
      renderTable(await request("/"));
      renderSummary(await request("/summary"));
      showError("");
    } catch (problem) {
      showError(problem.message);
    }
  }

  form.addEventListener("submit", async (event) => {
    event.preventDefault();
    const values = { name: nameInput.value, email: emailInput.value };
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
    if (event.detail.page === "users") load();
  });

  if (!root.hidden) load();
})();
