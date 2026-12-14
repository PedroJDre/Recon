"""Loads the sample companies, and the real ones from Wikidata, with their
offices and fictional contacts.

Run it with: uv run python -m recon.territory.seed
"""

import csv
from pathlib import Path

from sqlalchemy.orm import Session

from recon.companies import service as companies_service
from recon.companies.models import CompanyRow
from recon.companies.schemas import NewCompany
from recon.contacts import service as contacts_service
from recon.contacts.models import ContactRow
from recon.contacts.schemas import NewContact
from recon.db import create_tables, engine
from recon.territory import service
from recon.territory.models import CompanyLocationRow
from recon.territory.schemas import NewLocation
from recon.territory.world import load_world

FIXTURES = Path(__file__).resolve().parents[3] / "data" / "fixtures" / "territory"


def read_rows(name: str) -> list[dict[str, str]]:
    with open(FIXTURES / name, newline="", encoding="utf-8") as file:
        return list(csv.DictReader(file))


def load_companies(session: Session) -> dict[str, int]:
    """Adds the missing companies and places the ones that are not on the map.
    Returns the id of each company by name.

    The rows are saved together instead of one by one through the services: with
    thousands of them, a cloud database would need many minutes."""
    rows = read_rows("companies.csv")
    companies = {
        (c.name, c.country): c for c in companies_service.list_companies(session)
    }
    for row in rows:
        key = (row["name"], row["country"])
        if key not in companies:
            new = NewCompany.model_validate(row | {"website": row["website"] or None})
            companies[key] = CompanyRow(**new.model_dump())
            session.add(companies[key])
    session.flush()

    ids = {row["name"]: companies[row["name"], row["country"]].id for row in rows}
    unlocated = {company.id for company in service.list_unlocated(session)}
    session.add_all(
        CompanyLocationRow(
            company_id=ids[row["name"]], **NewLocation.model_validate(row).model_dump()
        )
        for row in rows
        if ids[row["name"]] in unlocated
    )
    session.commit()
    return ids


def load_contacts(session: Session, company_ids: dict[str, int]) -> int:
    """Adds the missing contacts, except the people who asked to be erased."""
    known = {
        (c.company_id, c.first_name, c.last_name)
        for c in contacts_service.list_contacts(session)
    }
    erased = contacts_service.erased_fingerprints(session)
    added = []
    for row in read_rows("contacts.csv"):
        new = NewContact(
            company_id=company_ids[row["company_name"]],
            first_name=row["first_name"],
            last_name=row["last_name"],
            email=row["email"] or None,
            job_title=row["job_title"],
        )
        person = (new.company_id, new.first_name, new.last_name)
        fingerprint = contacts_service.email_fingerprint(new.email)
        if person in known or fingerprint in erased:
            continue
        opted_out = row["opted_out"] == "yes"
        added.append(ContactRow(**new.model_dump(), opted_out=opted_out))
        known.add(person)
    session.add_all(added)
    session.commit()
    return len(added)


def main() -> None:
    create_tables()
    with Session(engine) as session:
        company_ids = load_companies(session)
        added = load_contacts(session, company_ids)
        print(f"{len(company_ids)} sample companies, {added} contacts added")
        print(f"{load_world(session):,} real companies added from Wikidata")


if __name__ == "__main__":
    main()
