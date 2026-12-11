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
  const intro = el("p", "The people in the team who own records in Recon.");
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
  error.style.color = "crimson";
  const count = el("p");
  const table = el("table");

  root.replaceChildren(title, intro, form, error, count, table);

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
      .map(([domain, total]) => domain + ": " + total)
      .join(", ");
    count.textContent =
      data.total_users +
      (data.total_users === 1 ? " user" : " users") +
      (domains ? " (" + domains + ")" : "");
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

  load();
})();
