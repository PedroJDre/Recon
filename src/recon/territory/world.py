"""Loads about 100,000 real companies from Wikidata, and fictional people to
contact in them.

The companies, websites, industries and places come from Wikidata (CC0). The
people are invented: their emails end in example.com, so nothing can reach a
real inbox."""

import csv
import gzip
import random
import re
from collections.abc import Iterator
from itertools import islice
from pathlib import Path

from sqlalchemy import func, insert, select
from sqlalchemy.orm import Session

from recon.companies.models import CompanyRow
from recon.contacts import service as contacts_service
from recon.contacts.models import ContactRow
from recon.territory.models import CompanyLocationRow

WORLD = (
    Path(__file__).resolve().parents[3]
    / "data/fixtures/territory/world_companies.csv.gz"
)
BATCH = 2000

COMPANY_FIELDS = ["name", "website", "industry", "country", "size_range"]
LOCATION_FIELDS = [
    "country_code",
    "country",
    "region_code",
    "region",
    "city",
    "latitude",
    "longitude",
]
TITLES = [
    "CEO", "CTO", "CFO", "COO", "Founder", "Head of Sales", "VP of Sales",
    "Sales Director", "Marketing Director", "Head of Marketing",
    "Operations Director", "IT Director", "Procurement Manager", "HR Director",
    "Head of Partnerships", "Business Development Manager",
]  # fmt: skip
NAMES = {
    "latin": (
        "Alejandro Carmen Javier Lucia Andres Paula Ricardo Daniela Fernando "
        "Gabriela Martin Isabel Rafael Beatriz Sofia Diego Valentina Mateo",
        "Garcia Torres Ramos Herrera Molina Flores Medina Cardoso Barbosa "
        "Fernandes Morales Aguilar Salazar Ortega Campos Rossi Romano Silva",
    ),
    "anglo": (
        "James Emily Oliver Grace Henry Lucy Jack Amelia Thomas Ella Daniel "
        "Ruby Samuel Alice Noah Olivia Ethan Chloe",
        "Taylor Wilson Evans Clark Turner Bennett Foster Reid Campbell Morgan "
        "Hayes Parker Ellis Grant Brooks Carter Murphy Price",
    ),
    "europe": (
        "Lukas Anna Maximilian Julia Tobias Laura Pieter Sanne Camille Antoine "
        "Lars Astrid Piotr Katarzyna Elena Petr Jana Milan",
        "Fischer Wagner Hoffmann Becker Janssen Bakker Moreau Laurent Hansen "
        "Nilsson Virtanen Novak Kowalski Horvat Petrov Dvorak Nagy Popescu",
    ),
    "asia": (
        "Wei Jing Hao Mei Kenji Sakura Daichi Aiko Jiho Seoyeon Minjun Linh "
        "Budi Siti Rahul Ananya Vikram Kavya",
        "Wang Zhang Liu Chen Suzuki Takahashi Watanabe Lee Choi Kim Nguyen "
        "Tran Santoso Wijaya Sharma Iyer Gupta Reddy",
    ),
    "mena_africa": (
        "Ahmed Fatima Youssef Nour Khalid Mariam Karim Layla Chidi Ngozi Kofi "
        "Ama Themba Naledi Juma Wanjiru Moussa Aissatou",
        "Haddad Khalil Mansour Nasser Saleh Rahman Benali Cherif Adeyemi Eze "
        "Boateng Owusu Dlamini Nkosi Mwangi Otieno Diallo Traore",
    ),
}


def codes(text: str) -> frozenset[str]:
    return frozenset(text.split())


LATIN = codes(
    "ESP PRT ITA MEX ARG BRA CHL COL PER URY PRY BOL ECU VEN CRI PAN "
    "GTM HND SLV NIC DOM CUB PRI"
)
ANGLO = codes("USA GBR IRL CAN AUS NZL ZAF")
ASIA = codes("CHN TWN HKG MAC JPN KOR VNM THA IDN MYS SGP PHL IND PAK BGD LKA NPL")
MENA_AFRICA = codes(
    "ARE SAU QAT KWT BHR OMN EGY MAR DZA TUN JOR LBN IRQ NGA GHA KEN "
    "ETH TZA UGA SEN CIV CMR"
)


