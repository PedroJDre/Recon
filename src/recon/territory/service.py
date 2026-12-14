import unicodedata
from collections import defaultdict
from dataclasses import dataclass
from heapq import nlargest
from math import asin, cos, radians, sin, sqrt

from sqlalchemy.orm import Session

from recon.companies import service as companies_service
from recon.companies.models import CompanyRow
from recon.contacts import service as contacts_service
from recon.contacts.models import ContactRow
from recon.enrichment import service as enrichment_service
from recon.territory import repository
from recon.territory.models import CompanyLocationRow
from recon.territory.schemas import (
    Area,
    Audience,
    BestLead,
    CompanyDetail,
    LocationOut,
    NewLocation,
    Overview,
    Person,
    Pin,
    SearchResult,
)

EARTH_RADIUS_KM = 6371


@dataclass
class Lead:
    """A company on the map, with the contacts that match the audience."""

    company: CompanyRow
    location: CompanyLocationRow
    contacts: list[ContactRow]

    @property
    def reachable(self) -> list[ContactRow]:
        return [c for c in self.contacts if contacts_service.is_reachable(c)]


def set_location(
    session: Session, company_id: int, new: NewLocation
) -> CompanyLocationRow:
    companies_service.get_company(session, company_id)
    location = repository.get_location(session, company_id)
    if location is None:
        location = CompanyLocationRow(company_id=company_id)
    for field, value in new.model_dump().items():
        setattr(location, field, value)
    return repository.save_location(session, location)


def get_location(session: Session, company_id: int) -> CompanyLocationRow:
    location = repository.get_location(session, company_id)
    if location is None:
        raise LookupError(f"company {company_id} is not on the map")
    return location


def delete_location(session: Session, company_id: int) -> None:
    repository.delete_location(session, get_location(session, company_id))


def list_unlocated(session: Session) -> list[CompanyRow]:
    located = {row.company_id for row in repository.list_locations(session)}
    companies = companies_service.list_companies(session)
    return [company for company in companies if company.id not in located]


def distance_km(lat1: float, lng1: float, lat2: float, lng2: float) -> float:
    """Distance over the surface of the Earth (haversine formula)."""
    lat1, lng1, lat2, lng2 = map(radians, (lat1, lng1, lat2, lng2))
    h = (
        sin((lat2 - lat1) / 2) ** 2
        + cos(lat1) * cos(lat2) * sin((lng2 - lng1) / 2) ** 2
    )
    return 2 * EARTH_RADIUS_KM * asin(min(1, sqrt(h)))


def distance_to(location: CompanyLocationRow, audience: Audience) -> float:
    return distance_km(
        audience.latitude, audience.longitude, location.latitude, location.longitude
    )


def find_leads(
    session: Session,
    audience: Audience,
    companies: list[CompanyRow] | None = None,
) -> list[Lead]:
    if companies is None:
        companies = companies_service.list_companies(session)
    companies_by_id = {company.id: company for company in companies}
    contacts = defaultdict(list)
    wanted_title = (audience.job_title or "").lower()
    for contact in contacts_service.list_contacts(session):
        if wanted_title in contact.job_title.lower():
            contacts[contact.company_id].append(contact)

    leads = []
    for location in repository.list_locations(
        session, audience.country_code, audience.region_code, audience.city
    ):
        company = companies_by_id[location.company_id]
        if audience.industry and company.industry != audience.industry:
            continue
        if audience.size_range and company.size_range != audience.size_range:
            continue
        if wanted_title and not contacts[company.id]:
            continue
        if audience.radius_km and distance_to(location, audience) > audience.radius_km:
            continue
        leads.append(Lead(company, location, contacts[company.id]))
    return leads


def describe_place(leads: list[Lead], audience: Audience) -> str:
    if not leads:
        return "Circle" if audience.radius_km else "Worldwide"
    if audience.radius_km:
        nearest = min(leads, key=lambda lead: distance_to(lead.location, audience))
        return f"{audience.radius_km:,.0f} km around {nearest.location.city}"
    location = leads[0].location
    parts = []
    if audience.city:
        parts.append(location.city)
    if audience.region_code and location.region not in parts:
        parts.append(location.region)
    if audience.country_code:
        parts.append(location.country)
    return ", ".join(parts) or "Worldwide"


def place_of(location: CompanyLocationRow, audience: Audience) -> tuple[str, str]:
    """The code and name of the area one level below the audience's place."""
    if audience.country_code is None:
        return location.country_code, location.country
    if audience.region_code is None:
        return location.region_code, location.region
    return location.city, location.city


