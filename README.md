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
5. `pipeline` (#5): deal values, stages, history, conversion rates and expected revenue.
6. `sourcing` (#6): data sources, and a sync job that brings in company and contact data.
7. `users` (#7): who uses the application, and which data belongs to whom.

**Cross-module feature:** a dashboard that combines company count, reachable
contacts, top fit scores, pipeline stages and expected revenue.

## Structure

The folders and files are in place. The base app only has a health check

(`GET /api/health`), and the module code is still to be written.

Code for each module goes in `src/recon/<module>/`, and its tests go in
`tests/<module>/`. Each module has `models.py`, `schemas.py`, `repository.py`,
`service.py` and `api.py`. `sourcing` also has `sync.py` and `providers/`.

## Conventions and team rules

To be agreed for Milestone 2.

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