def names_for(country_code: str) -> tuple[list[str], list[str]]:
    if country_code in LATIN:
        group = "latin"
    elif country_code in ANGLO:
        group = "anglo"
    elif country_code in ASIA:
        group = "asia"
    elif country_code in MENA_AFRICA:
        group = "mena_africa"
    else:
        group = "europe"
    first, last = NAMES[group]
    return first.split(), last.split()


def read_world(path: Path = WORLD) -> Iterator[dict[str, str]]:
    with gzip.open(path, "rt", encoding="utf-8", newline="") as file:
        yield from csv.DictReader(file)


def mail_domain(website: str | None, name: str) -> str:
    """A made-up domain under example.com, so the emails never reach anyone."""
    host = re.sub(r"^https?://(www\.)?", "", website or "").split("/")[0]
    slug = re.sub(r"[^a-z0-9]+", "-", (host or name).lower()).strip("-")
    return f"{slug[:60] or 'company'}.example.com"


def invent_people(company_id: int, row: dict[str, str], erased: set[str]) -> list[dict]:
    """One to three fictional people, always the same ones for the same company."""
    chance = random.Random(f"{row['name']}|{row['country']}")
    first_names, last_names = names_for(row["country_code"])
    domain = mail_domain(row["website"], row["name"])
    people = []
    for _ in range(chance.randint(1, 3)):
        first, last = chance.choice(first_names), chance.choice(last_names)
        email = f"{first}.{last}@{domain}".lower()
        roll = chance.random()
        # Consume the same draws even if this person was erased.
        title = chance.choice(TITLES)
        if roll < 0.09:
            email = None
        if contacts_service.email_fingerprint(email) in erased:
            continue
        people.append(
            {
                "company_id": company_id,
                "first_name": first,
                "last_name": last,
                "email": email,
                "job_title": title,
                "opted_out": roll > 0.95,
            }
        )
    return people


def missing_companies(session: Session, path: Path) -> Iterator[dict[str, str]]:
    known = set(session.execute(select(CompanyRow.name, CompanyRow.country)))
    for row in read_world(path):
        key = row["name"], row["country"]
        if key not in known:
            # Also skip duplicates within the batch being assembled.
            known.add(key)
            yield row


def load_world(session: Session, path: Path = WORLD, batch: int = BATCH) -> int:
    """Adds the companies of the file that are not there yet, each with its
    place and its people, in batches. Returns how many companies it added."""
    erased = contacts_service.erased_fingerprints(session)
    rows = missing_companies(session, path)
    added = 0
    while chunk := list(islice(rows, batch)):
        last_id = session.scalar(select(func.max(CompanyRow.id))) or 0
        session.execute(
            insert(CompanyRow),
            [{f: r[f] or None for f in COMPANY_FIELDS} for r in chunk],
        )
        new = session.execute(
            select(
                CompanyRow.id, CompanyRow.name, CompanyRow.country, CompanyRow.website
            ).where(CompanyRow.id > last_id)
        ).all()
        expected = {(r["name"], r["country"]): r["website"] or None for r in chunk}
        stored = {(c.name, c.country): c.website for c in new}
        if len(new) != len(chunk) or stored != expected:
            session.rollback()
            raise RuntimeError(
                "Company batch did not round-trip. Check Unicode columns and "
                "stop concurrent writes before retrying."
            )
        ids = {(c.name, c.country): c.id for c in new}
        locations, people = [], []
        for r in chunk:
            company_id = ids[r["name"], r["country"]]
            location = {f: r[f] for f in LOCATION_FIELDS}
            locations.append(location | {"company_id": company_id, "address": None})
            people += invent_people(company_id, r, erased)
        session.execute(insert(CompanyLocationRow), locations)
        if people:
            session.execute(insert(ContactRow), people)
        session.commit()
        added += len(chunk)
    return added
