(function () {
  const root = document.getElementById("pipeline");
  if (!root) {
    return;
  }

  const API = "/api/pipeline";
  const STAGES = ["new", "contacted", "replied", "meeting"];
  const LABELS = {
    new: "New",
    contacted: "Contacted",
    replied: "Replied",
    meeting: "Meeting",
  };

  const MAX_CARDS = 25; // Per column: a campaign can start hundreds of deals.

  const money = new Intl.NumberFormat("en-US", {
    style: "currency",
    currency: "EUR",
  });

  // Data loaded from the API. Contact and company names are looked up by id.
  let entries = [];
  let shownMetrics = "";
  let contacts = {};
  let companies = {};

  function el(tag, text, className) {
    const element = document.createElement(tag);
    if (text !== undefined) {
      element.textContent = text;
    }
    if (className) {
      element.className = className;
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
      response = await fetch(path, options);
    } catch {
      throw new Error("Cannot reach the API");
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

  function sendJson(method, body) {
    return {
      method,
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body),
    };
  }

  // Page layout: metrics, a form to add a deal, the board and a message line.
  const title = el("h2", "Pipeline");
  const intro = el(
    "p",
    "Each card is a deal with a contact. Drag a card to another column, " +
      "or use its arrows, to change its stage. Every change is saved " +
      "in the deal's history."
  );
  const kpis = el("div", undefined, "stats-grid");
  const funnel = window.ReconFunnel.create();
  const form = el("form");
  const message = el("p", undefined, "error pipeline-message");
  const board = el("div", undefined, "pipeline-board");

  // Contacts are found as you type: there can be too many for a list.
  const contactLabel = el("label", "Contact");
  const contactSearch = el("input");
  contactSearch.type = "search";
  contactSearch.required = true;
  contactSearch.placeholder = "Type a name";
  const contactId = el("input");
  contactId.type = "hidden";
  contactId.name = "contact_id";
  contactLabel.append(contactSearch, contactId);

  const stageLabel = el("label", "Stage");
  const stageSelect = el("select");
  stageSelect.name = "stage";
  for (const stage of STAGES) {
    const option = el("option", LABELS[stage]);
    option.value = stage;
    stageSelect.append(option);
  }
  stageLabel.append(stageSelect);

  const valueLabel = el("label", "Deal value");
  const valueInput = el("input");
  valueInput.name = "deal_value";
  valueInput.type = "number";
  valueInput.min = "0";
  valueInput.step = "0.01";
  valueInput.placeholder = "2500.00";
  valueInput.required = true;
  valueLabel.append(valueInput);

  const add = el("button", "Add deal");
  add.type = "submit";
  form.append(contactLabel, stageLabel, valueLabel, add);

  root.replaceChildren(title, intro, kpis, funnel.element, form, message, board);

  function showError(text) {
    message.textContent = text;
  }

  function contactName(entry) {
    const contact = contacts[entry.contact_id];
    if (!contact) {
      return "Contact #" + entry.contact_id;
    }
    return contact.first_name + " " + contact.last_name;
  }

  function contactDetail(entry) {
    const contact = contacts[entry.contact_id];
    if (!contact) {
      return "";
    }
    const company = companies[contact.company_id];
    return contact.job_title + (company ? " at " + company.name : "");
  }

  function renderMetrics(metrics) {
    const cards = [
      ["Deals", String(metrics.total_deals)],
      ["Pipeline value", money.format(Number(metrics.pipeline_value))],
      ["Expected revenue", money.format(Number(metrics.expected_revenue))],
    ];
    kpis.replaceChildren(
      ...cards.map(([label, value]) => {
        const card = el("p", label);
        card.append(el("strong", value));
        return card;
      })
    );

    funnel.update(metrics.reached);
  }

  const contactFinder = window.Recon.finder(contactSearch, contactId, {
    path: "/api/contacts/?limit=20&q=",
    label: window.Recon.contactLabel,
    onPick: (contact) => {
      contactSearch.setCustomValidity(
        contact ? "" : "Choose a contact from the list."
      );
    },
  });

  // Asks for the people of the deals, and their companies, by id: only the
  // ones on the board, in groups the server accepts.
  async function fetchByIds(path, ids, into) {
    const missing = [...new Set(ids)].filter((id) => !into[id]);
    for (let start = 0; start < missing.length; start += 200) {
      const group = missing.slice(start, start + 200).join(",");
      for (const item of await request(path + group)) into[item.id] = item;
    }
  }

  async function nameDeals() {
    await fetchByIds("/api/contacts/?ids=", entries.map((e) => e.contact_id), contacts);
    const companyIds = entries
      .map((entry) => contacts[entry.contact_id]?.company_id)
      .filter(Boolean);
    await fetchByIds("/api/companies/?ids=", companyIds, companies);
  }

  async function moveEntry(entry, stage) {
    if (stage === entry.stage) {
      return;
    }
    try {
      await request(API + "/" + entry.id, sendJson("PATCH", { stage }));
      showError("");
      await loadDeals();
    } catch (problem) {
      showError(problem.message);
    }
  }

  async function removeEntry(entry) {
    if (!window.confirm("Delete the deal with " + contactName(entry) + "?")) {
      return;
    }
    try {
      await request(API + "/" + entry.id, { method: "DELETE" });
      showError("");
      await loadDeals();
    } catch (problem) {
      showError(problem.message);
    }
  }

  // The API sends times in UTC; show them in the viewer's own time zone.
  function localTime(value) {
    const hasZone = /(Z|[+-]\d\d:\d\d)$/.test(value);
    return new Date(hasZone ? value : value + "Z").toLocaleString();
  }

  async function toggleHistory(entry, list, button) {
    if (!list.hidden) {
      list.hidden = true;
      button.textContent = "History";
      return;
    }
    try {
      const changes = await request(API + "/" + entry.id + "/history");
      list.replaceChildren(
        ...changes.map((change) => {
          const from = change.from_stage ? LABELS[change.from_stage] : "Created";
          return el(
            "li",
            from + " → " + LABELS[change.to_stage] +
              " · " + localTime(change.changed_at)
          );
        })
      );
      list.hidden = false;
      button.textContent = "Hide history";
    } catch (problem) {
      showError(problem.message);
    }
  }

  function renderCard(entry) {
    const card = el("article", undefined, "pipeline-card");
    card.draggable = true;
    card.addEventListener("dragstart", (event) => {
      event.dataTransfer.setData("text/plain", String(entry.id));
      card.classList.add("dragging");
    });
    card.addEventListener("dragend", () => card.classList.remove("dragging"));

    const name = el("strong", contactName(entry));
    const detail = el("span", contactDetail(entry), "pipeline-card-detail");
    const value = el(
      "span",
      money.format(Number(entry.deal_value)),
      "pipeline-value"
    );

    // Buttons do the same as dragging, for keyboard and touch users.
    const index = STAGES.indexOf(entry.stage);
    const back = el("button", "←");
    back.type = "button";
    back.title = "Move back";
    back.setAttribute("aria-label", "Move back");
    back.disabled = index === 0;
    back.addEventListener("click", () => moveEntry(entry, STAGES[index - 1]));

    const forward = el("button", "→");
    forward.type = "button";
    forward.title = "Move forward";
    forward.setAttribute("aria-label", "Move forward");
    forward.disabled = index === STAGES.length - 1;
    forward.addEventListener("click", () =>
      moveEntry(entry, STAGES[index + 1])
    );

    const historyList = el("ol", undefined, "pipeline-history");
    historyList.hidden = true;
    const history = el("button", "History");
    history.type = "button";
    history.addEventListener("click", () =>
      toggleHistory(entry, historyList, history)
    );

    const remove = el("button", "Delete");
    remove.type = "button";
    remove.addEventListener("click", () => removeEntry(entry));

    const actions = el("div", undefined, "pipeline-actions");
    actions.append(back, forward, history, remove);

    card.append(name, detail, value, actions, historyList);
    return card;
  }

  function renderBoard() {
    const columns = STAGES.map((stage) => {
      const deals = entries.filter((entry) => entry.stage === stage);
      const total = deals.reduce(
        (sum, entry) => sum + Number(entry.deal_value),
        0
      );

      const column = el("section", undefined, "pipeline-column");
      column.setAttribute("aria-label", LABELS[stage]);

      const heading = el("header", undefined, "pipeline-column-heading");
      heading.append(
        el("h3", LABELS[stage] + " (" + deals.length + ")"),
        el("span", money.format(total))
      );

      const cards = el("div", undefined, "pipeline-cards");
      if (deals.length === 0) {
        cards.append(el("p", "No deals", "empty-state"));
      }
      cards.append(...deals.slice(0, MAX_CARDS).map(renderCard));
      if (deals.length > MAX_CARDS) {
        const more = deals.length - MAX_CARDS;
        cards.append(el("p", "And " + more + " more", "empty-state"));
      }

      column.addEventListener("dragover", (event) => {
        event.preventDefault();
        column.classList.add("drop-target");
      });
      column.addEventListener("dragleave", () =>
        column.classList.remove("drop-target")
      );
      column.addEventListener("drop", (event) => {
        event.preventDefault();
        column.classList.remove("drop-target");
        const id = Number(event.dataTransfer.getData("text/plain"));
        const entry = entries.find((item) => item.id === id);
        if (entry) {
          moveEntry(entry, stage);
        }
      });

      column.append(heading, cards);
      return column;
    });
    board.replaceChildren(...columns);
  }

  async function loadDeals() {
    const [entryList, metrics] = await Promise.all([
      request(API + "/"),
      request(API + "/metrics"),
    ]);
    entries = entryList;
    await nameDeals();
    shownMetrics = JSON.stringify(metrics);
    renderMetrics(metrics);
    renderBoard();
  }

  async function load() {
    try {
      await loadDeals();
    } catch (problem) {
      showError(problem.message);
    }
  }

  // Shows the changes made elsewhere, without interrupting somebody who is
  // dragging a card or reading a history.
  async function refresh() {
    const busy = ".dragging, .pipeline-history:not([hidden])";
    if (board.querySelector(busy)) return;
    try {
      const metrics = await request(API + "/metrics");
      if (JSON.stringify(metrics) !== shownMetrics) await loadDeals();
    } catch (problem) {
      showError(problem.message);
    }
  }

  form.addEventListener("submit", async (event) => {
    event.preventDefault();
    const values = Object.fromEntries(new FormData(form));
    values.contact_id = Number(values.contact_id);
    if (!values.contact_id) {
      showError("Choose a contact from the list.");
      return;
    }
    try {
      await request(API + "/", sendJson("POST", values));
      form.reset();
      contactFinder.set(null);
      showError("");
      await loadDeals();
    } catch (problem) {
      showError(problem.message);
    }
  });

  // Reload when the user opens the page, so changes made elsewhere show up.
  window.addEventListener("recon:navigate", (event) => {
    if (event.detail.page === "pipeline") {
      load();
    }
  });

  window.ReconFunnel.keepFresh(root, refresh);
  if (!root.hidden) load();
})();
