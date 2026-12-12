from collections import defaultdict
from dataclasses import dataclass

from sqlalchemy.orm import Session

from recon.companies import service as companies_service
from recon.companies.models import CompanyRow
from recon.contacts import service as contacts_service
from recon.contacts.models import ContactRow
from recon.territory import repository
from recon.territory.models import CompanyLocationRow
from recon.territory.schemas import (
    Area,
    Audience,
    CompanyDetail,
    LocationOut,
    NewLocation,
    Overview,
    Person,
    Pin,
)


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


def find_leads(session: Session, audience: Audience) -> list[Lead]:
    companies = {c.id: c for c in companies_service.list_companies(session)}
    contacts = defaultdict(list)
    wanted_title = (audience.job_title or "").lower()
    for contact in contacts_service.list_contacts(session):
        if wanted_title in contact.job_title.lower():
            contacts[contact.company_id].append(contact)

    leads = []
    for location in repository.list_locations(
        session, audience.country_code, audience.region_code, audience.city
    ):
        company = companies[location.company_id]
        if audience.industry and company.industry != audience.industry:
            continue
        if audience.size_range and company.size_range != audience.size_range:
            continue
        if wanted_title and not contacts[company.id]:
            continue
        leads.append(Lead(company, location, contacts[company.id]))
    return leads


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


def overview(session: Session, audience: Audience) -> Overview:
    leads = find_leads(session, audience)
    companies = companies_service.list_companies(session)
    return Overview(
        companies=len(leads),
        contacts=sum(len(lead.contacts) for lead in leads),
        reachable=sum(len(lead.reachable) for lead in leads),
        unlocated=len(companies) - len(repository.list_locations(session)),
        areas=[] if audience.city else group_by_area(leads, audience),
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
        industries=sorted({company.industry for company in companies}),
        size_ranges=sorted({c.size_range for c in companies}, key=size_order),
    )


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