def group_by_area(leads: list[Lead], audience: Audience) -> list[Area]:
    groups: dict[str, list[Lead]] = defaultdict(list)
    for lead in leads:
        groups[place_of(lead.location, audience)[0]].append(lead)
    areas = [
        Area(
            code=code,
            name=place_of(group[0].location, audience)[1],
            companies=len(group),
            contacts=sum(len(lead.contacts) for lead in group),
            reachable=sum(len(lead.reachable) for lead in group),
            latitude=sum(lead.location.latitude for lead in group) / len(group),
            longitude=sum(lead.location.longitude for lead in group) / len(group),
        )
        for code, group in groups.items()
    ]
    return sorted(areas, key=lambda area: (-area.contacts, area.name))


def size_order(size_range: str) -> float:
    midpoint = companies_service.size_midpoint(size_range)
    return float("inf") if midpoint is None else midpoint


def best_leads(session: Session, leads: list[Lead]) -> list[BestLead]:
    """The people who can be emailed and fit the ideal customer best."""
    rules = enrichment_service.list_rules(session)
    if not rules:
        return []
    scored = []
    for lead in leads:
        for contact in lead.reachable:
            result = enrichment_service.apply_rules(rules, contact, lead.company)
            if result["score"]:
                scored.append((result["score"], contact, lead.company))
    return [
        BestLead(
            contact_id=contact.id,
            name=f"{contact.first_name} {contact.last_name}",
            job_title=contact.job_title,
            company_id=company.id,
            company=company.name,
            score=score,
        )
        for score, contact, company in nlargest(5, scored, key=lambda item: item[0])
    ]


def overview(session: Session, audience: Audience) -> Overview:
    companies = companies_service.list_companies(session)
    leads = find_leads(session, audience, companies)
    has_areas = not audience.city and not audience.radius_km
    return Overview(
        place=describe_place(leads, audience),
        companies=len(leads),
        contacts=sum(len(lead.contacts) for lead in leads),
        reachable=sum(len(lead.reachable) for lead in leads),
        unlocated=len(companies) - repository.count_locations(session),
        areas=group_by_area(leads, audience) if has_areas else [],
        pins=[
            Pin(
                company_id=lead.company.id,
                name=lead.company.name,
                industry=lead.company.industry,
                city=lead.location.city,
                contacts=len(lead.contacts),
                latitude=lead.location.latitude,
                longitude=lead.location.longitude,
            )
            for lead in leads
        ],
        best=best_leads(session, leads),
        industries=sorted({company.industry for company in companies}),
        size_ranges=sorted({c.size_range for c in companies}, key=size_order),
    )


def plain(text: str) -> str:
    """Lower case without accents, so "cordoba" finds "Córdoba"."""
    letters = unicodedata.normalize("NFD", text.casefold())
    return "".join(c for c in letters if not unicodedata.combining(c))


def search(session: Session, text: str, limit: int = 8) -> list[SearchResult]:
    """Finds countries, regions, cities and companies on the map by name. Names
    that start with the text go first, and bigger places go before smaller ones."""
    wanted = plain(text.strip())
    if not wanted:
        return []
    names = {c.id: c.name for c in companies_service.list_companies(session)}
    found: dict[tuple, SearchResult] = {}
    for row in repository.list_locations(session):
        country = {"country_code": row.country_code, "country": row.country}
        region = country | {"region_code": row.region_code, "region": row.region}
        city = region | {"city": row.city}
        where = f"{row.city}, {row.country}"
        options = [
            ("country", row.country, "Country", country, None),
            ("region", row.region, f"Region, {row.country}", region, None),
            ("city", row.city, f"City, {row.country}", city, None),
            ("company", names[row.company_id], where, city, row.company_id),
        ]
        for kind, name, detail, place, company_id in options:
            if wanted in plain(name):
                key = (kind, *place.values(), company_id)
                found[key] = SearchResult(
                    kind=kind, name=name, detail=detail, company_id=company_id, **place
                )
    kinds = ["country", "city", "region", "company"]
    ranked = sorted(
        found.values(),
        key=lambda r: (
            not plain(r.name).startswith(wanted),
            kinds.index(r.kind),
            len(r.name),
            r.name,
        ),
    )
    return ranked[:limit]


def company_detail(session: Session, company_id: int) -> CompanyDetail:
    company = companies_service.get_company(session, company_id)
    location = get_location(session, company_id)
    return CompanyDetail(
        id=company.id,
        name=company.name,
        website=company.website,
        industry=company.industry,
        size_range=company.size_range,
        location=LocationOut.model_validate(location),
        people=[
            Person(
                id=contact.id,
                name=f"{contact.first_name} {contact.last_name}",
                job_title=contact.job_title,
                reachable=contacts_service.is_reachable(contact),
            )
            for contact in contacts_service.list_contacts(session)
            if contact.company_id == company_id
        ],
    )
