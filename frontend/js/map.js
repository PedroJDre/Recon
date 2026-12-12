(function () {
  const root = document.getElementById("map");
  if (!root) {
    return;
  }

  const API = "/api/territory";
  const TILES = "https://tiles.openfreemap.org";
  // Same limit as MAX_RECIPIENTS in campaigns/service.py.
  const MAX_RECIPIENTS = 500;

  const THEMES = {
    light: {
      ocean: "#d3ddec", land: "#f7f8fb", border: "#b3bfd1",
      ramp: ["#dfe0fb", "#8b8ee6", "#3b3da6"], outline: "#24267f",
      road: "#d5dbe6", building: "#e9ecf3", park: "#e2eee5",
      text: "#182133", halo: "#ffffff", pin: "#f2711c", pinEdge: "#ffffff",
      sky: "#c9d6f3", glow: 0.35,
    },
    dark: {
      ocean: "#0b1322", land: "#1c2637", border: "#3a4960",
      ramp: ["#2b3169", "#5a60c9", "#aeb2ff"], outline: "#e6eaf2",
      road: "#33415a", building: "#232f43", park: "#1b3030",
      text: "#eef1f8", halo: "#0b1322", pin: "#ff9a4d", pinEdge: "#141c2b",
      sky: "#1a2a52", glow: 0.8,
    },
  };

  // The place being looked at. Null means "everywhere".
  let place = { country: null, region: null, city: null };
  let filters = { industry: "", size_range: "", job_title: "" };
  let data = null;
  let countries = null;
  const regionFiles = new Map();

  let map = null;
  let mapReady = false;
  let started = false;
  let placing = null; // Set while the user chooses where an office is.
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
      ...filters,
    };
    return Object.fromEntries(
      Object.entries(fields).filter(([, value]) => value)
    );
  }

  function placeName() {
    return place.city || place.region?.name || place.country?.name || "World";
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
    el("span", {}, "Office")
  );
  const stage = el(
    "div", { class: "map-stage" }, canvas, legend, tooltip, notice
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

  const browse = [
    el("header", { class: "map-header" }, crumbs, heading, summary),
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
      ["World", { country: null, region: null, city: null }],
      place.country &&
        [place.country.name, { country: place.country, region: null, city: null }],
      place.region && [place.region.name, { ...place, city: null }],
    ].filter(Boolean);
    const depth = place.city ? 3 : place.region ? 2 : place.country ? 1 : 0;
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

  function listSection(name, rows) {
    return el(
      "section",
      {},
      el(
        "header",
        { class: "map-list-heading" },
        el("h3", {}, name),
        el("span", {}, "Contacts")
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
        el("p", {}, "No company in " + placeName() + " matches these filters."),
        el("button", { type: "button", onclick: clearFilters }, "Clear filters")
      );
    }
    const hint = data.unlocated
      ? "Place a company to start."
      : "Companies show up here once they have a location.";
    return el(
      "div",
      { class: "map-empty" },
      el("p", {}, "No companies in " + placeName() + " yet. " + hint)
    );
  }

  function renderBrowse() {
    renderCrumbs();
    heading.textContent = placeName();
    summary.textContent =
      plural(data.contacts, "contact", "contacts") + " at " +
      plural(data.companies, "company", "companies") + ". " +
      data.reachable.toLocaleString("en-US") + " can be emailed.";

    fillOptions(industry.select, data.industries);
    industry.select.value = filters.industry;
    fillOptions(size.select, data.size_ranges);
    size.select.value = filters.size_range;

    const sections = [];
    if (data.companies === 0) sections.push(emptyState());
    if (data.areas.length) {
      const name = place.region ? "Cities" : place.country ? "Regions" : "Countries";
      const largest = data.areas[0].contacts;
      sections.push(
        listSection(name, data.areas.map((area) => areaRow(area, largest)))
      );
    }
    if (place.region && data.pins.length) {
      const pins = [...data.pins].sort((a, b) => a.name.localeCompare(b.name));
      sections.push(listSection("Companies", pins.map(companyRow)));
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

  function backButton(label = "Back to " + placeName()) {
    return el(
      "button", { type: "button", class: "map-back", onclick: showBrowse }, label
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
      map.flyTo({
        center: [location.longitude, location.latitude],
        zoom: Math.max(map.getZoom(), 14),
      });
    }
  }

  // ------------------------------------------- Panel: placing a company

  function stopPlacing() {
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
            showBrowse();
            go({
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
    current.marker ??= new maplibregl.Marker({ color: colors().pin });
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
            onclick: () => showCampaignArea(campaign),
          },
          el("span", { class: "map-row-name" }, campaign.name),
          el("span", { class: "map-row-note" }, campaign.place),
          el("span", { class: "map-row-count" }, String(campaign.drafts))
        )
      )
    );
  }

  async function showCampaignArea({ audience: saved }) {
    try {
      const find = (file, code) =>
        toPlace(file.features.find((f) => f.properties.code === code));
      const target = { country: null, region: null, city: saved.city };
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
      "h2", { id: "campaign-title" }, "New campaign in " + placeName()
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
            });
            showCreated(campaign);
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
          ". Nothing is sent."
      ),
      el("label", {}, "Campaign name", name),
      el("label", {}, "Sender", sender),
      el("label", {}, "Template", template),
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
          " are ready to review in Outreach. Nothing has been sent."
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
    if (!place.country) go({ country: next, region: null, city: null });
    else if (!place.region) go({ ...place, region: next });
    else go({ ...place, city: area.name });
  }

  async function go(target) {
    place = target;
    if (panel.firstChild !== browse[0]) showBrowse();
    results.scrollTop = 0;
    await Promise.all([load(), showPlace()]);
    // A city has no boundary of its own: frame its offices instead.
    if (place === target && place.city) flyToPins();
  }

  async function load() {
    const current = ++latestLoad;
    try {
      const query = new URLSearchParams(audience());
      const result = await request(API + "/?" + query);
      if (current !== latestLoad) return;
      data = result;
      showError("");
      renderBrowse();
      paintData();
    } catch (problem) {
      if (current === latestLoad) showError(problem.message);
    }
  }

  // ------------------------------------------------------------------- Map

  function colors() {
    return THEMES[document.documentElement.dataset.theme] || THEMES.light;
  }

  const empty = { type: "FeatureCollection", features: [] };

  // The open country is drawn by its regions, so its own colour is hidden.
  function countryColor(c) {
    return ["case", ["==", ["get", "code"], shownCountry], c.land, fillColor(c)];
  }

  // With a country open, the others step back.
  function countryOpacity() {
    const strength = shownCountry ? 0.3 : 1;
    return ["interpolate", ["linear"], ["zoom"], 8, strength, 10.5, 0];
  }

  function fillColor(c) {
    return [
      "case",
      ["==", ["feature-state", "share"], null], c.land,
      ["interpolate", ["linear"], ["feature-state", "share"],
        0, c.ramp[0], 0.5, c.ramp[1], 1, c.ramp[2]],
    ];
  }

  function detail(id, sourceLayer, type, paint, extra = {}) {
    return {
      id, type, paint, source: "streets", "source-layer": sourceLayer,
      minzoom: 8, ...extra,
    };
  }

  function layers() {
    const c = colors();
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
        id: "countries-land", type: "fill", source: "countries",
        paint: { "fill-color": c.land, "fill-opacity": fade },
      },
      {
        id: "countries", type: "fill", source: "countries",
        paint: {
          "fill-color": countryColor(c), "fill-opacity": countryOpacity(),
        },
      },
      {
        id: "regions", type: "fill", source: "regions",
        paint: { "fill-color": fillColor(c), "fill-opacity": fade },
      },
      detail("parks", "park", "fill", {
        "fill-color": c.park, "fill-opacity": appear,
      }),
      detail("water", "water", "fill", {
        "fill-color": c.ocean, "fill-opacity": appear,
      }),
      detail("buildings", "building", "fill", {
        "fill-color": c.building, "fill-outline-color": c.road,
      }, { minzoom: 13 }),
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
      {
        id: "pins", type: "circle", source: "pins",
        paint: {
          "circle-color": c.pin,
          "circle-stroke-color":
            ["case", ["any", picked, hovered], c.outline, c.pinEdge],
          "circle-radius": ["interpolate", ["linear"], ["zoom"],
            1, 1.8, 5, 3, 9, 5,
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
            "\n", {}, ["to-string", ["get", "contacts"]], { "font-scale": 0.9 }],
          "text-font": font, "text-size": 13, "text-padding": 6,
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

  function sky() {
    return {
      "sky-color": colors().sky,
      "atmosphere-blend": ["interpolate", ["linear"], ["zoom"], 0, colors().glow, 5, 0],
    };
  }

  function worldView() {
    const shortest = Math.min(canvas.clientWidth, canvas.clientHeight);
    // Zoom at which the globe nearly fills the shortest side.
    const zoom = Math.log2((1.05 * shortest * Math.PI) / 512);
    return { center: [-22, 22], zoom: Math.max(zoom, 0), pitch: 0, bearing: 0 };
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
      maxPitch: 0,
      dragRotate: false,
      attributionControl: { compact: true },
      style: {
        version: 8,
        projection: { type: "globe" },
        sky: sky(),
        glyphs: TILES + "/fonts/{fontstack}/{range}.pbf",
        sources: {
          streets: { type: "vector", url: TILES + "/planet" },
          countries: {
            type: "geojson", data: countries, promoteId: "code",
            attribution: "Natural Earth",
          },
          regions: { type: "geojson", data: empty, promoteId: "code" },
          areas: { type: "geojson", data: empty },
          pins: { type: "geojson", data: empty, promoteId: "company_id" },
        },
        layers: layers(),
      },
    });
    map.touchZoomRotate.disableRotation();
    map.addControl(
      new maplibregl.NavigationControl({ showCompass: false }), "top-right"
    );
    // "load" waits for the street tiles; the rest works without them.
    map.once("style.load", () => {
      mapReady = true;
      paintData();
      showPlace(2200);
    });
    map.on("click", onClick);
    map.on("mousemove", onMove);
    map.on("mouseout", () => {
      tooltip.hidden = true;
      highlight(null);
    });
    new MutationObserver(repaintTheme).observe(document.documentElement, {
      attributes: true, attributeFilter: ["data-theme"],
    });
  }

  function repaintTheme() {
    for (const layer of layers()) {
      for (const [name, value] of Object.entries(layer.paint)) {
        map.setPaintProperty(layer.id, name, value);
      }
    }
    map.setSky(sky());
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
    map.getSource("areas").setData(points(data.areas));

    // Colours compare the areas of the list: countries, or a country's
    // regions. Inside a region, its neighbours keep their colours.
    if (place.region) return;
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
      map.setPaintProperty("countries", "fill-color", countryColor(colors()));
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

    if (target.city) return;
    if (!code) {
      map.flyTo({ ...worldView(), ...(duration && { duration }) });
      return;
    }
    const area = target.region
      ? regions.features.find((f) => f.properties.code === target.region.code)
      : countries.features.find((f) => f.properties.code === code);
    if (area) {
      const [west, south, east, north] = area.properties.bbox;
      map.fitBounds([[west, south], [east, north]], { padding: 50, maxZoom: 11 });
    }
  }

  function flyToPins() {
    if (!mapReady || !data?.pins.length) return;
    const bounds = new maplibregl.LngLatBounds();
    for (const pin of data.pins) bounds.extend([pin.longitude, pin.latitude]);
    map.fitBounds(bounds, { padding: 90, maxZoom: 14 });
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
    if (place.region) {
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
      go({ country: toPlace(hit.feature), region: null, city: null });
    }
  }

  function onMove(event) {
    if (placing) {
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
      const isListed = !place.region &&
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
    load();
    loadCampaigns();
    if (started) {
      map?.resize();
      return;
    }
    started = true;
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
