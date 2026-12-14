
(function () {
  const root = document.getElementById("dashboard");
  if (!root) return;

  const icon = window.Recon.icon;
  const numberFormat = new Intl.NumberFormat("en-GB");
  const currencyFormat = new Intl.NumberFormat("en-IE", {
    style: "currency",
    currency: "EUR",
    maximumFractionDigits: 0,
  });

  let loading = false;

  root.innerHTML = `
    <div class="dashboard-heading">
      <div>
        <h2>Business overview</h2>
        <p>Monitor your market, contacts and commercial opportunities.</p>
      </div>
      <button id="dashboard-refresh" class="secondary-button">
        ${icon("refresh")} Refresh data
      </button>
    </div>

    <p id="dashboard-message" role="status"></p>

    <div class="stats-grid dashboard-kpis">
      ${kpi("companies", "Total companies", "Market coverage")}
      ${kpi("reachable", "Reachable contacts", "Contact availability")}
      ${kpi("pipeline", "Pipeline value", "Total deal value")}
      ${kpi("expected", "Expected revenue", "Probability-weighted")}
    </div>

    <div class="dashboard-grid overview-grid">
      <article class="dashboard-panel funnel-panel">
        <div class="panel-heading">
          <div>
            <h3>Sales funnel</h3>
            <p>Deals that reached each stage. Updates by itself.</p>
          </div>
          <a href="#pipeline">Open pipeline</a>
        </div>
        <div id="dashboard-funnel"></div>
      </article>

      <article class="dashboard-panel">
        <div class="panel-heading">
          <div>
            <h3>Contact reachability</h3>
            <p>Available contacts across your market</p>
          </div>
        </div>
        <div class="reachability-chart">
          <div class="donut" id="dashboard-donut">
            <div class="donut-center">
              <strong id="dashboard-rate">—</strong>
              <span>Reachable</span>
            </div>
          </div>
          <div class="chart-legend">
            <p><span class="legend-dot"></span>
              Reachable <strong id="legend-reachable">—</strong></p>
            <p><span class="legend-dot inactive"></span>
              Unreachable <strong id="legend-unreachable">—</strong></p>
          </div>
        </div>
      </article>

      <article class="dashboard-panel">
        <div class="panel-heading">
          <div>
            <h3>Market distribution</h3>
            <p>Companies by industry</p>
          </div>
        </div>
        <div id="dashboard-industries"></div>
      </article>

      <article class="dashboard-panel">
        <div class="panel-heading">
          <div>
            <h3>Top qualified leads</h3>
            <p>Highest ICP fit scores</p>
          </div>
          <a href="#enrichment">Open enrichment</a>
        </div>
        <div id="dashboard-leads"></div>
      </article>
    </div>

    <footer class="dashboard-footer">
      <span>Source: Recon API</span>
      <span id="dashboard-updated">Not updated yet</span>
    </footer>
  `;

  const funnel = window.ReconFunnel.create();
  find("#dashboard-funnel").append(funnel.element);

  function kpi(id, label, description) {
    return `
      <div class="kpi-card">
        <div class="kpi-heading">${label}</div>
        <strong id="kpi-${id}">—</strong>
        <small>${description}</small>
      </div>
    `;
  }

  function find(selector) {
    return root.querySelector(selector);
  }

  function setText(selector, value) {
    find(selector).textContent = value;
  }

  async function request(path) {
    const response = await fetch(path);

    if (!response.ok) {
      throw new Error(`Request failed: ${response.status}`);
    }

    return response.json();
  }

  function emptyState(container, message) {
    const element = document.createElement("p");
    element.className = "empty-state";
    element.textContent = message;
    container.replaceChildren(element);
  }

  function createBar(label, count, maximum, detail) {
    const row = document.createElement("div");
    row.className = "chart-row";

    const heading = document.createElement("div");
    heading.className = "chart-row-heading";

    const name = document.createElement("span");
    name.textContent = label;

    const value = document.createElement("strong");
    value.textContent = detail;

    heading.append(name, value);

    const track = document.createElement("div");
    track.className = "chart-track";

    const bar = document.createElement("div");
    bar.className = "chart-bar";

    bar.style.width = `${maximum ? count / maximum * 100 : 0}%`;

    track.append(bar);
    row.append(heading, track);

    return row;
  }

  function renderReachability(stats) {
    const rate = stats.reachability_percentage;

    setText("#kpi-reachable",
      numberFormat.format(stats.reachable_contacts));

    setText("#dashboard-rate", `${rate.toFixed(1)}%`);

    setText("#legend-reachable",
      numberFormat.format(stats.reachable_contacts));

    setText("#legend-unreachable",
      numberFormat.format(
        stats.total_contacts - stats.reachable_contacts
      ));

    find("#dashboard-donut").style.setProperty(
      "--progress", `${rate}%`
    );
  }

  function renderIndustries(companies) {
    const container = find("#dashboard-industries");

    const counts = new Map();

    for (const company of companies) {
      const industry = company.industry || "Unclassified";
      counts.set(industry, (counts.get(industry) || 0) + 1);
    }

    const ordered = Array.from(counts.entries())
      .sort((a, b) => b[1] - a[1]);
      if (
  ordered.length &&
  window.ReconCharts?.industries(container, ordered.slice(0, 6))
) {
  return;
}

    container.replaceChildren();

    if (!ordered.length) {
      emptyState(container, "No companies available.");
      return;
    }

    for (const [industry, count] of ordered.slice(0, 6)) {
      container.append(createBar(
        industry,
        count,
        ordered[0][1],
        `${count} companies`
      ));
    }
  }

  // Only the pipeline: light enough to repeat every few seconds.
  async function refreshPipeline() {
    try {
      const metrics = await request("/api/pipeline/metrics");
      setText("#kpi-pipeline", currencyFormat.format(metrics.pipeline_value));
      setText("#kpi-expected", currencyFormat.format(metrics.expected_revenue));
      funnel.update(metrics.reached);
    } catch (error) {
      setText("#dashboard-message", `Pipeline unavailable: ${error.message}`);
    }
  }

  async function renderLeads() {
    const container = find("#dashboard-leads");

    try {
      const { best } = await request("/api/enrichment/scores?limit=5");

      if (!best.length) {
        emptyState(container, "No contacts to score.");
        return;
      }

      container.replaceChildren();

      for (const lead of best) {
        const row = document.createElement("div");
        row.className = "lead-row";

        const avatar = document.createElement("span");
        avatar.className = "lead-avatar";
        avatar.textContent =
          lead.name.split(" ").slice(0, 2).map((part) => part.charAt(0)).join("");

        const identity = document.createElement("div");
        identity.className = "lead-identity";

        const name = document.createElement("strong");
        name.textContent = lead.name;

        const subtitle = document.createElement("small");
        subtitle.textContent = lead.company;

        identity.append(name, subtitle);

        const score = document.createElement("span");
        score.className = "score-label";
        score.textContent = `${lead.score}/100`;

        row.append(avatar, identity, score);
        container.append(row);
      }
    } catch (error) {
      emptyState(container, `Fit scores unavailable: ${error.message}`);
    }
  }

  async function loadDashboard() {
    if (loading) return;

    loading = true;
    const refresh = find("#dashboard-refresh");
    refresh.disabled = true;

    root.setAttribute("aria-busy", "true");
    setText("#dashboard-message", "Loading workspace data...");

    try {
      const [companies, stats] =
        await Promise.all([
          request("/api/companies/"),
          request("/api/contacts/stats"),
        ]);

      setText("#kpi-companies", numberFormat.format(companies.length));

      renderReachability(stats);
      renderIndustries(companies);

      await Promise.all([refreshPipeline(), renderLeads()]);

      setText("#dashboard-message", "");
      setText("#dashboard-updated",
        `Last updated: ${new Date().toLocaleTimeString()}`);
    } catch (error) {
      setText("#dashboard-message", error.message);
    } finally {
      loading = false;
      refresh.disabled = false;
      root.setAttribute("aria-busy", "false");
    }
  }

  find("#dashboard-refresh").addEventListener(
    "click", loadDashboard
  );

  window.addEventListener("recon:navigate", (event) => {
    if (event.detail.page === "dashboard") loadDashboard();
  });

  window.ReconFunnel.keepFresh(root, refreshPipeline);
  if (!root.hidden) loadDashboard();
})();
