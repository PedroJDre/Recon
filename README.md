# Recon

Group project, Software Management & Development, IE University.

## Theme

Recon is a B2B prospecting and revenue forecasting tool. A sales team uses it to
find companies and contacts, score how well they fit, draft outreach and track
each deal. Each deal has a monetary value, and Recon calculates the expected
revenue from its stage in the pipeline.

## Team

| Member | Module | Shared job |
|---|---|---|
| Taha | `companies` | Database |
| Pau | `contacts` | Frontend shell and dashboard |
| Killian | `enrichment` and `users` | Code review |
| Lucrezia | `outreach` | Containers and configuration, Cloud deployment |
| Pedro | `pipeline` | Continuous integration |
| Taymour | `sourcing` | Documentation and board |

## Modules

1. `companies` (#1): store, search and import companies.
2. `contacts` (#2): people at those companies, including GDPR delete.
3. `enrichment` (#3): score how well each lead fits the ideal customer profile.
4. `outreach` (#4): email templates and personalised drafts. It does not send emails.
5. `pipeline` (#5): deal values, stages, history, sales funnel and expected revenue.
6. `sourcing` (#6): data sources, and a sync job that brings in company and contact data.
7. `users` (#7): who uses the application, and which data belongs to whom.
8. `territory`: where each company's office is, and the figures behind the map.
9. `campaigns`: one draft and one deal per person in an area of the map. It does not
   send emails.

**Cross-module feature:** a dashboard that combines company count, reachable
contacts, top fit scores, pipeline stages and expected revenue.

## Structure

Recon uses a single FastAPI application with a separate router for each module.
All modules share one database. Recon uses SQLite locally and Azure SQL Database
in production.
The health check is available at `GET /api/health`.

Code for each module goes in `src/recon/<module>/`, and its tests go in
`tests/<module>/`. Each module has `models.py`, `schemas.py`, `repository.py`,
`service.py` and `api.py`. `sourcing` also has `sync.py` and `providers/`.

### Architecture

```mermaid
flowchart LR
    UI["Web frontend"] -->|"HTTP /api/..."| API["FastAPI app<br/>main.py"]
    API --> M
    subgraph M["Modules"]
        direction TB
        sourcing -->|sync| companies
        sourcing -->|sync| contacts
        contacts --> companies
        enrichment --> contacts
        outreach --> contacts
        pipeline -.->|contact_id| contacts
        territory --> companies
        territory --> contacts
        campaigns --> territory
        campaigns --> outreach
        campaigns --> pipeline
        users
    end
    M --> DB[("Shared database<br/>SQLite locally, Azure SQL in production")]
```

The arrows between modules show the main calls to another module's `service.py`.
The dotted arrow is a foreign key only. Every request follows the same path inside a
module: `api.py` → `service.py` → `repository.py` → `models.py` → database.
`sourcing` loads data through a provider (`providers/mock.py` reads the sample
files in `data/fixtures/sourcing/`), and any real data provider can be added as
another class with the same two methods.

## Getting started

### Requirements

- Python 3.14
- uv
- Git

### Installation

Clone the repository and install the dependencies:

```bash
git clone https://github.com/PedroJDre/Recon.git
cd Recon
uv sync --locked
```

### Run the application

```bash
uv run fastapi dev src/recon/main.py
```

The SQLite database (`recon.db`) and the tables for the registered modules
are created automatically on startup.

- Swagger UI: http://127.0.0.1:8000/docs
- Health check: http://127.0.0.1:8000/api/health

Use Swagger UI to create and list records through the module endpoints.

The [local fixture](data/fixtures/territory/README.md) contains about 100,000
real companies from 203 countries plus fictional samples. The
[production dataset](#cloud-demonstration-dataset) is smaller. To populate
the local map, run the seed command.

```bash
uv run python -m recon.territory.seed
```

It can run again safely: it only adds what is missing. Locally it takes under a
minute. The real companies (name, website, industry, country, headquarters and,
when known, employees) come from [Wikidata](https://www.wikidata.org), which is
CC0: free to use for anything. The people at those companies are **invented**:
their emails end in `example.com`, so nobody real can be reached. Companies
without a known size show `Unknown` instead of an invented one.

With that much data, every page asks the server only for what it shows: tables
come in pages (`skip`, `limit` and an `X-Total-Count` header), counts and scores
are worked out by the database, the map sends up to 2,000 offices with details
plus the coordinates of all of them (`GET /api/territory/lights`), and slow
answers are kept in memory until something changes (`recon/cache.py`).

On the map you can search for a place or a company, go from country to region to city,
or draw a circle, and create a campaign for the people there. They enter the pipeline as
"New", and the funnel on the map, the overview and the pipeline page refreshes every few
seconds. Recon does not send emails, so nobody can answer: **Simulate replies**
(`POST /api/campaigns/{id}/simulate`) moves the campaign's deals forward for demos. Those
stages are invented and stay in the pipeline history.

To stop the application, press `Ctrl+C`.

### Run with Docker Compose

Docker with the Compose plugin is required.

```bash
test -e .env || cp .env.example .env
docker compose up --build
```

- Web application: http://localhost:8000
- API documentation: http://localhost:8001/docs
- API health: http://localhost:8001/api/health
- Proxied health: http://localhost:8000/api/health

Docker Compose runs two services:

- `api`: FastAPI, Python 3.14 and locked dependencies.
- `web`: nginx serving the frontend and proxying API requests.

nginx forwards `/api/` and `/openapi.json` to FastAPI.
SQLite persists in the named `recon_data` volume.

Set `RECON_PORT` and `API_PORT` in `.env` to change the
published ports.

Stop the application with `docker compose down`.
Do not use `docker compose down -v` unless you intend
to permanently delete the stored data.

### Cloud architecture

```mermaid
flowchart TD
    Browser -->|HTTPS| Web
    Client["API client"] -->|HTTPS| API
    subgraph Azure["Azure Container Apps · France Central"]
        Web["recon-web · nginx"]
        API["recon-app · FastAPI"]
        Web -->|HTTPS reverse proxy| API
    end
    API -->|ODBC Driver 18| DB[("Azure SQL Database · recon<br/>Standard S2 · 50 DTUs")]
    GitHub["GitHub Actions"] -->|Build and push| ACR["Azure Container Registry"]
    ACR -->|recon-web image| Web
    ACR -->|recon-app image| API
```

Azure Container Apps supports containerised services,
HTTPS ingress and consumption-based scaling without
managing virtual machines.

### Azure deployment

The [GitHub Actions workflow](.github/workflows/deploy.yml) builds both images
from the same Dockerfiles as [Docker Compose](docker-compose.yml). The API uses
[`Dockerfile`](Dockerfile) and the nginx web service uses
[`frontend/Dockerfile`](frontend/Dockerfile).

- `acrreconlucrezia.azurecr.io/recon-app:<commit-sha>`
- `acrreconlucrezia.azurecr.io/recon-web:<commit-sha>`

The workflow publishes `latest` tags only from main.
Use commit-specific tags for reproducible deployments.

Deployment procedure:

1. Verify subscription, resource group and registry permissions.
2. Build both images through GitHub Actions.
3. Deploy the API with external HTTPS ingress and target port 8000.
4. On `recon-app`, reference an Azure secret for `DATABASE_URL` and set
   `RECON_WARM_UP=no`. This skips the background map and lead scoring queries
   at startup. The API still caches results on demand.
5. Verify the public API `/api/health` endpoint.
6. Deploy the web image with external HTTPS ingress and target port 80.
7. Set `API_UPSTREAM` to the public API HTTPS origin without a trailing slash.
8. Verify the frontend, proxied API, OpenAPI and dashboard.
9. Record the deployed image tags and public URLs.

A merge into main publishes new images, but the Container Apps keep running the
old ones until each is updated. Update the API first and then the web app:

```bash
az containerapp update -n recon-app -g <resource-group> \
  --image acrreconlucrezia.azurecr.io/recon-app:<commit-sha>
az containerapp update -n recon-web -g <resource-group> \
  --image acrreconlucrezia.azurecr.io/recon-web:<commit-sha>
```

New tables and indexes are created when the API starts. **Existing Azure SQL
databases** need the [company Unicode migration](docs/azure-sql-company-unicode.md)
before running the world seed. Startup does not change existing column types.
Keep other writers stopped while seeding.

To load the full map fixture into a new deployment, run the seed below.
It adds missing records, so running it against the current production database
would change the counts reported below.

```bash
az containerapp exec -n recon-app -g <resource-group> \
  --command "uv run --no-sync python -m recon.territory.seed"
```

Use managed identity for registry access where permissions
are available. Otherwise, configure registry credentials
securely in Azure. Never commit secrets.

### Database and security

Recon uses SQLite for local development and Azure SQL
Database for cloud deployment through SQLAlchemy, pyodbc
and Microsoft ODBC Driver 18.

The database connection is configured using DATABASE_URL.
Database credentials must be stored securely in Azure
and must never be committed to the repository.

Local SQLite persistence was validated by recreating
both containers. Cloud database read and write operations
were independently verified against Azure SQL.

nginx verifies the upstream HTTPS certificate using the
system CA bundle, with verification depth set to 3.
This configuration was tested locally against the public
Azure API and returned HTTP 200.

The application has no authentication or tenant isolation.
Use only fictional contacts and sample or open company data in the public
deployment. Never enter real personal data such as names or email addresses.

### Azure resources

| Component | Configuration |
|---|---|
| Platform | Azure Container Apps, Consumption |
| Environment | env-recon-v2 |
| Container Apps region | France Central |
| API Container App | recon-app |
| API startup | `RECON_WARM_UP=no` |
| API compute | 0.5 vCPU, 1 GiB RAM |
| API scaling | 0-1 replicas |
| Web Container App | recon-web |
| Web compute | 0.25 vCPU, 0.5 GiB RAM |
| Web scaling | 0-1 replicas |
| Registry | acrreconlucrezia, Basic |
| Database | Azure SQL Database, recon |
| Database tier | Standard S2, 50 DTUs |
| Database driver | Microsoft ODBC Driver 18 and pyodbc |
| Budget | recon-monthly-budget |
| Budget amount | 15, subscription currency |
| Budget alerts | Email when actual costs reach 50%, 80% and 100% of the budget |

Public endpoints:

- Frontend: https://recon-web.wittycoast-a8bceb3f.francecentral.azurecontainerapps.io
- API: https://recon-app.wittycoast-a8bceb3f.francecentral.azurecontainerapps.io
- API documentation: https://recon-app.wittycoast-a8bceb3f.francecentral.azurecontainerapps.io/docs
- [API health](https://recon-app.wittycoast-a8bceb3f.francecentral.azurecontainerapps.io/api/health) and [health through nginx](https://recon-web.wittycoast-a8bceb3f.francecentral.azurecontainerapps.io/api/health)

### Estimated monthly costs

The estimate uses a **30-day month (720 hours)** and USD retail prices checked
on 14 December 2026. It assumes the database and registry are in **France Central**,
the deployment region [reviewed in PR #79](https://github.com/PedroJDre/Recon/pull/79).
The SQL resource's location has not been independently confirmed.

| Azure service | Pricing basis | Estimated monthly cost (USD) |
|---|---|---:|
| Azure SQL Database Standard S2 (50 DTUs) | [S2 DTUs](https://prices.azure.com/api/retail/prices?$filter=serviceName%20eq%20%27SQL%20Database%27%20and%20armRegionName%20eq%20%27francecentral%27%20and%20skuName%20eq%20%27S2%27) at $3.025/day × 30 | $90.75 |
| Azure Container Registry Basic | [Basic Registry Unit](https://prices.azure.com/api/retail/prices?$filter=serviceName%20eq%20%27Container%20Registry%27%20and%20armRegionName%20eq%20%27francecentral%27%20and%20skuName%20eq%20%27Basic%27) at $0.1666/day × 30 | $5.00 |
| [Container Apps, Consumption](https://azure.microsoft.com/en-us/pricing/details/container-apps/) | Within the monthly subscription grants of 180,000 vCPU-seconds, 360,000 GiB-seconds and 2 million requests | $0.00 |
| [Log Analytics and monitoring](https://azure.microsoft.com/en-us/pricing/details/monitor/) | Within the 5 GB monthly Analytics Logs allowance per billing account | $0.00 |
| **Estimated total** | **30 days with S2 provisioned throughout** | **$95.75** |

The Azure Retail Prices API quotes a daily rate for SQL.
[Azure bills each hour](https://learn.microsoft.com/azure/azure-sql/database/single-database-scale)
at the highest tier and compute size used during that hour, even if the apps
scale to zero. Dividing the daily rate by 24 gives about **$0.12604 per hour**
for S2. That rate applies from the upgrade hour onward. Earlier hours used Basic.

**Actual expenditure** depends on time at each tier, usage, subscription terms
and credits. The estimate assumes no extra storage, retention or data transfer
charges. Check Azure Cost Management for actual costs. The
[budget of 15 in the subscription currency](https://github.com/PedroJDre/Recon/issues/30#issuecomment-7652274639)
triggers alerts and does not cap spending. The billing currency and amount
spent have not been confirmed.

### Azure SQL tier decision

The team evaluated [serverless](https://learn.microsoft.com/azure/azure-sql/database/serverless-tier-overview)
on the professor's recommendation. Pooled SQLAlchemy and pyodbc connections
can keep sessions open and prevent auto-pause. A paused database would also
take time to resume during a demo. The team initially chose **Basic (5 DTUs)**
for its predictable cost.

With the larger production dataset, the team observed DTU saturation and slow
responses on Basic. Upgrading to **Standard S2 (50 DTUs)** increased the
[database capacity](https://learn.microsoft.com/azure/azure-sql/database/resource-limits-dtu-single-databases)
while keeping the same shared Azure SQL database and hourly billing model.

### Deployment status

**Both public Azure Container Apps are operational.** On 14 December 2026,
the frontend and API documentation returned HTTP 200. Both the direct API
and nginx health checks returned HTTP 200 with `{"status":"ok"}`.
[GitHub Actions built and published both images](https://github.com/PedroJDre/Recon/actions/runs/49324285938)
for [`257efff`](https://github.com/PedroJDre/Recon/commit/257efff0a4ac5efb92f9583d101688b67261c0eb).

To check the cross-module feature, open the
[Overview dashboard](https://recon-web.wittycoast-a8bceb3f.francecentral.azurecontainerapps.io/#dashboard)
and select **Refresh data**. The dashboard combines company totals, contact
reachability, top-scoring leads, the sales funnel and expected revenue.
All four data requests succeeded through nginx during the 14 December check.

On 12 December, [Lucrezia's deployment report](https://github.com/PedroJDre/Recon/issues/30#issuecomment-7652274639)
recorded the earlier `424e383` images and confirmed persistence after a restart.
The [team's integration checks](https://github.com/PedroJDre/Recon/issues/30#issuecomment-7651442998)
covered the following areas.

- Both public HTTPS endpoints.
- 16 API endpoints and 14 frontend assets.
- Cross-module read and write operations against Azure SQL.
- Companies, Contacts, Users, Enrichment and Outreach.
- Pipeline stage history and expected revenue.
- Sourcing creation, retrieval and mock provider import.
- Opt-out enforcement and cascade deletion.
- Removal of temporary QA records.
- Upstream TLS verification enabled with depth 3.
- Cloud database persistence after API container restart,
  verified by the deployment owner.

Local checks also covered duplicate prevention, reimport protection and
SQLite persistence after container recreation. At `257efff`, all 179 automated
tests and both Ruff checks passed.

For Milestone 4, submit the link to the commit tagged `m4` and provide a
five-minute recording of the cloud demo as a backup for the live presentation.

### Cloud demonstration dataset

The production snapshot on 14 December 2026 matched the company summary,
contact statistics and territory overview returned by the public API.

| Metric | Validated value |
|---|---:|
| Companies | 79,943 |
| Contacts | 160,435 |
| Company locations | 79,943 |

Companies imported from [Wikidata](https://www.wikidata.org/) (CC0) are
**real organisations**. The sample companies and all generated contacts are
**fictional**. Generated email addresses use subdomains of `example.com`.
The map has one location per company, and the territory overview reported
zero unlocated companies.

### Project management

The team tracks its tasks in the GitHub Project Board:

https://github.com/users/PedroJDre/projects/3

All 15 repository issues were included in the board and were closed by
14 December 2026, including [#30 on Azure deployment and costs](https://github.com/PedroJDre/Recon/issues/30).

### Code quality and tests

Run the following checks before opening a pull request:

```bash
uv run ruff check
uv run ruff format --check
uv run pytest
```

## Conventions and team rules

### Stack

Python 3.14 with `uv`, FastAPI, Pydantic and SQLAlchemy 2. SQLite for local
development, with the database URL configured through an environment variable. pytest for tests and Ruff for linting. The frontend is plain HTML
and JavaScript in `frontend/`, with one file per module.

### Module structure

Each module lives in `src/recon/<module>/` with the same five files:

| File | Purpose |
|---|---|
| `models.py` | Database table |
| `schemas.py` | API input and output, with validation |
| `repository.py` | Database reads and writes |
| `service.py` | Business rules and calculations |
| `api.py` | Endpoints |

Calls flow `api → service → repository → models`. A module only uses another
module through its `service.py`. Tests go in `tests/<module>/`.

### Naming and API

- Tables are plural snake_case (`data_sources`), table classes end in `Row`
  (`DataSourceRow`), and schemas are `New<Entity>` and `<Entity>Out`.
- Routes live under `/api/<module>/`: `POST` creates, `GET` lists.
- Status codes: `201` created, `404` not found, `409` duplicate, `422` invalid.

### Data

- Money is `Decimal` in Python and `Numeric(12, 2)` in the database, never
  `float`. Amounts are in euros.
- Dates are stored in UTC and returned in ISO 8601.
- Tables that hold a user's data have a `user_id` foreign key to `users.id`.
- Contacts are fictional (Faker, `@example.com`). Company data comes from
  People Data Labs under CC BY 4.0, and the map's real companies from Wikidata
  under CC0 (`data/fixtures/territory/world_companies.csv.gz`).

### Workflow

- Every task is an issue on the project board, assigned to one person.
- `main` is protected. Work on a short-lived branch (`feature/…`, `fix/…`,
  `docs/…`) and pull `main` into it often.
- Keep pull requests small, describe how to test them, and link the issue
  (`Closes #6` or `Part of #6`).
- Every pull request is approved by another member before merging. Merge with
  a merge commit, then delete the branch.
- Ruff and the tests must pass before merging.
- Commit messages are short and in the imperative ("Add DataSource table").
- Mention it in the group chat before editing shared files (`main.py`, `db.py`,
  `pyproject.toml`).
- AI tools are allowed, but every member must be able to explain the code they
  submit. Record AI use in the section below.

## AI disclosure

Claude Code was used for project setup, planning and the code for the project
base. Pedro added that code to the repository and ran the setup commands.
Claude Code did not edit the project base files. It:

- generated the empty folder structure, based on the team's architecture document
  and the assignment brief;
- proposed which member takes each module (the shared jobs come from the team's
  previous README) and drafted each member's instructions and the Milestone 1 and
  2 plan;
- wrote the first version of this README and the module issues (#1 to #7);
- proposed and tested `pyproject.toml`, `.python-version` and the code in
  `src/recon/main.py` for the project base (#9), explained each step and
  reviewed the results;
- drafted the README updates for the project base, including this disclosure.

The `.gitignore` was copied from a course lab repository.

Prompts, summarised: create an empty repository called Recon from the architecture
document, invite the team and give each member clear instructions; follow the
assignment brief; plan for the Milestone 1 and 2 deadline. After the theme was
approved, Claude Code was asked to go ahead with the issues and this README.

For the project base, the prompts asked Claude Code to guide Pedro one step at a
time in simple Spanish, provide and explain the code without editing the files,
and review each step before moving on. Pedro also asked for the full text of this
disclosure to paste into the README.

Add later AI use here: the tool, what it was used for, and the prompts.

- Gemini was used by Lucrezia to implement the `drafts` feature and unit/endpoint tests for `outreach`, configure `DATABASE_URL` via environment variables in `db.py`, and write `Dockerfile`, `docker-compose.yml`, and `.env.example`. Prompts asked for step-by-step guidance, Ruff/pytest verification, and container setup.


### Pau - Contacts and frontend

ChatGPT was used as a development assistant for the Contacts
module, the shared frontend shell and the dashboard.

It assisted with:

- Designing and implementing Contacts CRUD, reachability
  calculations and opt-out handling.
- Designing deletion safeguards for related records.
- Writing isolated service and API tests.
- Developing the frontend design system, navigation,
  dark mode and command palette.
- Integrating Apache ECharts and Tabulator.
- Implementing dashboard visualisations, contact editing,
  filtering, pagination and CSV export.
- Reviewing pull requests and analysing module dependencies.
- Diagnosing frontend styling and integration issues.
- Preparing and testing a local Docker integration proposal.
- Improving Docker reproducibility, Python version selection,
  dependency locking and persistent storage configuration.
- Reviewing cross-module compatibility, ownership and GDPR safeguards.
- Implementing contact ownership controls in the Contacts frontend.
- Improving Companies, Enrichment and Users frontend usability.
- Implementing email fingerprint-based suppression to prevent the
  sourcing provider from reimporting erased contacts.
- Extending Outreach with coverage calculations, company statistics,
  contact and company filters, and regression tests.
- Preparing a local Pipeline frontend prototype for integration testing.
- Validating the combined modules using isolated SQLite databases,
  Ruff, pytest and Docker Compose.

Prompts, summarised: provide step-by-step implementation
guidance following the team's architecture and assignment
requirements; explain the proposed code; improve the frontend;
review terminal output and test results; diagnose errors;
and preserve compatibility with the other modules.
Additional prompts requested GDPR regression tests, outreach coverage
without double-counting contacts, draft filtering, safe pull request
integration and reproducible container validation.

Pau applied the proposed changes locally, executed the
commands, ran the tests and reviewed the resulting
implementation. ChatGPT did not directly modify the local
repository or publish changes to GitHub.

### Killian - Enrichment, users and code review

Claude (Anthropic) was used as a development assistant for the
enrichment and users modules and their frontend pages.

It assisted with:

- Step by step walkthroughs to make sure it stays consistent with class content
- Double checking the ICP rule table, its CRUD endpoints and the 0 to 100, fit score with reasons.
- Back checking users CRUD and the users summary by email domain including helping me with fixing my syntax errors.
- Had several errors with code functionality with some variables in the wrong place so Claude help me fix with the notation and ordering.
- Drafting the enrichment and users pages in the shared frontend.
- Everything frontend related.
- Helped draft the text for the README and the PR description text

Prompts, summarised: Review terminal output and test results. Killian applied the changes and commands locally, ran the tests,
committed and pushed.

### Taymour - Sourcing, documentation and board

Claude (Anthropic) was used for the sourcing module and the documentation.

It assisted with:

- Explaining Git, GitHub, pull requests and reviews step by step.
- Drafting the conventions and team rules in this README.
- Writing the sourcing module: data source CRUD, the provider interface and the
  mock provider, the sync and its run history, the sync stats, the tests and the
  sourcing page.
- Creating the fictional sample data in `data/fixtures/sourcing/`.
- Testing other members' pull requests and preparing review comments.
- Drafting this architecture diagram.

For the sync and the sourcing page, Claude wrote the files directly in my local
repository and committed them under my name; I pushed them and opened the pull
requests. For the earlier parts I pasted the code myself.

Prompts, summarised: explain each step simply, keep the code simple and in the
same structure as the rest of the project, test everything before I commit, and
make sure I understand the code well enough to explain it.

I ran the application and the tests locally and reviewed the code before each
pull request.


### Lucrezia – Outreach, containers and configuration, cloud deployment

Gemini (Google) was used as a development assistant for the outreach module, container setup, environment configuration, and cloud deployment.

It assisted with:

- Explaining Git, GitHub branches, pull requests, merge conflict resolution, and CI/CD workflows step by step.
- Designing and implementing the outreach module: email templates, placeholder validation and rendering, outreach drafts CRUD, opt-out checks, and unit/API tests.
- Configuring `DATABASE_URL` via environment variables and preparing `.env.example`.
- Writing and configuring the multi-stage `Dockerfile` and `docker-compose.yml` (with volume persistence and healthcheck).
- Setting up the Azure Container Registry (ACR) credentials and troubleshooting the GitHub Actions build and push workflow.
- Reviewing pull requests, verifying test runs locally, and resolving merge conflicts with `main`.

Prompts, summarised: explain each step simply, follow the team's repository conventions and module structure, review terminal output and test results, diagnose Docker/Azure/Git errors, and verify compatibility with the rest of the project before merging.

Lucrezia applied the proposed changes locally, executed the commands, ran `pytest` and Docker checks locally, reviewed the resulting code, and published all commits and pull requests to GitHub. Gemini did not directly modify the local repository or publish changes to GitHub.


### Taha - Companies and database

Claude (Anthropic) was used as a development assistant for the `companies` module, the shared database job and the companies page. It explained each step in simple terms and kept everything consistent with what we saw in class. It walked me through Git, branches, commits, pull requests and reviews, and through the module structure (`models.py`, `schemas.py`, `repository.py`, `service.py` and `api.py`) and how a request flows through it. It guided the companies endpoints (create, list, get, update and delete) with the status codes from the team conventions, helped me understand and check the market summary, drafted the companies page in the shared frontend, helped prepare the sample companies and the seed command, and helped me read terminal output, test results and errors. Prompts, summarised: explain each step simply, stay consistent with the class content, follow the team's conventions and structure, check my code and test results, and make sure I understand the code well enough to explain it. I applied the proposed changes locally, ran the commands, Ruff and the tests, and reviewed the result myself. Claude did not touch GitHub: I did all the committing, pushing, publishing, opening pull requests, replying to reviews, approving and merging myself.

### Pedro - Pipeline, continuous integration and code review

Claude Code (Anthropic) was used throughout the pipeline module.

Pedro wrote the first pipeline code himself, with Claude Code guiding him one
step at a time in simple Spanish: the PipelineEntry table (#21), get, update and
delete (#42), and the link to contacts with cascade deletion (#44). Claude Code
provided and explained the code, and fixed errors in #44; Pedro typed it, ran the
tests and checked each step.

Pedro made the design decisions: the four stages, deleting a contact's deals with
the contact (GDPR) and the metrics to track. He reviewed the team's pull requests
(#33 to #40, #46, #54) with Claude Code's help, kept the CI working and restored it
when it was deleted from main (#41).

When short on time, Pedro asked Claude Code to write the rest: stage history (#45),
metrics with expected revenue and conversion rates (#47, #48) and the pipeline
board page (#74), and to open the pull requests. Claude Code tested the page in a
browser and explained every part to Pedro so he can review it and answer
questions about it.

Prompts, summarised: guide me step by step in simple Spanish and explain
everything; review my work before the next step; fix my errors; then, write the
remaining pipeline tasks and open each pull request.

The map was an idea of the team. Pedro asked Claude Code to build all of it: the
`territory` and `campaigns` modules, their tests, the map page and its design, the
fictional data, and bulk drafts in `outreach`. Claude Code also proposed the
technical choices (a separate table for locations, MapLibre, Natural Earth and
OpenFreeMap) and tested the page in a browser. Prompts, summarised: a world map to
choose a country, province and city and target campaigns there with exact lead
locations; build it like a professional front-end developer and web designer; keep
the Azure deployment in mind.

For the demo, Pedro then asked Claude Code to add fictional leads from all around the
world, make the page look as professional as possible and add a sales funnel that updates
by itself. Claude Code wrote all of that code and its tests: the larger data set, the
search, the circles, the best leads of an area, the 3D view, the new visual design of the
whole frontend, the funnel, the simulated replies and the endpoint that scores every
contact at once. It also proposed the design and checked the pages in a browser.

Pedro then asked for many more companies, from public databases. Claude Code proposed
using real companies from Wikidata (CC0) and keeping the people fictional, because the
public app has no login and real personal emails would break the GDPR and Spain's
anti-spam law. It downloaded and filtered the data (100,000 companies, without schools,
libraries and other places that are not companies), wrote the loader, and changed the
backend and the pages of every module so they keep working with that much data: pages
from the server, counts and scores in the database, search boxes instead of long lists,
a cache, and the lights of the map. It also wrote the tests and checked the pages in a
browser. Prompts, summarised: many more companies for the demo, about 100,000; look for
public databases of companies and leads and add everything found.


### Pau - Milestone 4 infrastructure

ChatGPT assisted with separating FastAPI and nginx,
configuring Docker Compose, preserving same-origin API
requests, preparing GitHub Actions for both images and
drafting Azure deployment instructions.

Prompts requested step-by-step implementation, integration
and persistence validation, reproducible image tags, cost
control and compatibility with other team members' work.

Pau applied the changes locally and executed the validation
commands. Cloud deployment must be verified separately.

### Pau - M4 cloud validation and TLS

ChatGPT assisted with preparing cloud integration tests,
reviewing the Azure deployment configuration, diagnosing
the nginx certificate-chain verification failure and
updating the deployment documentation.

Pau executed the tests against Azure and reproduced the
TLS failure with verification depth 1 and successful
HTTP 200 response with depth 3. No credentials were
shared with the AI tool.


### Pau - Final M4 documentation and project management

ChatGPT assisted with consolidating the Azure deployment
report, preparing the final documentation, auditing GitHub
issues and synchronising their Project Board statuses.

Pau executed the GitHub CLI commands, verified the cloud
application and prepared the demonstration dataset.
Azure deployment and cost information was supplied
by Lucrezia and attributed to her deployment report.
