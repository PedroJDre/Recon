
(function () {
  const root = document.getElementById("contacts");
  if (!root) return;

  const icon = window.Recon.icon;

  let table = null;
  let companies = [];
  let users = [];
  let editingId = null;
  let loading = false;
  let saving = false;
  let statsRequest = 0;
  let toastTimer;

  root.innerHTML = `
    <div class="contacts-heading">
      <div>
        <span class="eyebrow">RELATIONSHIP MANAGEMENT</span>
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
          <span class="kpi-icon">${icon("contacts")}</span>
        </div>
        <strong id="contacts-total">—</strong>
        <small>People in your network</small>
      </div>

      <div class="kpi-card">
        <div class="kpi-heading">
          Reachable contacts
          <span class="kpi-icon">${icon("outreach")}</span>
        </div>
        <strong id="contacts-reachable">—</strong>
        <small>Available for outreach</small>
      </div>

      <div class="kpi-card">
        <div class="kpi-heading">
          Reachability
          <span class="kpi-icon">${icon("enrichment")}</span>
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

        <select id="contacts-company-filter"
          aria-label="Filter by company">
          <option value="">All companies</option>
        </select>

        <select id="contacts-status-filter"
          aria-label="Filter by status">
          <option value="">All statuses</option>
          <option value="Reachable">Reachable</option>
          <option value="No email">No email</option>
          <option value="Opted out">Opted out</option>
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
          <span class="eyebrow">CONTACT DETAILS</span>
          <h2 id="contact-drawer-title">New contact</h2>
        </div>
        <button id="contact-close" type="button"
          aria-label="Close panel">✕</button>
      </div>

      <form id="contact-form">
        <div class="drawer-fields">

          <label>Company
            <select name="company_id" required></select>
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
    return companies.find((company) => company.id === id)?.name
      || `Company ${id}`;
  }

  function fillCompanies() {
    const selected = companyFilter.value;

    companyFilter.replaceChildren(new Option("All companies", ""));

    form.elements.company_id.replaceChildren(
      new Option("Select company", "")
    );

    for (const company of companies) {
      companyFilter.append(new Option(company.name, company.id));
      form.elements.company_id.append(
        new Option(company.name, company.id)
      );
    }

    companyFilter.value = selected;

    if (companyFilter.selectedIndex === -1) {
      companyFilter.value = "";
    }

    find("#contacts-add").disabled = companies.length === 0;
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

    if (contact) {
      for (const field of [
        "company_id", "first_name", "last_name", "email", "job_title"
      ]) {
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

    table = new Tabulator(find("#contacts-table"), {
      data: [],
      index: "id",
      layout: "fitColumns",
      pagination: true,
      paginationMode: "local",
      paginationSize: 10,
      paginationSizeSelector: [10, 25, 50],
      paginationCounter: "rows",
      placeholder: "No contacts found",
      initialSort: [{ column: "full_name", dir: "asc" }],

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

  function applyFilters() {
    if (!table || loading) return;

    const query = search.value.trim().toLowerCase();
    const company = companyFilter.value;
    const status = statusFilter.value;

    table.setFilter((row) => {
      const text = [
        row.full_name,
        row.company_name,
        row.email,
        row.job_title,
        row.owner_name,
      ].join(" ").toLowerCase();

      return text.includes(query)
        && (!company || String(row.company_id) === company)
        && (!status || row.contact_status === status);
    });
  }

  async function loadStats() {
    const requestId = ++statsRequest;

    const query = companyFilter.value
      ? `?company_id=${companyFilter.value}`
      : "";

    const stats = await request("/contacts/stats" + query);

    if (requestId !== statsRequest) return;

    find("#contacts-total").textContent = stats.total_contacts;
    find("#contacts-reachable").textContent = stats.reachable_contacts;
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
      const [contacts, companyData, userData] = await Promise.all([
        request("/contacts/"),
        request("/companies/"),
        request("/users/"),
      ]);

      companies = companyData;
      users = userData;
      fillCompanies();

      await table.setData(contacts.map((contact) => ({
        ...contact,
        full_name: `${contact.first_name} ${contact.last_name}`,
        company_name: companyName(contact.company_id),
        owner_name: ownerName(contact.owner_id),
        contact_status: contactStatus(contact),
      })));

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
      applyFilters();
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
  function exportCSV() {
    if (!table || loading) return;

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
      ...table.getData("active").map((row) =>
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

    notify("Contacts exported.");
  }

  find("#contacts-add").addEventListener("click", () => openDrawer());
  find("#contact-close").addEventListener("click", closeDrawer);
  find("#contact-cancel").addEventListener("click", closeDrawer);
  find("#contacts-refresh").addEventListener("click", load);
  find("#contacts-export").addEventListener("click", exportCSV);

  search.addEventListener("input", applyFilters);
  statusFilter.addEventListener("change", applyFilters);

  companyFilter.addEventListener("change", async () => {
    applyFilters();

    try {
      await loadStats();
    } catch (error) {
      notify(error.message, true);
    }
  });

  find("#contacts-clear").addEventListener("click", async () => {
    search.value = "";
    companyFilter.value = "";
    statusFilter.value = "";

    applyFilters();

    try {
      await loadStats();
    } catch (error) {
      notify(error.message, true);
    }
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
