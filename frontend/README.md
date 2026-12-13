# Recon frontend

The frontend uses plain HTML, CSS and JavaScript.
It communicates with the FastAPI application through
same-origin requests to the /api endpoints.

## Structure

- index.html: application shell and module navigation.
- styles.css: shared design system and dashboard styles.
- contacts.css: contact table, editing drawer and notifications.
- pipeline.css: pipeline board columns and deal cards.
- map.css: map page, place panel, funnel band and campaign dialog.
- js/app.js: navigation, theme and command palette.
- js/dashboard.js: cross-module dashboard and API integration.
- js/funnel.js: sales funnel shared by the map, the overview and the pipeline page.
- js/charts.js: interactive chart rendering.
- js/contacts.js: contact management and reachability.
- js/pipeline.js: pipeline board (move deals between stages, history and metrics).
- js/map.js: world map (country, region, city, circles and offices), search, filters,
  campaigns and simulated replies.
- fonts/: Schibsted Grotesk, the typeface of the whole application.
- geo/: country and region boundaries, one file of regions per country.
- vendor/: locally bundled third-party dependencies.

## Third-party dependencies

| Library | Version | License | Purpose |
|---|---|---|---|
| Apache ECharts | 6.1.0 | Apache-2.0 | Interactive dashboard charts |
| Tabulator | 6.3.1 | MIT | Data tables, filtering, sorting and pagination |
| MapLibre GL JS | 5.24.1 | BSD-3-Clause | Globe and maps |
| Schibsted Grotesk | 5 (Fontsource) | OFL-1.1 | Typeface |

The boundaries in geo/ are simplified from Natural Earth (public domain).
Streets and map labels are downloaded by the browser from OpenFreeMap
(OpenStreetMap data, no key needed) when the map is used. Without that
service, the boundaries, offices, lists and campaigns still work.

Upstream projects:

- https://github.com/apache/echarts
- https://github.com/olifolkerd/tabulator
- https://github.com/maplibre/maplibre-gl-js

The distributed JavaScript and CSS assets are stored in
vendor/ so that no library is loaded from a CDN.

Original license and notice files are retained alongside
the distributed assets.

No Node.js installation or frontend build step is required.

## Visual design

Swiss style: white (or black) surfaces, thin rules instead of boxes, one typeface and one
accent colour. Orange always means leads: use `--accent` for them and for the main action
of the map, and `--primary` for every other button. The map is always the Earth at night,
in both themes.

## Features

- Hash-based module navigation.
- Light and dark themes.
- Keyboard-accessible command palette (Ctrl+K).
- Dashboard using actual API data.
- Contacts CRUD and reachability metrics.
- Contact opt-out.
- Search, filters, sorting and pagination.
- Contact creation and editing through a lateral drawer.
- CSV export of filtered contacts.
- Responsive layout and reduced-motion support.

## Integration status

All seven modules are integrated with the frontend and
the shared database.

Docker Compose runs separate FastAPI and nginx containers.
nginx serves static assets and proxies API and OpenAPI requests.

Local development uses SQLite with a persistent Docker volume.
The Azure deployment uses Azure SQL Database through SQLAlchemy
and Microsoft ODBC Driver 18.

Contacts support ownership, opt-out and cascade deletion.
Outreach drafts cannot be generated for opted-out contacts.

Both container images are built and published to Azure
Container Registry by GitHub Actions.

All seven modules have been validated locally and in Azure,
including cloud sourcing imports and cross-module operations.

The public deployment is intended for demonstration data only
(fictional people, and real companies from Wikidata) and has no
authentication or tenant isolation.

With about 100,000 companies, the pages never load every row:
Companies and Contacts ask the server for one page at a time,
company and contact pickers search as you type
(`Recon.finder` in `js/app.js`), the overview uses
`/api/companies/summary`, and the map draws every office from
`/api/territory/lights` but only details up to 2,000 of them.

See the main README for architecture, public URLs,
deployment instructions and costs.
