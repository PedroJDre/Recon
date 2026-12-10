import csv
from pathlib import Path

from sqlalchemy.orm import Session

from recon.companies import service as companies_service
from recon.companies.schemas import NewCompany
from recon.db import create_tables, engine

FIXTURES = Path(__file__).resolve().parents[2] / "data" / "fixtures"


def load_companies(session: Session, path: Path = FIXTURES / "companies.csv") -> int:
    """Adds the companies of a CSV file that are not registered yet.
    Returns how many were added."""
    added = 0
    with open(path, newline="") as file:
        for row in csv.DictReader(file):
            row["website"] = row["website"] or None
            try:
                companies_service.create_company(session, NewCompany(**row))
            except ValueError:
                continue
            added += 1
    return added


def main() -> None:
    create_tables()
    with Session(engine) as session:
        added = load_companies(session)
    print(f"Added {added} companies")


if __name__ == "__main__":
    main()
