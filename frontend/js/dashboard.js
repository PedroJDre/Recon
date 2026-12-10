
(function () {
  const root = document.getElementById("dashboard");
  if (!root) return;

  const icon = window.Recon.icon;
  const numberFormat = new Intl.NumberFormat("en-GB");
  const currencyFormat = new Intl.NumberFormat("en-IE", {
    style: "currency",
    currency: "EUR",
  });

  let loading = false;

  root.innerHTML = `
    <div class="dashboard-heading">
      <div>
        <span class="eyebrow">REVENUE INTELLIGENCE</span>
        <h2>Business overview</h2>
        <p>Monitor your market, contacts and commercial opportunities.</p>
      </div>
      <button id="dashboard-refresh" class="secondary-button">
        ${icon("refresh")} Refresh data
      </button>
    </div>

    <p id="dashboard-message" role="status"></p>

    <div class="stats-grid dashboard-kpis">
      ${kpi("companies", "Total companies", "companies", "Market coverage")}
      ${kpi("reachable", "Reachable contacts", "contacts", "Contact availability")}
      ${kpi("pipeline", "Pipeline value", "pipeline", "Total deal value")}
      ${kpi("expected", "Expected revenue", "enrichment", "Probability-weighted")}
    </div>

    <div class="dashboard-grid">
      <article class="dashboard-panel">
        <div class="panel-heading">
          <div>
            <h3>Pipeline distribution</h3>
            <p>Commercial opportunities by stage</p>
          </div>
          ${icon("pipeline")}
        </div>
        <div id="dashboard-pipeline"></div>
      </article>

      <article class="dashboard-panel">
        <div class="panel-heading">
          <div>
            <h3>Contact reachability</h3>
            <p>Available contacts across your market</p>
          </div>
          ${icon("contacts")}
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
          ${icon("companies")}
        </div>
        <div id="dashboard-industries"></div>
      </article>

      <article class="dashboard-panel">
        <div class="panel-heading">
          <div>
            <h3>Top qualified leads</h3>
            <p>Highest ICP fit scores</p>
          </div>
          <a href="#enrichment">View module</a>
        </div>
        <div id="dashboard-leads"></div>
      </article>
    </div>

    <footer class="dashboard-footer">
      <span>Source: Recon API</span>
      <span id="dashboard-updated">Not updated yet</span>
    </footer>
  `;

  function kpi(id, label, iconName, description) {
    return `
      <div class="kpi-card">
        <div class="kpi-heading">
          <span>${label}</span>
          <span class="kpi-icon">${icon(iconName)}</span>
        </div>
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

  // Convert decimal monetary strings to exact integer cents.
  function toCents(value) {
    const match = String(value).match(/^(\d+)(?:\.(\d{1,2}))?$/);

    if (!match) {
      throw new Error("Invalid monetary value from API");
    }

    return BigInt(match[1]) * 100n
      + BigInt((match[2] || "").padEnd(2, "0"));
  }

  function formatMoney(cents) {
    const whole = cents / 100n;
    const fraction = String(cents % 100n).padStart(2, "0");

    return currencyFormat.formatToParts(whole)
      .map((part) =>
        part.type === "fraction" ? fraction : part.value
      ).join("");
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

  function renderPipeline(entries) {
    const container = find("#dashboard-pipeline");

    const stages = new Map(
      ["new", "contacted", "replied", "meeting"].map((stage) => [
        stage, { count: 0, value: 0n },
      ])
    );

    let totalValue = 0n;

    for (const entry of entries) {
      const current = stages.get(entry.stage)
        || { count: 0, value: 0n };

      const value = toCents(entry.deal_value);

      current.count += 1;
      current.value += value;
      totalValue += value;

      stages.set(entry.stage, current);
    }

    setText("#kpi-pipeline", formatMoney(totalValue));
    const chartData = Array.from(stages, ([stage, data]) => ({
  label: stage.charAt(0).toUpperCase() + stage.slice(1),
  count: data.count,
  money: formatMoney(data.value),
}));

if (window.ReconCharts?.pipeline(container, chartData)) {
  return;
}

    container.replaceChildren();

    const maxCount = Math.max(
      ...Array.from(stages.values(), (stage) => stage.count)
    );

    for (const [stage, data] of stages) {
      const label = stage.charAt(0).toUpperCase() + stage.slice(1);

      container.append(createBar(
        label,
        data.count,
        maxCount,
        `${data.count} · ${formatMoney(data.value)}`
      ));
    }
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

  async function renderExpectedRevenue(schema) {
    const kpi = find("#kpi-expected");

    kpi.textContent = "N/A";
    kpi.title = "Pipeline metrics not available yet.";

    if (!schema?.paths?.["/api/pipeline/metrics"]?.get) {
      return;
    }

    try {
      const metrics = await request("/api/pipeline/metrics");

      kpi.textContent = formatMoney(toCents(metrics.expected_revenue));
      kpi.title = "Probability-weighted revenue estimated by Pipeline.";
    } catch (error) {
      kpi.title = `Expected revenue unavailable: ${error.message}`;
    }
  }

  async function renderLeads(contacts, companies, schema) {
    const container = find("#dashboard-leads");

    try {
      if (!schema?.paths?.["/api/enrichment/score/{contact_id}"]?.get) {
        emptyState(container, "Fit scores not available yet.");
        return;
      }

      if (!contacts.length) {
        emptyState(container, "No contacts to score.");
        return;
      }

      const scores = [];

      // Limit concurrent requests to avoid overloading the API.
      for (let i = 0; i < contacts.length; i += 8) {
        const batch = contacts.slice(i, i + 8);

        const results = await Promise.all(batch.map(async (contact) => {
          const result = await request(
            `/api/enrichment/score/${contact.id}`
          );

          return { contact, score: result.score };
        }));

        scores.push(...results);
      }

      scores.sort((a, b) => b.score - a.score);

      container.replaceChildren();

      for (const item of scores.slice(0, 5)) {
        const company = companies.find(
          (entry) => entry.id === item.contact.company_id
        );

        const row = document.createElement("div");
        row.className = "lead-row";

        const avatar = document.createElement("span");
        avatar.className = "lead-avatar";
        avatar.textContent =
          item.contact.first_name.charAt(0)
          + item.contact.last_name.charAt(0);

        const identity = document.createElement("div");
        identity.className = "lead-identity";

        const name = document.createElement("strong");
        name.textContent =
          `${item.contact.first_name} ${item.contact.last_name}`;

        const subtitle = document.createElement("small");
        subtitle.textContent = company?.name || "Unknown company";

        identity.append(name, subtitle);

        const score = document.createElement("span");
        score.className = "score-label";
        score.textContent = `${item.score}/100`;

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
      const [companies, contacts, stats, pipeline] =
        await Promise.all([
          request("/api/companies/"),
          request("/api/contacts/"),
          request("/api/contacts/stats"),
          request("/api/pipeline/"),
        ]);

      setText("#kpi-companies", numberFormat.format(companies.length));
      setText("#kpi-expected", "N/A");

      renderPipeline(pipeline);
      renderReachability(stats);
      renderIndustries(companies);

      const schema = await request("/openapi.json")
        .catch(() => null);

      await Promise.all([
        renderExpectedRevenue(schema),
        renderLeads(contacts, companies, schema),
      ]);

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

  if (!root.hidden) loadDashboard();
})();
