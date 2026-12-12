# Recon frontend

The frontend uses plain HTML, CSS and JavaScript.
It communicates with the FastAPI application through
same-origin requests to the /api endpoints.

## Structure

- index.html: application shell and module navigation.
- styles.css: shared design system and dashboard styles.
- contacts.css: contact table, editing drawer and notifications.
- pipeline.css: pipeline board columns and deal cards.
- js/app.js: navigation, theme and command palette.
- js/dashboard.js: cross-module dashboard and API integration.
- js/charts.js: interactive chart rendering.
- js/contacts.js: contact management and reachability.
- js/pipeline.js: pipeline board (move deals between stages, history and metrics).
- vendor/: locally bundled third-party dependencies.

## Third-party dependencies

| Library | Version | License | Purpose |
|---|---|---|---|
| Apache ECharts | 6.1.0 | Apache-2.0 | Interactive dashboard charts |
| Tabulator | 6.3.1 | MIT | Data tables, filtering, sorting and pagination |

Upstream projects:

- https://github.com/apache/echarts
- https://github.com/olifolkerd/tabulator

The distributed JavaScript and CSS assets are stored in
vendor/ to avoid runtime CDN dependencies.

Original license and notice files are retained alongside
the distributed assets.

No Node.js installation or frontend build step is required.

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

The public deployment is intended for fictional demonstration
data only and has no authentication or tenant isolation.

See the main README for architecture, public URLs,
deployment instructions and costs.
