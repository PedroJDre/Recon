# Recon

A lightweight B2B prospecting tool: find companies and contacts, score them,
draft outreach and track the pipeline.

Group project, Software Management & Development, IE University.

## Status

Empty scaffold: the folders and files exist, and the code is still to be written.

## Modules

Code for each module is in `src/recon/<module>/`, and its tests are in `tests/<module>/`.

- `companies`: store, search and import companies.
- `contacts`: people at those companies, including GDPR delete.
- `enrichment`: score how well each lead fits the ideal customer profile.
- `outreach`: email templates and personalised drafts.
- `pipeline`: lead stages, history and conversion metrics.
- `sourcing`: sync job that brings in data from a provider.
- `users`: who uses the application, and which data belongs to whom.

Each module has `models.py`, `schemas.py`, `repository.py`, `service.py` and
`api.py`. `sourcing` also has `sync.py` and `providers/`. API routes go under
`/api/<module>`.

## AI disclosure

Claude Code generated this empty folder structure and the first version of this
README, based on the team's architecture document and the assignment brief. The `.gitignore` was copied
from a course lab repository. Add later AI use here: the tool, what it was used
for, and the prompts.
