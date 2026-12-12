"""Loads fictional companies, offices and contacts from around the world.

Run it with: uv run python -m recon.territory.seed
"""

import csv
from pathlib import Path

from sqlalchemy.orm import Session

from recon.companies import service as companies_service
from recon.companies.schemas import NewCompany
from recon.contacts import service as contacts_service
from recon.contacts.schemas import NewContact
from recon.db import create_tables, engine
from recon.territory import service
from recon.territory.schemas import NewLocation

FIXTURES = Path(__file__).resolve().parents[3] / "data" / "fixtures" / "territory"


def read_rows(name: str) -> list[dict[str, str]]:
    with open(FIXTURES / name, newline="", encoding="utf-8") as file:
        return list(csv.DictReader(file))


def load_companies(session: Session) -> dict[str, int]:
    """Adds the missing companies and places the ones that are not on the map.
    Returns the id of each company by name."""
    known = {
        (c.name, c.country): c.id for c in companies_service.list_companies(session)
    }
    unlocated = {c.id for c in service.list_unlocated(session)}
    ids = {}
    for row in read_rows("companies.csv"):
        company_id = known.get((row["name"], row["country"]))
        if company_id is None:
            new = NewCompany.model_validate(row | {"website": row["website"] or None})
            company_id = companies_service.create_company(session, new).id
            unlocated.add(company_id)
        if company_id in unlocated:
            service.set_location(session, company_id, NewLocation.model_validate(row))
        ids[row["name"]] = company_id
    return ids


def load_contacts(session: Session, company_ids: dict[str, int]) -> int:
    known = {
        (c.company_id, c.first_name, c.last_name)
        for c in contacts_service.list_contacts(session)
    }
    added = 0
    for row in read_rows("contacts.csv"):
        company_id = company_ids[row["company_name"]]
        person = (company_id, row["first_name"], row["last_name"])
        if person in known or contacts_service.is_erased(session, row["email"]):
            continue
        new = NewContact(
            company_id=company_id,
            first_name=row["first_name"],
            last_name=row["last_name"],
            email=row["email"] or None,
            job_title=row["job_title"],
        )
        contact = contacts_service.create_contact(session, new)
        if row["opted_out"] == "yes":
            contacts_service.opt_out_contact(session, contact.id)
        known.add(person)
        added += 1
    return added


def main() -> None:
    create_tables()
    with Session(engine) as session:
        company_ids = load_companies(session)
        added = load_contacts(session, company_ids)
    print(f"{len(company_ids)} companies on the map, {added} contacts added")


if __name__ == "__main__":
    main()
