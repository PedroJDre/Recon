
(function () {
  const root = document.getElementById("contacts");
  if (!root) return;

  const icon = window.Recon.icon;

  let table = null;
  let companies = {};
  let users = [];
  let searchTimer;
  let editingId = null;
  let loading = false;
  let saving = false;
  let statsRequest = 0;
  let toastTimer;

  root.innerHTML = `
    <div class="contacts-heading">
      <div>
        <h2>Contacts</h2>
        <p>Discover and manage your business relationships.</p>
      </div>
      <div class="contact-toolbar">
        <button id="contacts-export">Export CSV</button>
        <button id="contacts-add" class="primary-button">
          + Add contact
        </button>
      </div>
    </div>

    <div class="stats-grid">
      <div class="kpi-card">
        <div class="kpi-heading">
          Total contacts
        </div>
        <strong id="contacts-total">—</strong>
        <small>People in your network</small>
      </div>

      <div class="kpi-card">
        <div class="kpi-heading">
          Reachable contacts
        </div>
        <strong id="contacts-reachable">—</strong>
        <small>Available for outreach</small>
      </div>

      <div class="kpi-card">
        <div class="kpi-heading">
          Reachability
        </div>
        <strong id="contacts-rate">—</strong>
        <small>Percentage of reachable contacts</small>
      </div>
    </div>

    <div class="contacts-panel">
      <div class="contacts-table-heading">
        <div>
          <h3>All contacts</h3>
          <span class="muted">Manage your contact directory</span>
        </div>
        <button id="contacts-refresh" class="secondary-button">
          ${icon("refresh")} Refresh
        </button>
      </div>

      <div class="filters contacts-filters">
        <div class="contact-search">
          ${icon("search")}
          <input id="contacts-search"
            placeholder="Search name, company, email, owner..."
            aria-label="Search contacts">
        </div>

        <input id="contacts-company-search" type="search"
          placeholder="Any company" aria-label="Filter by company">
        <input id="contacts-company-filter" type="hidden">

        <select id="contacts-status-filter"
          aria-label="Filter by status">
          <option value="">All statuses</option>
          <option value="reachable">Reachable</option>
          <option value="no_email">No email</option>
          <option value="opted_out">Opted out</option>
        </select>

        <button id="contacts-clear">Clear filters</button>
      </div>

      <p id="contacts-message" role="status"></p>
      <div id="contacts-table"></div>
    </div>

    <dialog class="contact-drawer" id="contact-drawer"
      aria-labelledby="contact-drawer-title">

      <div class="drawer-header">
        <div>
          <h2 id="contact-drawer-title">New contact</h2>
        </div>
        <button id="contact-close" type="button"
          aria-label="Close panel">✕</button>
      </div>

      <form id="contact-form">
        <div class="drawer-fields">

          <label>Company
            <input id="contact-company" type="search" required
              placeholder="Type to find the company">
            <input name="company_id" type="hidden">
          </label>

          <label>First name
            <input name="first_name" maxlength="100" required>
          </label>

          <label>Last name
            <input name="last_name" maxlength="100" required>
          </label>

          <label>Email address
            <input name="email" type="email" maxlength="200"
              placeholder="name@example.com">
          </label>

          <label>Job title
            <input name="job_title" maxlength="100" required>
          </label>

          <label>Owner (optional)
            <select name="owner_id"></select>
          </label>

          <p id="contact-form-error" class="error" role="alert"></p>
        </div>

        <div class="drawer-footer">
          <button type="button" id="contact-cancel">Cancel</button>
          <button type="submit" id="contact-save">Create contact</button>
        </div>
      </form>
    </dialog>

    <div id="contacts-toast" class="recon-toast"
      role="status" hidden></div>
  `;

  const find = (selector) => root.querySelector(selector);
  const drawer = find("#contact-drawer");
  const form = find("#contact-form");
  const search = find("#contacts-search");
  const companyFilter = find("#contacts-company-filter");
  const statusFilter = find("#contacts-status-filter");

  async function request(path, options) {
    const response = await fetch("/api" + path, options);

    if (response.status === 204) return null;

    const body = await response.json().catch(() => null);

    if (!response.ok) {
      let detail = body?.detail;

      if (Array.isArray(detail)) {
        detail = detail.map((item) => item.msg).join("; ");
      }

      throw new Error(
        `${response.status}: ${detail || response.statusText}`
      );
    }

    return body;
  }

  function notify(message, error = false) {
    const toast = find("#contacts-toast");

    clearTimeout(toastTimer);

    toast.textContent = message;
    toast.className = `recon-toast ${error ? "toast-error" : ""}`;
    toast.hidden = false;

    toastTimer = setTimeout(() => {
      toast.hidden = true;
    }, 4500);
  }

  function contactStatus(contact) {
    if (contact.opted_out) return "Opted out";
    if (!contact.email?.trim()) return "No email";
    return "Reachable";
  }

  function companyName(id) {
    return companies[id]?.name || `Company ${id}`;
  }

  // Companies are found as you type: there can be too many for a list.
  const companyPath = "/api/companies/?limit=20&q=";
  const filterFinder = window.Recon.finder(
    find("#contacts-company-search"), companyFilter, {
      path: companyPath,
      label: window.Recon.companyLabel,
      onPick: () => filtersChanged(),
    }
  );
  const formFinder = window.Recon.finder(
    find("#contact-company"), form.elements.company_id, {
      path: companyPath,
      label: window.Recon.companyLabel,
      onPick: (company) => {
        find("#contact-company").setCustomValidity(
          company ? "" : "Choose a company from the list."
        );
      },
    }
  );

  // The names of the companies on the page, asked for in one request.
  async function nameCompanies(contacts) {
    const missing = [...new Set(contacts.map((c) => c.company_id))]
      .filter((id) => !companies[id]);
    if (!missing.length) return;
    const found = await request("/companies/?ids=" + missing.join(","));
    for (const company of found) companies[company.id] = company;
  }

  function ownerName(id) {
    if (id == null) return "Unassigned";
    return users.find((user) => user.id === id)?.name
      || `User ${id}`;
  }

  function fillOwners(contact) {
    const select = form.elements.owner_id;

    select.replaceChildren(new Option("Unassigned", ""));

    for (const user of users) {
      select.append(
        new Option(`${user.name} (${user.email})`, user.id)
      );
    }

    if (contact?.owner_id != null &&
        !users.some((user) => user.id === contact.owner_id)) {
      select.append(
        new Option(ownerName(contact.owner_id), contact.owner_id)
      );
    }

    select.value = contact?.owner_id ?? "";
  }

  function openDrawer(contact = null) {
    if (saving || loading) return;

    editingId = contact?.id ?? null;
    form.reset();
    fillOwners(contact);

    find("#contact-form-error").textContent = "";

    find("#contact-drawer-title").textContent =
      contact ? "Edit contact" : "New contact";

    find("#contact-save").textContent =
      contact ? "Save changes" : "Create contact";

    formFinder.set(contact ? companies[contact.company_id] : null);
    if (contact) {
      for (const field of ["first_name", "last_name", "email", "job_title"]) {
        form.elements[field].value = contact[field] ?? "";
      }
    }

    drawer.showModal();
  }

  function closeDrawer() {
    if (!saving) drawer.close();
  }

  drawer.addEventListener("cancel", (event) => {
    if (saving) event.preventDefault();
  });

  function actionButton(label, callback, danger = false) {
    const button = document.createElement("button");

    button.type = "button";
    button.textContent = label;
    button.className = danger
      ? "row-action row-action-danger"
      : "row-action";

    button.addEventListener("click", callback);

    return button;
  }

  async function optOut(contact) {
    if (saving || loading) return;

    if (!confirm(`Mark ${contact.full_name} as opted out?`)) {
      return;
    }

    saving = true;

    try {
      await request(`/contacts/${contact.id}/opt-out`, {
        method: "PATCH",
      });

      notify("Contact marked as opted out.");
      await load();
    } catch (error) {
      notify(error.message, true);
    } finally {
      saving = false;
    }
  }

  async function removeContact(contact) {
    if (saving || loading) return;

    if (!confirm(`Permanently delete ${contact.full_name}? Associated pipeline entries and outreach drafts will also be deleted.`)) {
      return;
    }

    saving = true;

    try {
      await request(`/contacts/${contact.id}`, {
        method: "DELETE",
      });

      notify("Contact deleted.");
      await load();
    } catch (error) {
      notify(error.message, true);
    } finally {
      saving = false;
    }
  }

  function createTable() {
    if (table) return;

    if (!window.Tabulator) {
      find("#contacts-message").textContent =
        "The table library could not be loaded.";
      return;
    }

    // Pages come from the server, which has every contact: the browser only
    // holds the rows on screen.
    table = new Tabulator(find("#contacts-table"), {
      index: "id",
      layout: "fitColumns",
      pagination: true,
      paginationMode: "remote",
      paginationSize: 10,
      paginationSizeSelector: [10, 25, 50],
      paginationCounter: (size, rows, page, total) => {
        const first = total ? (page - 1) * size + 1 : 0;
        const last = Math.min(page * size, total);
        const number = (value) => value.toLocaleString("en-US");
        return `Showing ${number(first)}-${number(last)} of ${number(total)} contacts`;
      },
      ajaxURL: "/api/contacts/",
      ajaxRequestFunc: (url, config, params) => loadPage(params),
      placeholder: "No contacts found",
      headerSortClickElement: "icon",
      columnDefaults: { headerSort: false },

      columns: [
        {
          title: "Contact",
          field: "full_name",
          minWidth: 175,
          widthGrow: 2,
          formatter(cell) {
            const contact = cell.getRow().getData();
            const wrapper = document.createElement("div");
            wrapper.className = "contact-identity";

            const avatar = document.createElement("span");
            avatar.className = "contact-avatar";
            avatar.textContent =
              contact.first_name[0] + contact.last_name[0];

            const identity = document.createElement("div");
            const name = document.createElement("strong");
            const role = document.createElement("small");

            name.textContent = contact.full_name;
            role.textContent = contact.job_title;
            identity.append(name, role);

            wrapper.append(avatar, identity);
            return wrapper;
          },
        },
        {
          title: "Company",
          field: "company_name",
          minWidth: 140,
          formatter: "plaintext",
        },
        {
          title: "Email",
          field: "email",
          minWidth: 180,
          widthGrow: 2,
          formatter: "plaintext",
        },
        {
          title: "Owner",
          field: "owner_name",
          minWidth: 130,
          formatter: "plaintext",
        },
        {
          title: "Status",
          field: "contact_status",
          minWidth: 115,
          formatter(cell) {
            const badge = document.createElement("span");
            const value = cell.getValue();

            badge.className = "contact-status "
              + (value === "Reachable" ? "status-reachable"
                : value === "Opted out" ? "status-opted-out"
                : "status-unavailable");

            badge.textContent = value;
            return badge;
          },
        },
        {
          title: "Actions",
          headerSort: false,
          minWidth: 190,
          formatter(cell) {
            const contact = cell.getRow().getData();
            const actions = document.createElement("div");

            actions.className = "contact-actions";

            const opt = actionButton(
              "Opt out", () => optOut(contact)
            );

            opt.disabled = contact.opted_out;

            actions.append(
              actionButton("Edit", () => openDrawer(contact)),
              opt,
              actionButton("Delete", () => removeContact(contact), true)
            );

            return actions;
          },
        },
      ],
    });

    table.on("tableBuilt", load);
  }

  function filterQuery() {
    const query = new URLSearchParams();
    const text = search.value.trim();
    if (text) query.set("q", text);
    if (companyFilter.value) query.set("company_id", companyFilter.value);
    if (statusFilter.value) query.set("status", statusFilter.value);
    return query;
  }

  async function fetchContacts(query) {
    const response = await fetch("/api/contacts/?" + query);
    if (!response.ok) throw new Error(`${response.status}: contacts`);
    const total = Number(response.headers.get("X-Total-Count"));
    const contacts = await response.json();
    await nameCompanies(contacts);
    const rows = contacts.map((contact) => ({
      ...contact,
      full_name: `${contact.first_name} ${contact.last_name}`,
      company_name: companyName(contact.company_id),
      owner_name: ownerName(contact.owner_id),
      contact_status: contactStatus(contact),
    }));
    return { total, rows };
  }

  async function loadPage({ page, size }) {
    const query = filterQuery();
    query.set("skip", String((page - 1) * size));
    query.set("limit", String(size));
    const { total, rows } = await fetchContacts(query);
    return {
      last_page: Math.max(1, Math.ceil(total / size)),
      last_row: total,
      data: rows,
    };
  }

  async function filtersChanged() {
    if (!table) return;
    await table.setData();
    try {
      await loadStats();
    } catch (error) {
      notify(error.message, true);
    }
  }

  async function loadStats() {
    const requestId = ++statsRequest;

    const query = companyFilter.value
      ? `?company_id=${companyFilter.value}`
      : "";

    const stats = await request("/contacts/stats" + query);

    if (requestId !== statsRequest) return;

    find("#contacts-total").textContent = stats.total_contacts.toLocaleString("en-US");
    find("#contacts-reachable").textContent = stats.reachable_contacts.toLocaleString("en-US");
    find("#contacts-rate").textContent =
      `${stats.reachability_percentage.toFixed(2)}%`;
  }

  async function load() {
    if (loading || !table) return;

    loading = true;
    root.setAttribute("aria-busy", "true");
    find("#contacts-refresh").disabled = true;
    find("#contacts-export").disabled = true;
    find("#contacts-message").textContent = "Loading contacts...";

    try {
      users = await request("/users/");
      await table.setData();
      await loadStats();

      find("#contacts-message").textContent = "";
    } catch (error) {
      find("#contacts-message").textContent = error.message;
      notify(error.message, true);
    } finally {
      loading = false;
      root.setAttribute("aria-busy", "false");
      find("#contacts-refresh").disabled = false;
      find("#contacts-export").disabled = false;
    }
  }

  form.addEventListener("submit", async (event) => {
    event.preventDefault();

    if (saving) return;

    saving = true;
    const saveButton = find("#contact-save");
    saveButton.disabled = true;

    const data = Object.fromEntries(new FormData(form));
    data.company_id = Number(data.company_id);
    if (!data.company_id) {
      find("#contact-form-error").textContent = "Choose a company from the list.";
      saving = false;
      saveButton.disabled = false;
      return;
    }
    data.owner_id = data.owner_id === "" ? null : Number(data.owner_id);
    data.email = data.email.trim() || null;

    try {
      const creating = editingId === null;

      await request(
        creating ? "/contacts/" : `/contacts/${editingId}`,
        {
          method: creating ? "POST" : "PUT",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify(data),
        }
      );

      drawer.close();

      notify(creating ? "Contact created." : "Contact updated.");

      await load();
    } catch (error) {
      find("#contact-form-error").textContent = error.message;
    } finally {
      saving = false;
      saveButton.disabled = false;
    }
  });

  // Export filtered records and prevent spreadsheet formula injection.
  // Up to EXPORT_LIMIT rows, asked for in pages of 1,000.
  const EXPORT_LIMIT = 5000;
  async function exportCSV() {
    if (!table || loading) return;

    const rows = [];
    let total = 0;
    try {
      while (rows.length < EXPORT_LIMIT) {
        const query = filterQuery();
        query.set("skip", String(rows.length));
        query.set("limit", "1000");
        const page = await fetchContacts(query);
        total = page.total;
        rows.push(...page.rows);
        if (!page.rows.length || rows.length >= total) break;
      }
    } catch (error) {
      notify(error.message, true);
      return;
    }

    const columns = [
      ["Name", "full_name"],
      ["Company", "company_name"],
      ["Email", "email"],
      ["Job title", "job_title"],
      ["Owner", "owner_name"],
      ["Status", "contact_status"],
    ];

    function csvCell(value) {
      let text = String(value ?? "");

      if (/^[\s]*[=+\-@]|^[\t\r\n]/.test(text)) {
        text = "'" + text;
      }

      return '"' + text.replaceAll('"', '""') + '"';
    }

    const lines = [
      columns.map(([label]) => csvCell(label)).join(","),
      ...rows.map((row) =>
        columns.map(([, field]) => csvCell(row[field])).join(",")
      ),
    ];

    const blob = new Blob(
      ["\uFEFF", lines.join("\r\n")],
      { type: "text/csv;charset=utf-8" }
    );

    const url = URL.createObjectURL(blob);
    const link = document.createElement("a");

    link.href = url;
    link.download = "recon-contacts.csv";
    document.body.append(link);
    link.click();
    link.remove();

    setTimeout(() => URL.revokeObjectURL(url), 1000);

    notify(total > rows.length
      ? `Exported the first ${rows.length.toLocaleString("en-US")} of ` +
        `${total.toLocaleString("en-US")} contacts. Add filters to export the rest.`
      : "Contacts exported.");
  }

  find("#contacts-add").addEventListener("click", () => openDrawer());
  find("#contact-close").addEventListener("click", closeDrawer);
  find("#contact-cancel").addEventListener("click", closeDrawer);
  find("#contacts-refresh").addEventListener("click", load);
  find("#contacts-export").addEventListener("click", exportCSV);

  search.addEventListener("input", () => {
    clearTimeout(searchTimer);
    searchTimer = setTimeout(filtersChanged, 250);
  });
  statusFilter.addEventListener("change", filtersChanged);

  find("#contacts-clear").addEventListener("click", () => {
    search.value = "";
    statusFilter.value = "";
    filterFinder.set(null);
    filtersChanged();
  });

  window.addEventListener("recon:navigate", (event) => {
    if (event.detail.page !== "contacts") return;

    if (!table) {
      createTable();
    } else {
      table.redraw(true);
      load();
    }
  });

  if (!root.hidden) createTable();
})();
