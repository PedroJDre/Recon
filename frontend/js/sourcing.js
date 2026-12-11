(function () {
  const root = document.getElementById("sourcing");
  if (!root) {
    return;
  }

  const API = "/api/sourcing";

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

  const title = el("h2", "Sourcing");
  const intro = el(
    "p",
    "Data sources bring companies and contacts into Recon. " +
      "Sync a source to import its data; duplicates are skipped."
  );
  const stats = el("p");
  const form = el("form");
  const error = el("p");
  error.style.color = "crimson";
  const sourcesTable = el("table");
  const runsTitle = el("h3", "Sync history");
  runsTitle.style.marginTop = "24px";
  const runsTable = el("table");

  const name = el("input");
  name.name = "name";
  name.placeholder = "Name (for example Mock data)";
  name.required = true;
  const kind = el("select");
  kind.name = "kind";
  kind.append(el("option", "mock"));
  const add = el("button", "Add source");
  add.type = "submit";
  form.append(name, kind, add);

  root.replaceChildren(
    title, intro, stats, form, error, sourcesTable, runsTitle, runsTable
  );

  function showError(message) {
    error.textContent = message;
  }

  function renderStats(data) {
    stats.textContent =
      data.total_runs + " syncs, " +
      data.success_rate + "% successful, " +
      data.average_records_per_run + " records per sync on average";
  }

  async function syncSource(source) {
    try {
      const run = await request("/" + source.id + "/sync", { method: "POST" });
      showError("");
      await load();
      if (run.status === "failed") {
        showError("The sync of " + source.name + " failed.");
      }
    } catch (problem) {
      showError(problem.message);
    }
  }

  async function toggleSource(source) {
    try {
      await request("/" + source.id, {
        method: "PUT",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ ...source, is_active: !source.is_active }),
      });
      showError("");
      await load();
    } catch (problem) {
      showError(problem.message);
    }
  }

  async function removeSource(source) {
    if (!window.confirm("Delete " + source.name + " and its sync history?")) {
      return;
    }
    try {
      await request("/" + source.id, { method: "DELETE" });
      showError("");
      await load();
    } catch (problem) {
      showError(problem.message);
    }
  }

  function renderSources(sources) {
    const head = el("tr");
    for (const label of ["Name", "Kind", "Active", ""]) {
      head.append(el("th", label));
    }
    const rows = sources.map((source) => {
      const row = el("tr");
      row.append(
        el("td", source.name),
        el("td", source.kind),
        el("td", source.is_active ? "Yes" : "No")
      );
      const sync = el("button", "Sync now");
      sync.disabled = !source.is_active;
      sync.addEventListener("click", () => syncSource(source));
      const toggle = el("button", source.is_active ? "Pause" : "Activate");
      toggle.addEventListener("click", () => toggleSource(source));
      const remove = el("button", "Delete");
      remove.addEventListener("click", () => removeSource(source));
      const actions = el("td");
      actions.append(sync, toggle, remove);
      row.append(actions);
      return row;
    });
    sourcesTable.replaceChildren(head, ...rows);
  }

  // The API sends times in UTC; show them in the viewer's own time zone.
  function localTime(value) {
    const hasZone = /(Z|[+-]\d\d:\d\d)$/.test(value);
    return new Date(hasZone ? value : value + "Z").toLocaleString();
  }

  function renderRuns(runs, sources) {
    const names = Object.fromEntries(sources.map((s) => [s.id, s.name]));
    const head = el("tr");
    for (const label of [
      "When", "Source", "Status", "Companies added",
      "Contacts added", "Duplicates skipped",
    ]) {
      head.append(el("th", label));
    }
    const rows = runs.map((run) => {
      const row = el("tr");
      row.append(
        el("td", localTime(run.started_at)),
        el("td", names[run.source_id] || "#" + run.source_id),
        el("td", run.status),
        el("td", String(run.companies_added)),
        el("td", String(run.contacts_added)),
        el("td", String(run.duplicates_skipped))
      );
      return row;
    });
    runsTable.replaceChildren(head, ...rows);
  }

  async function load() {
    try {
      const sources = await request("/");
      const runs = await request("/runs");
      renderSources(sources);
      renderRuns(runs, sources);
      renderStats(await request("/stats"));
    } catch (problem) {
      showError(problem.message);
    }
  }

  form.addEventListener("submit", async (event) => {
    event.preventDefault();
    const values = Object.fromEntries(new FormData(form));
    try {
      await request("/", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(values),
      });
      form.reset();
      showError("");
      await load();
    } catch (problem) {
      showError(problem.message);
    }
  });

  load();
})();
