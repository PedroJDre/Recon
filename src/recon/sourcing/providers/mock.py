import csv
from pathlib import Path

from recon.sourcing.providers.base import Provider

FIXTURES = Path(__file__).resolve().parents[4] / "data" / "fixtures" / "sourcing"


def read_csv(path: Path) -> list[dict[str, str]]:
    with open(path, newline="") as file:
        return list(csv.DictReader(file))


class MockProvider(Provider):
    """Test data: fictional companies and contacts from the CSV fixtures."""

    def fetch_companies(self) -> list[dict[str, str]]:
        return read_csv(FIXTURES / "companies.csv")

    def fetch_contacts(self) -> list[dict[str, str]]:
        return read_csv(FIXTURES / "contacts.csv")
