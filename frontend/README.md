# Recon frontend

The frontend uses plain HTML, CSS and JavaScript.
It communicates with the FastAPI application through
same-origin requests to the /api endpoints.

## Structure

- index.html: application shell and module navigation.
- styles.css: shared design system and dashboard styles.
- contacts.css: contact table, editing drawer and notifications.
- js/app.js: navigation, theme and command palette.
- js/dashboard.js: cross-module dashboard and API integration.
- js/charts.js: interactive chart rendering.
- js/contacts.js: contact management and reachability.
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

The dashboard displays unavailable metrics explicitly
until the corresponding API endpoints are integrated.

Contact ownership, cross-module deletion and outreach
eligibility require coordination with the other modules.

Same-origin frontend serving has been validated locally
with FastAPI and Docker Compose. The infrastructure
changes are pending integration into the shared branch.
