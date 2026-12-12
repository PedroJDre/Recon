(function () {
  const root = document.getElementById("outreach");
  if (!root) {
    return;
  }

  const API = "/api/outreach";
  let editingTemplateId = null;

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

  async function requestUrl(url, options) {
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

  const title = el("h2", "Outreach");
  const intro = el(
    "p",
    "Manage reusable outreach templates, view outreach metrics, and generate personalised drafts."
  );
  const errorBox = el("p");
  errorBox.style.color = "crimson";

  function showError(message) {
    errorBox.textContent = message;
  }

  // Stats section
  const statsHeading = el("h3", "Outreach statistics");
  const statsSummary = el("p", "Loading statistics...");
  const statsTable = el("table");
  const companyStatsHeading = el("h3", "Drafts by company");
  const companyStatsTable = el("table");

  // Template CRUD section
  const templatesHeading = el("h3", "Email templates");
  const templateHint = el(
    "p",
    "Allowed placeholders: {first_name}, {last_name}, {job_title}, {company_name}, {sender_name}"
  );
  const templateForm = el("form");
  const nameInput = el("input");
  nameInput.name = "name";
  nameInput.placeholder = "Template name (e.g. First contact)";
  nameInput.required = true;

  const subjectInput = el("input");
  subjectInput.name = "subject";
  subjectInput.placeholder = "Subject (e.g. Quick idea for {company_name})";
  subjectInput.required = true;

  const bodyInput = el("textarea");
  bodyInput.name = "body";
  bodyInput.rows = 4;
  bodyInput.placeholder = "Body (e.g. Hi {first_name}, ...)";
  bodyInput.required = true;

  const saveTemplateBtn = el("button", "Add template");
  saveTemplateBtn.type = "submit";
  const cancelTemplateBtn = el("button", "Cancel");
  cancelTemplateBtn.type = "button";
  cancelTemplateBtn.hidden = true;

  templateForm.append(
    nameInput,
    subjectInput,
    bodyInput,
    saveTemplateBtn,
    cancelTemplateBtn
  );
  const templatesTable = el("table");

  // Drafts section
  const draftsHeading = el("h3", "Generate personalised draft");
  const draftForm = el("form");
  const draftTemplateSelect = el("select");
  draftTemplateSelect.name = "template_id";
  draftTemplateSelect.required = true;

  const draftContactSelect = el("select");
  draftContactSelect.name = "contact_id";
  draftContactSelect.required = true;

  const senderInput = el("input");
  senderInput.name = "sender_name";
  senderInput.placeholder = "Sender name (e.g. Lucrezia)";
  senderInput.required = true;

  const generateBtn = el("button", "Generate draft");
  generateBtn.type = "submit";
  draftForm.append(
    draftTemplateSelect,
    draftContactSelect,
    senderInput,
    generateBtn
  );

  const draftsListHeading = el("h3", "Generated drafts");
  const draftsTable = el("table");
  const draftFilters = el("div");
  draftFilters.className = "filters";

  const contactFilter = el("select");
  contactFilter.setAttribute("aria-label", "Filter by contact");

  const companyFilter = el("select");
  companyFilter.setAttribute("aria-label", "Filter by company");

  draftFilters.append(contactFilter, companyFilter);

  function draftsUrl() {
    const params = new URLSearchParams();

    if (contactFilter.value) {
      params.set("contact_id", contactFilter.value);
    }

    if (companyFilter.value) {
      params.set("company_id", companyFilter.value);
    }

    const query = params.toString();
    return API + "/drafts" + (query ? "?" + query : "");
  }

  function fillFilter(select, items, label, name) {
    const selected = select.value;

    select.replaceChildren(new Option(label, ""));

    for (const item of items) {
      select.append(new Option(name(item), item.id));
    }

    select.value = selected;
    if (select.selectedIndex === -1) select.value = "";
  }

  root.replaceChildren(
    title,
    intro,
    errorBox,
    statsHeading,
    statsSummary,
    statsTable,
    companyStatsHeading,
    companyStatsTable,
    templatesHeading,
    templateHint,
    templateForm,
    templatesTable,
    draftsHeading,
    draftForm,
    draftsListHeading,
    draftFilters,
    draftsTable
  );

  function resetTemplateForm() {
    editingTemplateId = null;
    templateForm.reset();
    saveTemplateBtn.textContent = "Add template";
    cancelTemplateBtn.hidden = true;
  }

  function startEditingTemplate(tpl) {
    editingTemplateId = tpl.id;
    nameInput.value = tpl.name;
    subjectInput.value = tpl.subject;
    bodyInput.value = tpl.body;
    saveTemplateBtn.textContent = "Save changes";
    cancelTemplateBtn.hidden = false;
    showError("");
  }

  async function removeTemplate(tpl) {
    if (!window.confirm("Delete template '" + tpl.name + "'?")) {
      return;
    }
    try {
      await requestUrl(API + "/" + tpl.id, { method: "DELETE" });
      if (editingTemplateId === tpl.id) {
        resetTemplateForm();
      }
      showError("");
      await loadAll();
    } catch (problem) {
      showError(problem.message);
    }
  }

  function renderStats(stats) {
    statsSummary.textContent =
      "Templates: " +
      stats.total_templates +
      " | Drafts: " +
      stats.total_drafts +
      " | Contacts with drafts: " +
      stats.unique_contacts_reached +
      " | Coverage: " +
      stats.coverage_percentage.toFixed(2) + "% (" +
      stats.contacts_with_drafts + "/" +
      stats.eligible_contacts + " reachable contacts)";

    const head = el("tr");
    for (const label of ["Template", "Drafts generated"]) {
      head.append(el("th", label));
    }
    const rows = stats.drafts_by_template.map((item) => {
      const row = el("tr");
      row.append(el("td", item.template_name), el("td", String(item.draft_count)));
      return row;
    });
    statsTable.replaceChildren(head, ...rows);

    const companyHead = el("tr");
    companyHead.append(
      el("th", "Company"), el("th", "Drafts generated")
    );

    const companyRows = stats.drafts_by_company.filter((item) => item.draft_count).map((item) => {
      const row = el("tr");
      row.append(
        el("td", item.company_name),
        el("td", String(item.draft_count))
      );
      return row;
    });

    companyStatsTable.replaceChildren(companyHead, ...companyRows);
  }

  function renderTemplates(templates) {
    const head = el("tr");
    for (const label of ["ID", "Name", "Subject", "Body", "Actions"]) {
      head.append(el("th", label));
    }
    const rows = templates.map((tpl) => {
      const row = el("tr");
      row.append(
        el("td", String(tpl.id)),
        el("td", tpl.name),
        el("td", tpl.subject),
        el("td", tpl.body)
      );
      const actions = el("td");
      const editBtn = el("button", "Edit");
      editBtn.type = "button";
      editBtn.addEventListener("click", () => startEditingTemplate(tpl));
      const delBtn = el("button", "Delete");
      delBtn.type = "button";
      delBtn.addEventListener("click", () => removeTemplate(tpl));
      actions.append(editBtn, delBtn);
      row.append(actions);
      return row;
    });
    templatesTable.replaceChildren(head, ...rows);

    draftTemplateSelect.replaceChildren();
    if (templates.length === 0) {
      const opt = el("option", "No templates available");
      opt.value = "";
      draftTemplateSelect.append(opt);
    } else {
      for (const tpl of templates) {
        const opt = el("option", tpl.name + " (#" + tpl.id + ")");
        opt.value = String(tpl.id);
        draftTemplateSelect.append(opt);
      }
    }
  }

  function renderContactsDropdown(contacts) {
    draftContactSelect.replaceChildren();
    if (!Array.isArray(contacts) || contacts.length === 0) {
      const opt = el("option", "No contacts available");
      opt.value = "";
      draftContactSelect.append(opt);
      return;
    }
    for (const c of contacts) {
      const fullName = [c.first_name, c.last_name].filter(Boolean).join(" ");
      const statusTag = c.opted_out ? " [OPTED OUT]" : "";
      const opt = el(
        "option",
        (fullName || c.email || "Contact") + " (#" + c.id + ")" + statusTag
      );
      opt.value = String(c.id);
      draftContactSelect.append(opt);
    }
  }

  function renderDrafts(drafts) {
    const head = el("tr");
    for (const label of ["ID", "Template ID", "Contact ID", "Sender", "Subject", "Body"]) {
      head.append(el("th", label));
    }
    const rows = drafts.map((d) => {
      const row = el("tr");
      row.append(
        el("td", String(d.id)),
        el("td", String(d.template_id)),
        el("td", String(d.contact_id)),
        el("td", d.sender_name),
        el("td", d.subject),
        el("td", d.body)
      );
      return row;
    });
    draftsTable.replaceChildren(head, ...rows);
  }

  templateForm.addEventListener("submit", async (event) => {
    event.preventDefault();
    const payload = {
      name: nameInput.value,
      subject: subjectInput.value,
      body: bodyInput.value,
    };
    try {
      if (editingTemplateId !== null) {
        await requestUrl(API + "/" + editingTemplateId, {
          method: "PATCH",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify(payload),
        });
      } else {
        await requestUrl(API + "/", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify(payload),
        });
      }
      resetTemplateForm();
      showError("");
      await loadAll();
    } catch (problem) {
      showError(problem.message);
    }
  });

  cancelTemplateBtn.addEventListener("click", () => {
    resetTemplateForm();
    showError("");
  });

  draftForm.addEventListener("submit", async (event) => {
    event.preventDefault();
    const templateId = Number(draftTemplateSelect.value);
    const contactId = Number(draftContactSelect.value);
    if (!templateId || !contactId) {
      showError("Select both a template and a contact first.");
      return;
    }
    try {
      await requestUrl(API + "/drafts", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          template_id: templateId,
          contact_id: contactId,
          sender_name: senderInput.value,
        }),
      });
      senderInput.value = "";
      showError("");
      await loadAll();
    } catch (problem) {
      showError(problem.message);
    }
  });

  async function loadAll() {
    try {
      const [stats, templates, drafts, contacts, companies] = await Promise.all([
        requestUrl(API + "/stats"),
        requestUrl(API + "/"),
        requestUrl(draftsUrl()),
        requestUrl("/api/contacts/"),
        requestUrl("/api/companies/"),
      ]);
      renderStats(stats);
      renderTemplates(templates);
      renderDrafts(drafts);
      renderContactsDropdown(contacts);

      fillFilter(
        contactFilter, contacts, "All contacts",
        (contact) => contact.first_name + " " + contact.last_name
      );

      fillFilter(
        companyFilter, companies, "All companies",
        (company) => company.name
      );
    } catch (problem) {
      showError(problem.message);
    }
  }

  contactFilter.addEventListener("change", loadAll);
  companyFilter.addEventListener("change", loadAll);

  window.addEventListener("hashchange", () => {
    if (window.location.hash === "#outreach") {
      loadAll();
    }
  });

  loadAll();
})();
