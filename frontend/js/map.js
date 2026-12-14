(function () {
  const root = document.getElementById("map");
  if (!root) {
    return;
  }

  const API = "/api/territory";
  const TILES = "https://tiles.openfreemap.org";
  // Same limit as MAX_RECIPIENTS in campaigns/service.py.
  const MAX_RECIPIENTS = 500;
  const LISTED_COMPANIES = 100; // The list stays short; the map shows the rest.

  // The map is always the Earth at night, so that the leads are its lights.
  const COLORS = {
    ocean: "#08080a", land: "#1c1c1f", border: "#4a4a50", grid: "#27272b",
    ramp: ["#2a2a2e", "#48484e", "#76767e"], outline: "#ffffff",
    road: "#3b3b41", building: "#37373d", park: "#1f2421",
    text: "#f5f5f5", halo: "#08080a", pin: "#ff5a0a", core: "#ffd2b8",
  };

  // The place being looked at. Null means "everywhere".
  const WORLD = { country: null, region: null, city: null, circle: null };
  let place = WORLD;
  let filters = { industry: "", size_range: "", job_title: "" };
  let data = null;
  let countries = null;
  const regionFiles = new Map();

  let map = null;
  let mapReady = false;
  let started = false;
  let placing = null; // Set while the user chooses where an office is.
  let spinning = false;
  let drawing = null; // Set while the user draws a circle.
  let ignoreClicksUntil = 0;
  const answers = new Map(); // Recent answers, so going back is instant.
  let latestLoad = 0;
  let shownCountry = null; // Country whose regions are drawn.
  let pickedRegion = null;

  // ---------------------------------------------------------------- Helpers

  function el(tag, props = {}, ...children) {
    const element = document.createElement(tag);
    for (const [key, value] of Object.entries(props)) {
      if (key === "class") element.className = value;
      else if (key.startsWith("on")) {
        element.addEventListener(key.slice(2), value);
      } else if (key in element) element[key] = value;
      else element.setAttribute(key, value);
    }
    element.append(...children.filter((child) => child !== null));
    return element;
  }

  function plural(count, one, many) {
    return count.toLocaleString("en-US") + " " + (count === 1 ? one : many);
  }

  function describeError(body, status) {
    if (typeof body?.detail === "string") return body.detail;
    if (Array.isArray(body?.detail)) {
      return body.detail
        .map((item) => item.loc.slice(1).join(".") + ": " + item.msg)
        .join("; ");
    }
    return "The request failed (" + status + ")";
  }

  async function request(path, method = "GET", body) {
    let response;
    try {
      response = await fetch(path, body === undefined ? { method } : {
        method,
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(body),
      });
    } catch {
      throw new Error("Cannot reach the server. Check your connection.");
    }
    if (response.status === 204) return null;
    const result = await response.json().catch(() => null);
    if (!response.ok) throw new Error(describeError(result, response.status));
    return result;
  }

  function audience() {
    const fields = {
      country_code: place.country?.code,
      region_code: place.region?.code,
      city: place.city,
      ...place.circle,
      ...filters,
    };
    return Object.fromEntries(
      Object.entries(fields).filter(([, value]) => value)
    );
  }

  function placeName() {
    if (place.circle) return circleName(place.circle);
    return place.city || place.region?.name || place.country?.name || "World";
  }

  const kilometres = (km) =>
    km.toLocaleString("en-US", { maximumFractionDigits: 0 }) + " km";

  // The server names the circle after the nearest city with leads.
  function circleName(circle) {
    const around = circle === data?.circle && data.place.split(" around ")[1];
    return kilometres(circle.radius_km) + (around ? " around " + around : " circle");
  }

  function showTitle() {
    heading.textContent = placeName();
    heading.classList.toggle("is-long", heading.textContent.length > 16);
  }

  // The boundary files are static: each country's regions load when needed.
  async function loadCountries() {
    countries ??= await request("geo/countries.json");
    return countries;
  }

  function loadRegions(code) {
    if (!regionFiles.has(code)) {
      const file = request("geo/regions/" + encodeURIComponent(code) + ".json");
      file.catch(() => regionFiles.delete(code));
      regionFiles.set(code, file);
    }
    return regionFiles.get(code);
  }

  const toPlace = (feature) => ({
    code: feature.properties.code,
    name: feature.properties.name,
  });

  // ------------------------------------------- Which area contains a point

  function insideRing([x, y], ring) {
    let inside = false;
    for (let i = 0, j = ring.length - 1; i < ring.length; j = i++) {
      const [xi, yi] = ring[i];
      const [xj, yj] = ring[j];
      if (yi > y !== yj > y && x < ((xj - xi) * (y - yi)) / (yj - yi) + xi) {
        inside = !inside;
      }
    }
    return inside;
  }

  function polygons(feature) {
    const { type, coordinates } = feature.geometry;
    return type === "Polygon" ? [coordinates] : coordinates;
  }

  // The boundaries are simplified, so a point on the coast can fall just
  // outside: then the closest area within `tolerance` degrees is used.
  function findArea(features, point, tolerance) {
    const exact = features.find((feature) =>
      polygons(feature).some(
        ([outer, ...holes]) =>
          insideRing(point, outer) &&
          !holes.some((hole) => insideRing(point, hole))
      )
    );
    if (exact) return exact;

    let best = null;
    let bestDistance = tolerance;
    for (const feature of features) {
      for (const [outer] of polygons(feature)) {
        for (const [x, y] of outer) {
          const distance = Math.hypot(x - point[0], y - point[1]);
          if (distance < bestDistance) {
            best = feature;
            bestDistance = distance;
          }
        }
      }
    }
    return best;
  }

  // ----------------------------------------------------------- Page layout

  const panel = el("div", { class: "map-panel" });
  const canvas = el("div", { class: "map-canvas" });
  const tooltip = el("div", { class: "map-tooltip", hidden: true });
  const notice = el("p", { class: "map-notice", hidden: true, role: "status" });
  const legend = el(
    "div",
    { class: "map-legend", "aria-hidden": "true" },
    el("span", {}, "Fewer contacts"),
    el("i", { class: "map-legend-ramp" }),
    el("span", {}, "More"),
    el("i", { class: "map-legend-pin" }),
    el("span", {}, "Leads")
  );
  const searchInput = el("input", {
    type: "search", maxLength: 100, autocomplete: "off",
    placeholder: "Find a country, city or company",
    role: "combobox", "aria-label": "Find a country, city or company",
    "aria-expanded": "false", "aria-controls": "map-found",
    "aria-autocomplete": "list",
  });
  const found = el("div", {
    class: "map-found", id: "map-found", role: "listbox", hidden: true,
    "aria-label": "Search results",
  });
  const circleButton = el(
    "button",
    { type: "button", class: "map-tool", "aria-pressed": "false" },
    "Draw a circle"
  );
  const tools = el(
    "div", { class: "map-tools" },
    el("div", { class: "map-search" }, searchInput, found), circleButton
  );
  const funnel = window.ReconFunnel.create();
  const funnelTitle = el("h3");
  const simulate = el("button", { type: "button", hidden: true }, "Simulate replies");
  const allDeals = el(
    "button", { type: "button", hidden: true, onclick: () => followCampaign(null) },
    "All campaigns"
  );
  const funnelNote = el("p", { role: "status" });
  const funnelBand = el(
    "section", { class: "map-funnel", hidden: true, "aria-label": "Sales funnel" },
    el("header", {}, funnelTitle, funnelNote, allDeals, simulate),
    funnel.element
  );
  const stage = el(
    "div", { class: "map-stage" },
    el("div", { class: "map-view" }, canvas, tools, legend, tooltip, notice),
    funnelBand
  );
  root.replaceChildren(panel, stage);

  const crumbs = el("nav", { class: "map-crumbs", "aria-label": "Place" });
  const heading = el("h2", { class: "map-place", tabIndex: -1 });
  const summary = el("p", { class: "map-summary", "aria-live": "polite" });
  const error = el("p", { class: "map-error", role: "alert", hidden: true });
  const results = el("div", { class: "map-results" });
  const launch = el("button", {
    class: "map-primary", type: "button", onclick: openCampaign,
  });
  const launchNote = el("p", { class: "map-launch-note" });

  function filterSelect(name, label, anyLabel) {
    const select = el("select", {
      onchange: () => {
        filters[name] = select.value;
        load();
      },
    });
    select.append(el("option", { value: "" }, anyLabel));
    return { select, field: el("label", {}, label, select) };
  }

  const industry = filterSelect("industry", "Industry", "Any industry");
  const size = filterSelect("size_range", "Employees", "Any size");
  let typing;
  const title = el("input", {
    type: "search",
    maxLength: 100,
    placeholder: "Any, for example sales",
    oninput: () => {
      clearTimeout(typing);
      typing = setTimeout(() => {
        filters.job_title = title.value.trim();
        load();
      }, 250);
    },
  });
  const filterBar = el(
    "div",
    { class: "map-filters" },
    industry.field,
    size.field,
    el("label", { class: "map-filter-wide" }, "Job title", title)
  );

  // The slider moves in powers of ten: precise for short distances.
  const radius = el("input", {
    type: "range", min: 0, max: 3.5, step: 0.01,
    oninput: () => {
      const radius_km = Math.max(1, Math.round(10 ** Number(radius.value)));
      place = { ...WORLD, circle: { ...place.circle, radius_km } };
      showTitle();
      drawCircle(place.circle);
      clearTimeout(typing);
      typing = setTimeout(() => go(place), 250);
    },
  });
  const radiusField = el(
    "label", { class: "map-radius", hidden: true }, "Distance", radius
  );

  const browse = [
    el("header", { class: "map-header" }, crumbs, heading, summary, radiusField),
    filterBar,
    error,
    results,
    el("footer", { class: "map-launch" }, launch, launchNote),
  ];
  panel.replaceChildren(...browse);

  function showError(message) {
    error.textContent = message;
    error.hidden = !message;
  }

  function showNotice(message) {
    notice.textContent = message;
    notice.hidden = !message;
  }

  // ------------------------------------------------------ Panel: browsing

  function fillOptions(select, values) {
    const anyOption = select.options[0];
    select.replaceChildren(
      anyOption,
      ...values.map((value) => el("option", { value }, value))
    );
  }

  function renderCrumbs() {
    const steps = [
      ["World", WORLD],
      place.country && [place.country.name, { ...WORLD, country: place.country }],
      place.region && [place.region.name, { ...place, city: null }],
    ].filter(Boolean);
    const depth = place.city ? 3 : place.region ? 2
      : place.country || place.circle ? 1 : 0;
    crumbs.hidden = depth === 0;
    crumbs.replaceChildren(
      ...steps.slice(0, depth).map(([name, target]) =>
        el("button", { type: "button", onclick: () => go(target) }, name)
      )
    );
  }

  function areaRow(area, largest) {
    // Cities have no boundary to highlight.
    const code = place.region ? null : area.code;
    const row = el(
      "button",
      {
        type: "button",
        class: "map-row",
        onclick: () => enter(area),
        onmouseenter: () => highlight(code),
        onmouseleave: () => highlight(null),
        onfocus: () => highlight(code),
        onblur: () => highlight(null),
      },
      el("span", { class: "map-row-name" }, area.name),
      el(
        "span",
        { class: "map-row-note" },
        plural(area.companies, "company", "companies")
      ),
      el("span", { class: "map-row-count" }, area.contacts.toLocaleString("en-US")),
      el("i", { class: "map-row-bar", "aria-hidden": "true" })
    );
    row.style.setProperty("--share", largest ? area.contacts / largest : 0);
    return row;
  }

  function companyRow(pin) {
    return el(
      "button",
      {
        type: "button",
        class: "map-row",
        onclick: () => openCompany(pin.company_id),
        onmouseenter: () => highlight(null, pin.company_id),
        onmouseleave: () => highlight(null),
        onfocus: () => highlight(null, pin.company_id),
        onblur: () => highlight(null),
      },
      el("span", { class: "map-row-name" }, pin.name),
      el("span", { class: "map-row-note" }, pin.industry),
      el("span", { class: "map-row-count" }, String(pin.contacts))
    );
  }

  function leadRow(lead) {
    return el(
      "button",
      { type: "button", class: "map-row", onclick: () => openCompany(lead.company_id) },
      el("span", { class: "map-row-name" }, lead.name),
      el(
        "span", { class: "map-row-note" }, lead.job_title + ", " + lead.company
      ),
      el("span", { class: "map-score" }, String(lead.score))
    );
  }

  function listSection(name, rows, measure = "Contacts") {
    return el(
      "section",
      {},
      el(
        "header",
        { class: "map-list-heading" },
        el("h3", {}, name),
        el("span", {}, measure)
      ),
      ...rows
    );
  }

  function hasFilters() {
    return Object.values(filters).some(Boolean);
  }

  function clearFilters() {
    filters = { industry: "", size_range: "", job_title: "" };
    industry.select.value = "";
    size.select.value = "";
    title.value = "";
    load();
  }

  function emptyState() {
    if (hasFilters()) {
      return el(
        "div",
        { class: "map-empty" },
        el("p", {}, "No company here matches these filters."),
        el("button", { type: "button", onclick: clearFilters }, "Clear filters")
      );
    }
    const hint = data.unlocated
      ? "Place a company to start."
      : "Companies show up here once they have a location.";
    return el(
      "div",
      { class: "map-empty" },
      el("p", {}, "No companies here yet. " + hint)
    );
  }

  function renderBrowse() {
    renderCrumbs();
    showTitle();
    summary.textContent =
      plural(data.contacts, "contact", "contacts") + " at " +
      plural(data.companies, "company", "companies") + ". " +
      data.reachable.toLocaleString("en-US") + " can be emailed.";

    fillOptions(industry.select, data.industries);
    industry.select.value = filters.industry;
    fillOptions(size.select, data.size_ranges);
    size.select.value = filters.size_range;

    radiusField.hidden = !place.circle;
    if (place.circle) radius.value = Math.log10(place.circle.radius_km);

    const sections = [];
    if (data.companies === 0) sections.push(emptyState());
    if (data.best.length) {
      const rows = data.best.slice(0, 3).map(leadRow);
      sections.push(listSection("Best leads", rows, "Fit score"));
    }
    if (data.areas.length) {
      const name = place.region ? "Cities" : place.country ? "Regions" : "Countries";
      const largest = data.areas[0].contacts;
      sections.push(
        listSection(name, data.areas.map((area) => areaRow(area, largest)))
      );
    }
    if ((place.region || place.circle) && data.pins.length) {
      const pins = [...data.pins]
        .sort((a, b) => b.contacts - a.contacts || a.name.localeCompare(b.name))
        .slice(0, LISTED_COMPANIES);
      const section = listSection("Companies", pins.map(companyRow));
      if (data.companies > pins.length) {
        section.append(el("p", { class: "map-launch-note" },
          "The " + pins.length + " with most people, of " +
          plural(data.companies, "company", "companies") +
          ". Zoom into a city or add a filter to see the rest."));
      }
      sections.push(section);
    }
    if (data.unlocated) {
      sections.push(
        el(
          "button",
          { type: "button", class: "map-link", onclick: () => openPlacing() },
          "Place " + plural(data.unlocated, "company", "companies") +
            " missing from the map"
        )
      );
    }
    results.replaceChildren(...sections, campaignList);

    launch.textContent = data.reachable
      ? "Create campaign for " + plural(data.reachable, "person", "people")
      : "Create campaign";
    launch.disabled = !data.reachable || data.reachable > MAX_RECIPIENTS;
    launchNote.textContent = data.reachable > MAX_RECIPIENTS
      ? "A campaign reaches " + MAX_RECIPIENTS +
        " people at most. Choose a smaller area or add a filter."
      : "";
  }

  // -------------------------------------------------------- Panel: company

  function showBrowse() {
    panel.replaceChildren(...browse);
    stopPlacing();
    selectPin(null);
  }

  function backButton() {
    const goBack = () => {
      showBrowse();
      showPlace();
    };
    return el(
      "button", { type: "button", class: "map-back", onclick: goBack },
      "Back to " + placeName()
    );
  }

  function websiteLink(website) {
    if (!/^https?:\/\//i.test(website || "")) return null;
    return el(
      "a",
      { href: website, target: "_blank", rel: "noopener noreferrer" },
      website.replace(/^https?:\/\//i, "").replace(/\/$/, "")
    );
  }

  async function openCompany(id) {
    let company;
    try {
      company = await request(API + "/companies/" + id);
    } catch (problem) {
      showError(problem.message);
      return;
    }
    const { location } = company;
    const where = [location.address, location.city, location.country]
      .filter(Boolean)
      .join(", ");
    const name = el("h2", { class: "map-place", tabIndex: -1 }, company.name);
    const people = company.people.map((person) =>
      el(
        "li",
        {},
        el("strong", {}, person.name),
        el("span", {}, person.job_title),
        el(
          "span",
          { class: person.reachable ? "map-yes" : "map-no" },
          person.reachable ? "Can be emailed" : "Cannot be emailed"
        )
      )
    );
    panel.replaceChildren(
      el(
        "header",
        { class: "map-header" },
        backButton(),
        name,
        el(
          "p",
          { class: "map-summary" },
          company.industry + ", " + company.size_range + " employees"
        ),
        el("p", { class: "map-address" }, where),
        websiteLink(company.website)
      ),
      el(
        "div",
        { class: "map-results" },
        el("h3", { class: "map-people-heading" }, "People"),
        people.length
          ? el("ul", { class: "map-people" }, ...people)
          : el(
              "p",
              { class: "map-empty" },
              "No contacts yet. Add them on the Contacts page."
            ),
        el(
          "button",
          {
            type: "button",
            class: "map-link",
            onclick: () => openPlacing(company),
          },
          "Change location"
        )
      )
    );
    name.focus({ preventScroll: true });
    selectPin(company.id);
    if (mapReady) {
      const center = [location.longitude, location.latitude];
      map.getSource("beacon").setData(circleShape(center, 0.012, 24));
      map.flyTo({ center, zoom: 16.2, pitch: 60, bearing: -25, speed: 1.6 });
    }
  }

  // ------------------------------------------- Panel: placing a company

  function stopPlacing() {
    stopDrawing();
    if (mapReady) map.getSource("beacon").setData(empty);
    placing?.marker?.remove();
    placing = null;
    canvas.classList.remove("is-placing");
    showNotice("");
  }

  async function openPlacing(company = null) {
    let options;
    try {
      options = company ? [company] : await request(API + "/unlocated");
    } catch (problem) {
      showError(problem.message);
      return;
    }
    stopPlacing();
    placing = { marker: null, location: null };

    const select = el(
      "select",
      { required: true },
      ...options.map((option) =>
        el(
          "option",
          { value: option.id },
          option.name + (option.country ? " (" + option.country + ")" : "")
        )
      )
    );
    const city = el("input", {
      required: true, maxLength: 100,
      value: company?.location.city || place.city || "",
    });
    const address = el("input", {
      maxLength: 200, value: company?.location.address || "",
      placeholder: "Optional",
    });
    const point = el(
      "p", { class: "map-point" }, "Click the map where the office is."
    );
    const problemText = el("p", { class: "map-error", role: "alert", hidden: true });
    const save = el(
      "button", { type: "submit", class: "map-primary", disabled: true },
      "Save location"
    );
    const current = placing;
    current.onPoint = (text, valid) => {
      point.textContent = text;
      save.disabled = !valid;
    };

    const form = el(
      "form",
      {
        class: "map-form",
        onsubmit: async (event) => {
          event.preventDefault();
          if (!current.location) return;
          save.disabled = true;
          try {
            const saved = await request(
              API + "/companies/" + select.value + "/location", "PUT",
              { ...current.location, city: city.value, address: address.value || null }
            );
            answers.clear();
            go({
              ...WORLD,
              country: { code: saved.country_code, name: saved.country },
              region: { code: saved.region_code, name: saved.region },
              city: saved.city,
            });
          } catch (problem) {
            problemText.textContent = problem.message;
            problemText.hidden = false;
            save.disabled = false;
          }
        },
      },
      el("label", {}, "Company", select),
      el("label", {}, "City", city),
      el("label", {}, "Office address", address),
      point,
      problemText,
      save
    );
    panel.replaceChildren(
      el(
        "header",
        { class: "map-header" },
        backButton(),
        el("h2", { class: "map-place" }, company ? "Change location" : "Place a company")
      ),
      form
    );
    canvas.classList.add("is-placing");
    showNotice("Click the map where the office is");
  }

  async function choosePoint({ lng, lat }) {
    const current = placing;
    const longitude = ((lng + 540) % 360) - 180;
    const spot = [longitude, lat];
    const country = findArea((await loadCountries()).features, spot, 0.4);
    if (!country) {
      current.location = null;
      current.onPoint("That point is in the sea. Click on land.", false);
      return;
    }
    let region;
    try {
      const file = await loadRegions(country.properties.code);
      region = findArea(file.features, spot, 1);
    } catch (problem) {
      current.onPoint(problem.message, false);
      return;
    }
    if (placing !== current) return;
    region ??= country;
    current.location = {
      country_code: country.properties.code,
      country: country.properties.name,
      region_code: region.properties.code,
      region: region.properties.name,
      latitude: Number(lat.toFixed(6)),
      longitude: Number(longitude.toFixed(6)),
    };
    current.marker ??= new maplibregl.Marker({ color: COLORS.pin });
    current.marker.setLngLat([lng, lat]).addTo(map);
    current.onPoint(
      region === country
        ? "Office in " + country.properties.name
        : "Office in " + region.properties.name + ", " + country.properties.name,
      true
    );
    showNotice("");
  }

  // ------------------------------------------------------------- Campaigns

  const campaignList = el("section", { class: "map-campaigns", hidden: true });

  // ---------------------------------------------------------------- Funnel

  let followed = null; // The campaign in the funnel, or null for every deal.
  let simulating = null;

  async function refreshFunnel() {
    const campaign = followed;
    const path = campaign
      ? "/api/campaigns/" + campaign.id + "/funnel" : "/api/pipeline/metrics";
    try {
      const { reached } = await request(path);
      if (campaign !== followed) return;
      funnelBand.hidden = !campaign && reached.new === 0;
      funnel.update(reached);
    } catch (problem) {
      showError(problem.message);
    }
  }

  function followCampaign(campaign) {
    followed = campaign;
    stopSimulation();
    funnelTitle.textContent = campaign ? campaign.name : "All campaigns and deals";
    simulate.hidden = allDeals.hidden = !campaign;
    refreshFunnel();
  }

  function stopSimulation(note = "") {
    clearTimeout(simulating);
    simulating = null;
    simulate.textContent = "Simulate replies";
    funnelNote.textContent = note;
  }

  // For demos: no email is sent, so the answers have to be invented.
  async function simulateReplies() {
    const campaign = followed;
    const path = "/api/campaigns/" + campaign.id + "/simulate";
    try {
      const { reached, moved } = await request(path, "POST");
      if (campaign !== followed || !simulating) return;
      funnel.update(reached);
      if (moved) simulating = setTimeout(simulateReplies, 1100);
      else stopSimulation("Simulation finished. No email was sent.");
    } catch (problem) {
      stopSimulation(problem.message);
    }
  }

  simulate.addEventListener("click", () => {
    if (simulating) {
      stopSimulation();
      return;
    }
    simulate.textContent = "Stop";
    funnelNote.textContent = "Simulated replies. No email is sent.";
    simulating = setTimeout(simulateReplies);
  });

  // ------------------------------------------------------------- Campaigns

  async function loadCampaigns() {
    let campaigns;
    try {
      campaigns = await request("/api/campaigns/");
    } catch (problem) {
      showError(problem.message);
      return;
    }
    campaignList.hidden = campaigns.length === 0;
    campaignList.replaceChildren(
      el(
        "header",
        { class: "map-list-heading" },
        el("h3", {}, "Campaigns"),
        el("span", {}, "Drafts")
      ),
      ...campaigns.map((campaign) =>
        el(
          "button",
          {
            type: "button", class: "map-row",
            onclick: () => {
              followCampaign(campaign);
              showCampaignArea(campaign);
            },
          },
          el("span", { class: "map-row-name" }, campaign.name),
          el("span", { class: "map-row-note" },
            campaign.place === campaign.name ? "" : campaign.place),
          el("span", { class: "map-row-count" }, String(campaign.drafts))
        )
      )
    );
  }

  async function showCampaignArea({ audience: saved }) {
    try {
      const find = (file, code) =>
        toPlace(file.features.find((f) => f.properties.code === code));
      const target = { ...WORLD, city: saved.city };
      if (saved.radius_km) {
        const { latitude, longitude, radius_km } = saved;
        target.circle = { latitude, longitude, radius_km };
      }
      if (saved.country_code) {
        target.country = find(await loadCountries(), saved.country_code);
      }
      if (saved.region_code) {
        const file = await loadRegions(saved.country_code);
        target.region = find(file, saved.region_code);
      }
      filters = {
        industry: saved.industry || "",
        size_range: saved.size_range || "",
        job_title: saved.job_title || "",
      };
      title.value = filters.job_title;
      go(target);
    } catch (problem) {
      showError(problem.message);
    }
  }

  const dialog = el("dialog", {
    class: "map-dialog",
    "aria-labelledby": "campaign-title",
    onclick: (event) => {
      if (event.target === dialog) dialog.close();
    },
  });
  root.append(dialog);

  function filterText() {
    const parts = [
      filters.industry,
      filters.size_range && filters.size_range + " employees",
      filters.job_title && "job title with “" + filters.job_title + "”",
    ].filter(Boolean);
    return parts.length ? " (" + parts.join(", ") + ")" : "";
  }

  async function openCampaign() {
    let templates;
    try {
      templates = await request("/api/outreach/");
    } catch (problem) {
      showError(problem.message);
      return;
    }
    const people = plural(data.reachable, "person", "people");
    const saved = audience();
    const titleText = el(
      "h2", { id: "campaign-title" }, "New campaign: " + placeName()
    );
    const close = el(
      "button", { type: "button", onclick: () => dialog.close() }, "Cancel"
    );

    if (!templates.length) {
      dialog.replaceChildren(
        titleText,
        el(
          "p", {},
          "A campaign needs an email template. Write one in Outreach, then come back."
        ),
        el(
          "footer", {}, close,
          el(
            "button",
            {
              type: "button", class: "map-primary",
              onclick: () => {
                dialog.close();
                window.location.hash = "outreach";
              },
            },
            "Go to Outreach"
          )
        )
      );
      dialog.showModal();
      return;
    }

    const name = el("input", {
      required: true, maxLength: 100,
      value: [placeName(), filters.industry].filter(Boolean).join(" ").slice(0, 100),
    });
    const sender = el("input", {
      required: true, maxLength: 100, autocomplete: "name",
      placeholder: "Signs the emails",
    });
    const template = el(
      "select", { onchange: () => preview() },
      ...templates.map((item) => el("option", { value: item.id }, item.name))
    );
    const subject = el("strong");
    const body = el("p");
    const preview = () => {
      const chosen = templates.find((item) => item.id === Number(template.value));
      subject.textContent = chosen.subject;
      body.textContent = chosen.body;
    };
    preview();
    const value = el("input", {
      type: "number", required: true, min: 0, max: 9999999, step: "0.01", value: 1000,
    });
    const problemText = el("p", { class: "map-error", role: "alert", hidden: true });
    const create = el(
      "button", { type: "submit", class: "map-primary" },
      "Create " + plural(data.reachable, "draft", "drafts")
    );

    const form = el(
      "form",
      {
        onsubmit: async (event) => {
          event.preventDefault();
          create.disabled = true;
          try {
            const campaign = await request("/api/campaigns/", "POST", {
              name: name.value,
              template_id: Number(template.value),
              sender_name: sender.value,
              audience: saved,
              deal_value: value.value,
            });
            showCreated(campaign);
            followCampaign(campaign);
            loadCampaigns();
          } catch (problem) {
            problemText.textContent = problem.message;
            problemText.hidden = false;
            create.disabled = false;
          }
        },
      },
      titleText,
      el(
        "p", {},
        "Writes a personal draft for " + people + filterText() +
          " and adds them to the pipeline. Nothing is sent."
      ),
      el("label", {}, "Campaign name", name),
      el("label", {}, "Sender", sender),
      el("label", {}, "Template", template),
      el("label", {}, "Expected value of each deal, in euros", value),
      el("blockquote", {}, subject, body),
      problemText,
      el("footer", {}, close, create)
    );
    dialog.replaceChildren(form);
    dialog.showModal();
    sender.focus();
  }

  function showCreated(campaign) {
    dialog.replaceChildren(
      el("h2", { id: "campaign-title" }, "Campaign created"),
      el(
        "p", {},
        plural(campaign.drafts, "draft", "drafts") + " for " + campaign.place +
          " are ready to review in Outreach, and the people are in the funnel. " +
          "Nothing has been sent."
      ),
      el(
        "footer", {},
        el(
          "button", { type: "button", onclick: () => dialog.close() },
          "Back to the map"
        ),
        el(
          "button",
          {
            type: "button", class: "map-primary",
            // Outreach loads its drafts once, so open it with fresh data.
            onclick: () => {
              window.location.hash = "outreach";
              window.location.reload();
            },
          },
          "Review drafts"
        )
      )
    );
  }

  // ------------------------------------------------------------ Navigation

  function enter(area) {
    const next = { code: area.code, name: area.name };
    if (!place.country) go({ ...WORLD, country: next });
    else if (!place.region) go({ ...place, region: next });
    else go({ ...place, city: area.name });
  }

  async function go(target) {
    stopSpin();
    place = target;
    if (panel.firstChild !== browse[0]) showBrowse();
    results.scrollTop = 0;
    renderCrumbs();
    showTitle();
    // A city has no boundary of its own: its offices are framed once loaded.
    const loaded = load();
    if (target.city) await loaded;
    if (place === target) await Promise.all([loaded, showPlace()]);
  }

  async function load() {
    const current = ++latestLoad;
    const { circle } = place;
    const query = String(new URLSearchParams(audience()));
    results.setAttribute("aria-busy", "true");
    launch.disabled = true;
    try {
      // The overview sends up to 2,000 offices with their details; the lights
      // are every office, as bare coordinates.
      const result = answers.get(query) || await Promise.all([
        request(API + "/?" + query),
        request(API + "/lights?" + query),
      ]).then(([overview, lights]) => ({ ...overview, lights }));
      answers.set(query, result);
      if (current !== latestLoad) return;
      data = { ...result, circle };
      showError("");
      renderBrowse();
      paintData();
    } catch (problem) {
      if (current === latestLoad) showError(problem.message);
    } finally {
      if (current === latestLoad) results.removeAttribute("aria-busy");
    }
  }

  // ---------------------------------------------------------------- Search

  let matches = [];
  let activeMatch = -1;
  let latestSearch = 0;
  let searchedText = "";
  let searching;

  function closeSearch() {
    latestSearch += 1;
    found.hidden = true;
    searchInput.setAttribute("aria-expanded", "false");
    searchInput.removeAttribute("aria-activedescendant");
  }

  function setActiveMatch(index) {
    activeMatch = index;
    [...found.children].forEach((row, i) => {
      row.setAttribute("aria-selected", String(i === index));
    });
    if (index >= 0) {
      searchInput.setAttribute("aria-activedescendant", "map-found-" + index);
    }
  }

  async function chooseMatch(match) {
    closeSearch();
    searchInput.value = "";
    await go({
      ...WORLD,
      country: { code: match.country_code, name: match.country },
      region: match.region_code && { code: match.region_code, name: match.region },
      city: match.city,
    });
    if (match.company_id) openCompany(match.company_id);
  }

  async function search() {
    const text = searchInput.value.trim();
    searchedText = text;
    const current = ++latestSearch;
    if (!text) {
      closeSearch();
      return;
    }
    let rows;
    try {
      matches = await request(API + "/search?q=" + encodeURIComponent(text));
      rows = matches.map((match, index) =>
        el(
          "div",
          {
            id: "map-found-" + index, role: "option",
            // Before the input loses focus and the list closes.
            onmousedown: (event) => {
              event.preventDefault();
              chooseMatch(match);
            },
            onmouseenter: () => setActiveMatch(index),
          },
          el("strong", {}, match.name),
          el("span", {}, match.detail)
        )
      );
    } catch (problem) {
      matches = [];
      rows = [el("p", {}, problem.message)];
    }
    if (current !== latestSearch) return;
    if (!rows.length) rows = [el("p", {}, "Nothing on the map has that name.")];
    found.replaceChildren(...rows);
    found.hidden = false;
    searchInput.setAttribute("aria-expanded", "true");
    setActiveMatch(matches.length ? 0 : -1);
  }

  searchInput.addEventListener("input", () => {
    clearTimeout(searching);
    searching = setTimeout(search, 180);
  });
  searchInput.addEventListener("blur", closeSearch);
  searchInput.addEventListener("keydown", async (event) => {
    if (event.key === "Escape") closeSearch();
    // Enter typed before the results arrive: wait for them.
    if (event.key === "Enter"
        && (found.hidden || searchInput.value.trim() !== searchedText)) {
      clearTimeout(searching);
      await search();
      if (!found.hidden && matches.length) chooseMatch(matches[0]);
      return;
    }
    if (found.hidden || !matches.length) return;
    const step = { ArrowDown: 1, ArrowUp: -1 }[event.key];
    if (step) {
      event.preventDefault();
      setActiveMatch((activeMatch + step + matches.length) % matches.length);
    } else if (event.key === "Enter") {
      event.preventDefault();
      chooseMatch(matches[activeMatch]);
    }
  });

  // --------------------------------------------------------------- Circles

  // The polygon of a circle measured over the surface of the Earth.
  function circleShape([longitude, latitude], km, steps = 96) {
    const rad = Math.PI / 180;
    const angle = km / 6371;
    const lat = latitude * rad;
    const ring = [];
    for (let i = 0; i <= steps; i++) {
      const bearing = (2 * Math.PI * i) / steps;
      const lat2 = Math.asin(
        Math.sin(lat) * Math.cos(angle) +
        Math.cos(lat) * Math.sin(angle) * Math.cos(bearing)
      );
      const shift = Math.atan2(
        Math.sin(bearing) * Math.sin(angle) * Math.cos(lat),
        Math.cos(angle) - Math.sin(lat) * Math.sin(lat2)
      );
      ring.push([longitude + shift / rad, lat2 / rad]);
    }
    return {
      type: "Feature", properties: {},
      geometry: { type: "Polygon", coordinates: [ring] },
    };
  }

  function drawCircle(circle) {
    if (!mapReady) return;
    map.getSource("circle").setData(
      circle
        ? circleShape([circle.longitude, circle.latitude], circle.radius_km)
        : empty
    );
  }

  function stopDrawing() {
    if (!drawing) return;
    drawing = null;
    map.dragPan.enable();
    canvas.classList.remove("is-placing");
    circleButton.setAttribute("aria-pressed", "false");
    showNotice("");
    drawCircle(place.circle);
  }

  // A size that fits the current view, for a click without dragging.
  function comfortableRadius() {
    const bounds = map.getBounds();
    const height = Math.abs(bounds.getNorth() - bounds.getSouth()) * 111;
    return Math.min(1500, Math.max(1, Math.round(height / 5)));
  }

  function finishCircle(center, radius_km) {
    stopDrawing();
    go({
      ...WORLD,
      circle: {
        latitude: Number(center.lat.toFixed(5)),
        longitude: Number(center.wrap().lng.toFixed(5)),
        radius_km,
      },
    });
  }

  circleButton.addEventListener("click", (event) => {
    if (!mapReady) return;
    if (drawing) {
      stopDrawing();
      return;
    }
    showBrowse();
    // With the keyboard there is nothing to drag: use the centre of the map.
    if (event.detail === 0) {
      finishCircle(map.getCenter(), comfortableRadius());
      return;
    }
    drawing = { center: null, radius_km: 0 };
    map.dragPan.disable();
    canvas.classList.add("is-placing");
    circleButton.setAttribute("aria-pressed", "true");
    showNotice("Press on the map and drag to draw a circle");
  });

  function startCircle(event) {
    if (!drawing) return;
    drawing.center = event.lngLat;
    event.preventDefault();
  }

  function resizeCircle(event) {
    if (!drawing?.center) return;
    const km = drawing.center.distanceTo(event.lngLat) / 1000;
    drawing.radius_km = Math.min(3000, Math.max(1, Math.round(km)));
    const { lat, lng } = drawing.center;
    drawCircle({ latitude: lat, longitude: lng, radius_km: drawing.radius_km });
    showNotice(kilometres(drawing.radius_km));
  }

  function endCircle() {
    if (!drawing?.center) return;
    ignoreClicksUntil = performance.now() + 300;
    finishCircle(drawing.center, drawing.radius_km || comfortableRadius());
  }

  document.addEventListener("keydown", (event) => {
    if (event.key === "Escape") stopDrawing();
  });

  // ------------------------------------------------------------------- Map

  const empty = { type: "FeatureCollection", features: [] };

  // The open country is drawn by its regions, so its own colour is hidden.
  function countryColor() {
    return ["case", ["==", ["get", "code"], shownCountry], COLORS.land, fillColor()];
  }

  // With a country open, the others step back.
  function countryOpacity() {
    const strength = shownCountry ? 0.3 : 1;
    return ["interpolate", ["linear"], ["zoom"], 8, strength, 10.5, 0];
  }

  function fillColor() {
    return [
      "case",
      ["==", ["feature-state", "share"], null], COLORS.land,
      ["interpolate", ["linear"], ["feature-state", "share"],
        0, COLORS.ramp[0], 0.5, COLORS.ramp[1], 1, COLORS.ramp[2]],
    ];
  }

  function detail(id, sourceLayer, type, paint, extra = {}) {
    return {
      id, type, paint, source: "streets", "source-layer": sourceLayer,
      minzoom: 8, ...extra,
    };
  }

  function layers() {
    const c = COLORS;
    // Area colours fade out as the streets fade in.
    const fade = ["interpolate", ["linear"], ["zoom"], 8, 1, 10.5, 0];
    const appear = ["interpolate", ["linear"], ["zoom"], 8, 0, 9.5, 1];
    const hovered = ["boolean", ["feature-state", "hover"], false];
    const picked = ["boolean", ["feature-state", "picked"], false];
    const text = {
      "text-color": c.text, "text-halo-color": c.halo, "text-halo-width": 1.6,
    };
    const font = ["Noto Sans Regular"];

    return [
      {
        id: "ocean", type: "background",
        paint: {
          // Up close, the real coastline comes from the street tiles.
          "background-color":
            ["interpolate", ["linear"], ["zoom"], 8, c.ocean, 9, c.land],
        },
      },
      {
        id: "graticule", type: "line", source: "graticule", maxzoom: 7,
        paint: { "line-color": c.grid, "line-width": 0.8 },
      },
      {
        id: "countries-land", type: "fill", source: "countries",
        paint: { "fill-color": c.land, "fill-opacity": fade },
      },
      {
        id: "countries", type: "fill", source: "countries",
        paint: {
          "fill-color": countryColor(), "fill-opacity": countryOpacity(),
        },
      },
      {
        id: "regions", type: "fill", source: "regions",
        paint: { "fill-color": fillColor(), "fill-opacity": fade },
      },
      detail("parks", "park", "fill", {
        "fill-color": c.park, "fill-opacity": appear,
      }),
      detail("water", "water", "fill", {
        "fill-color": c.ocean, "fill-opacity": appear,
      }),
      detail("buildings", "building", "fill", {
        "fill-color": c.building, "fill-outline-color": c.road,
      }, { minzoom: 13, maxzoom: 15 }),
      detail("roads", "transportation", "line", {
        "line-color": c.road, "line-opacity": appear,
        "line-width": ["interpolate", ["exponential", 1.6], ["zoom"],
          8, ["match", ["get", "class"], ["motorway", "trunk"], 1, 0.4],
          16, ["match", ["get", "class"],
            ["motorway", "trunk", "primary"], 12,
            ["secondary", "tertiary"], 8, 4]],
      }, {
        filter: ["!", ["in", ["get", "class"],
          ["literal", ["rail", "transit", "ferry", "pier"]]]],
        layout: { "line-cap": "round", "line-join": "round" },
      }),
      {
        id: "country-lines", type: "line", source: "countries",
        paint: {
          "line-color": ["case", hovered, c.outline, c.border],
          "line-width": ["case", hovered, 2, 0.6],
          "line-opacity": fade,
        },
      },
      {
        id: "region-lines", type: "line", source: "regions",
        paint: {
          "line-color": ["case", ["any", picked, hovered], c.outline, c.border],
          "line-width": ["case", ["any", picked, hovered], 2, 0.7],
          "line-opacity":
            ["interpolate", ["linear"], ["zoom"], 9, 1, 11, 0.25],
        },
      },
      detail("street-names", "transportation_name", "symbol", {
        ...text, "text-color": c.text, "text-opacity": 0.65,
      }, {
        minzoom: 14,
        layout: {
          "symbol-placement": "line", "text-size": 11, "text-font": font,
          "text-field": ["coalesce", ["get", "name"], ""],
        },
      }),
      detail("buildings-3d", "building", "fill-extrusion", {
        "fill-extrusion-color": c.building,
        "fill-extrusion-height": ["coalesce", ["get", "render_height"], 8],
        "fill-extrusion-base": ["coalesce", ["get", "render_min_height"], 0],
        "fill-extrusion-opacity": 0.85,
      }, { minzoom: 15 }),
      {
        id: "beacon", type: "fill-extrusion", source: "beacon", minzoom: 13,
        paint: {
          "fill-extrusion-color": c.pin, "fill-extrusion-height": 140,
          "fill-extrusion-opacity": 0.9,
        },
      },
      {
        id: "circle-area", type: "fill", source: "circle",
        paint: { "fill-color": c.pin, "fill-opacity": 0.14 },
      },
      {
        id: "circle-line", type: "line", source: "circle",
        paint: { "line-color": c.pin, "line-width": 2.5 },
      },
      {
        // Every office of the audience, even the ones without a pin: close
        // together they add up, like city lights from space.
        id: "lights", type: "circle", source: "lights", maxzoom: 9,
        paint: {
          "circle-color": c.pin, "circle-blur": 1,
          "circle-radius": ["interpolate", ["linear"], ["zoom"], 1, 7, 8, 24],
          // Softer than with a few offices: thousands overlap in big cities.
          "circle-opacity":
            ["interpolate", ["linear"], ["zoom"], 1, 0.4, 6, 0.2, 9, 0],
        },
      },
      {
        id: "specks", type: "circle", source: "lights", maxzoom: 7,
        paint: {
          "circle-color": c.core,
          "circle-radius": ["interpolate", ["linear"], ["zoom"], 1, 0.7, 6, 1.6],
          "circle-opacity": ["interpolate", ["linear"], ["zoom"], 5, 0.8, 7, 0],
        },
      },
      {
        id: "pins", type: "circle", source: "pins",
        paint: {
          "circle-color":
            ["interpolate", ["linear"], ["zoom"], 3, c.core, 7, c.pin],
          "circle-stroke-color":
            ["case", ["any", picked, hovered], c.outline, c.ocean],
          "circle-radius": ["interpolate", ["linear"], ["zoom"],
            1, 1.1, 5, 2.4, 9, 5,
            13, ["case", ["any", picked, hovered], 13, 8]],
          "circle-stroke-width": ["interpolate", ["linear"], ["zoom"],
            1, 0, 6, 0.8, 12, ["case", ["any", picked, hovered], 3, 2]],
        },
      },
      {
        id: "area-names", type: "symbol", source: "areas", maxzoom: 11.5,
        paint: text,
        layout: {
          "text-field": ["format", ["get", "name"], { "font-scale": 1 },
            "\n", {}, ["to-string", ["get", "contacts"]],
            { "font-scale": 1, "text-color": c.core }],
          "text-font": font, "text-size": 12, "text-padding": 12,
          "text-variable-anchor": ["bottom", "top", "left", "right"],
          "text-radial-offset": 0.5, "text-justify": "auto",
          "symbol-sort-key": ["-", 0, ["get", "contacts"]],
        },
      },
      {
        id: "pin-names", type: "symbol", source: "pins", minzoom: 12.5,
        paint: text,
        layout: {
          "text-field": ["get", "name"], "text-font": font, "text-size": 12,
          "text-anchor": "top", "text-offset": [0, 1], "text-optional": true,
        },
      },
    ];
  }

  // Meridians and parallels, every 15 degrees.
  function graticule() {
    const lines = [];
    for (let lng = -180; lng < 180; lng += 15) {
      const line = [];
      for (let lat = -80; lat <= 80; lat += 4) line.push([lng, lat]);
      lines.push(line);
    }
    for (let lat = -75; lat <= 75; lat += 15) {
      const line = [];
      for (let lng = -180; lng <= 180; lng += 4) line.push([lng, lat]);
      lines.push(line);
    }
    return { type: "MultiLineString", coordinates: lines };
  }

  function worldView() {
    const shortest = Math.min(canvas.clientWidth, canvas.clientHeight);
    // Zoom at which the globe nearly fills the shortest side.
    const zoom = Math.log2((1.05 * shortest * Math.PI) / 512);
    return { center: [-22, 22], zoom: Math.max(zoom, 0), pitch: 0, bearing: 0 };
  }

  // Until somebody touches it, the globe turns slowly to show every continent.
  function turn() {
    if (!spinning || map.isMoving()) return;
    const { lng, lat } = map.getCenter();
    map.easeTo({ center: [lng + 6, lat], duration: 3000, easing: (t) => t });
  }

  function startSpin() {
    if (matchMedia("(prefers-reduced-motion: reduce)").matches) return;
    spinning = true;
    map.on("moveend", turn);
  }

  function stopSpin() {
    if (!spinning) return;
    spinning = false;
    map.off("moveend", turn);
    map.stop();
  }

  function addFile(tag, props) {
    return new Promise((resolve, reject) => {
      const file = el(tag, props);
      file.onload = resolve;
      file.onerror = () => reject(new Error("The map could not be loaded."));
      document.head.append(file);
    });
  }

  async function createMap() {
    // The map library is large, so it is only loaded when the page is opened.
    await Promise.all([
      addFile("link", { rel: "stylesheet", href: "vendor/maplibre-gl.css" }),
      addFile("script", { src: "vendor/maplibre-gl.js" }),
      loadCountries(),
    ]);
    const view = worldView();
    map = new maplibregl.Map({
      container: canvas,
      ...view,
      center: [view.center[0] - 50, view.center[1]],
      maxPitch: 70,
      attributionControl: { compact: true },
      style: {
        version: 8,
        projection: { type: "globe" },
        sky: {
          "sky-color": "#3c3c44",
          "atmosphere-blend": ["interpolate", ["linear"], ["zoom"], 0, 0.7, 5, 0],
        },
        glyphs: TILES + "/fonts/{fontstack}/{range}.pbf",
        sources: {
          streets: { type: "vector", url: TILES + "/planet" },
          countries: {
            type: "geojson", data: countries, promoteId: "code",
            attribution: "Natural Earth",
          },
          regions: { type: "geojson", data: empty, promoteId: "code" },
          graticule: { type: "geojson", data: graticule() },
          areas: { type: "geojson", data: empty },
          circle: { type: "geojson", data: empty },
          beacon: { type: "geojson", data: empty },
          pins: { type: "geojson", data: empty, promoteId: "company_id" },
          lights: { type: "geojson", data: empty },
        },
        layers: layers(),
      },
    });
    map.addControl(
      new maplibregl.NavigationControl({ visualizePitch: true }), "top-right"
    );
    map.on("mousedown", startCircle);
    map.on("touchstart", startCircle);
    map.on("mousemove", resizeCircle);
    map.on("touchmove", resizeCircle);
    map.on("mouseup", endCircle);
    map.on("touchend", endCircle);
    // "load" waits for the street tiles; the rest works without them.
    map.once("style.load", () => {
      mapReady = true;
      paintData();
      showPlace(2200);
      startSpin();
    });
    for (const event of ["mousedown", "touchstart", "wheel"]) {
      map.on(event, stopSpin);
    }
    canvas.addEventListener("keydown", stopSpin);
    map.on("click", onClick);
    map.on("mousemove", onMove);
    map.on("mouseout", () => {
      tooltip.hidden = true;
      highlight(null);
    });
  }

  function points(items) {
    return {
      type: "FeatureCollection",
      features: items.map((item) => ({
        type: "Feature",
        properties: item,
        geometry: {
          type: "Point", coordinates: [item.longitude, item.latitude],
        },
      })),
    };
  }

  function paintData() {
    if (!mapReady || !data) return;
    map.getSource("pins").setData(points(data.pins));
    map.getSource("lights").setData({
      type: "FeatureCollection",
      features: (data.lights || []).map((coordinates) => ({
        type: "Feature", properties: {}, geometry: { type: "Point", coordinates },
      })),
    });
    map.getSource("areas").setData(points(data.areas));

    // Colours compare the areas of the list: countries, or a country's
    // regions. Inside a region, its neighbours keep their colours.
    if (place.region || place.circle) return;
    const source = place.country ? "regions" : "countries";
    map.removeFeatureState({ source });
    const largest = Math.max(...data.areas.map((area) => area.contacts), 1);
    for (const area of data.areas) {
      map.setFeatureState(
        { source, id: area.code },
        { share: Math.log1p(area.contacts) / Math.log1p(largest) }
      );
    }
  }

  async function showPlace(duration) {
    if (!mapReady) return;
    const target = place;
    const code = target.country?.code || null;
    let regions = empty;
    if (code) {
      try {
        regions = await loadRegions(code);
      } catch (problem) {
        showError(problem.message);
      }
    }
    if (place !== target) return;

    if (shownCountry !== code) {
      shownCountry = code;
      map.removeFeatureState({ source: "regions" });
      pickedRegion = null;
      map.getSource("regions").setData(regions);
      map.setPaintProperty("countries", "fill-color", countryColor());
      map.setPaintProperty("countries", "fill-opacity", countryOpacity());
      paintData();
    }
    if (pickedRegion) {
      map.setFeatureState({ source: "regions", id: pickedRegion }, { picked: false });
    }
    pickedRegion = target.region?.code || null;
    if (pickedRegion) {
      map.setFeatureState({ source: "regions", id: pickedRegion }, { picked: true });
    }

    drawCircle(target.circle);
    const flat = { pitch: 0, bearing: 0 };
    if (target.city) {
      frame(data?.pins.map((pin) => [pin.longitude, pin.latitude]), 90, 14);
      return;
    }
    if (target.circle) {
      const { longitude, latitude, radius_km } = target.circle;
      const shape = circleShape([longitude, latitude], radius_km);
      frame(shape.geometry.coordinates[0], 70, 14);
      return;
    }
    if (!code) {
      map.flyTo({ ...worldView(), ...(duration && { duration }) });
      return;
    }
    const area = target.region
      ? regions.features.find((f) => f.properties.code === target.region.code)
      : countries.features.find((f) => f.properties.code === code);
    if (area) {
      const [west, south, east, north] = area.properties.bbox;
      map.fitBounds([[west, south], [east, north]], { padding: 50, maxZoom: 11, ...flat });
    }
  }

  function frame(coordinates, padding, maxZoom) {
    if (!coordinates?.length) return;
    const bounds = new maplibregl.LngLatBounds();
    for (const coordinate of coordinates) bounds.extend(coordinate);
    map.fitBounds(bounds, { padding, maxZoom, pitch: 0, bearing: 0 });
  }

  // Hover and selection.

  const hover = { area: null, pin: null };

  function setHover(kind, source, id) {
    const previous = hover[kind];
    if (previous?.id === id && previous?.source === source) return;
    if (previous) map.setFeatureState(previous, { hover: false });
    hover[kind] = id == null ? null : { source, id };
    if (hover[kind]) map.setFeatureState(hover[kind], { hover: true });
  }

  function highlight(areaCode, pinId = null, source) {
    if (!mapReady) return;
    source ??= place.country ? "regions" : "countries";
    setHover("area", source, areaCode);
    setHover("pin", "pins", pinId);
  }

  let selectedPin = null;

  function selectPin(id) {
    if (!mapReady) return;
    if (selectedPin !== null) {
      map.setFeatureState({ source: "pins", id: selectedPin }, { picked: false });
    }
    selectedPin = id;
    if (id !== null) {
      map.setFeatureState({ source: "pins", id }, { picked: true });
    }
  }

  function featureAt(point) {
    const { x, y } = point;
    if (place.region || place.circle) {
      const near = [[x - 5, y - 5], [x + 5, y + 5]];
      const [pin] = map.queryRenderedFeatures(near, { layers: ["pins"] });
      if (pin) return { kind: "pin", feature: pin };
    }
    const layerIds = place.country ? ["regions", "countries"] : ["countries"];
    for (const id of layerIds) {
      const [feature] = map.queryRenderedFeatures(point, { layers: [id] });
      if (feature) return { kind: id, feature };
    }
    return null;
  }

  function onClick(event) {
    if (drawing || performance.now() < ignoreClicksUntil) return;
    if (placing) {
      choosePoint(event.lngLat).catch((problem) =>
        placing?.onPoint(problem.message, false)
      );
      return;
    }
    const hit = featureAt(event.point);
    if (!hit) return;
    const { properties } = hit.feature;
    if (hit.kind === "pin") {
      openCompany(properties.company_id);
    } else if (hit.kind === "regions") {
      if (properties.code === place.region?.code) return;
      go({ ...place, region: toPlace(hit.feature), city: null });
    } else if (properties.code !== place.country?.code) {
      go({ ...WORLD, country: toPlace(hit.feature) });
    }
  }

  function onMove(event) {
    if (placing || drawing) {
      tooltip.hidden = true;
      highlight(null);
      return;
    }
    const hit = featureAt(event.point);
    map.getCanvas().style.cursor = hit ? "pointer" : "";
    if (!hit) {
      tooltip.hidden = true;
      highlight(null);
      return;
    }
    const { properties } = hit.feature;
    let note;
    if (hit.kind === "pin") {
      highlight(null, properties.company_id);
      note = properties.industry + ", " +
        plural(properties.contacts, "contact", "contacts");
    } else {
      highlight(properties.code, null, hit.kind);
      const isListed = !place.region && !place.circle &&
        hit.kind === (place.country ? "regions" : "countries");
      const area = data?.areas.find((item) => item.code === properties.code);
      if (isListed) {
        note = area
          ? plural(area.contacts, "contact", "contacts") + " at " +
            plural(area.companies, "company", "companies")
          : "No companies yet";
      }
    }
    tooltip.replaceChildren(
      el("strong", {}, properties.name), note ? el("span", {}, note) : ""
    );
    tooltip.hidden = false;
    const flip = event.point.x > canvas.clientWidth - 220;
    tooltip.style.transform =
      "translate(" + event.point.x + "px," + event.point.y + "px)" +
      (flip ? " translate(calc(-100% - 14px), 14px)" : " translate(14px, 14px)");
  }

  // ----------------------------------------------------------------- Start

  async function open() {
    answers.clear();
    load();
    loadCampaigns();
    if (started) {
      refreshFunnel();
      map?.resize();
      return;
    }
    started = true;
    followCampaign(null);
    window.ReconFunnel.keepFresh(root, refreshFunnel);
    try {
      await createMap();
    } catch {
      // The lists and the campaigns keep working without the drawing.
      showNotice(
        "This browser could not draw the map. You can still browse the list."
      );
    }
  }

  window.addEventListener("recon:navigate", (event) => {
    if (event.detail.page === "map") open();
  });
  if (!root.hidden) open();
})();
