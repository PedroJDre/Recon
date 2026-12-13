import unicodedata
from collections import defaultdict
from dataclasses import dataclass
from math import asin, cos, radians, sin, sqrt

from sqlalchemy import case, func, select
from sqlalchemy.orm import Session

from recon.companies import service as companies_service
from recon.companies.models import CompanyRow
from recon.contacts import repository as contacts_repository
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
MAX_PINS = 2000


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
    located = select(CompanyLocationRow.company_id)
    query = select(CompanyRow).where(CompanyRow.id.not_in(located))
    return list(session.scalars(query.order_by(CompanyRow.id)))


def distance_km(lat1: float, lng1: float, lat2: float, lng2: float) -> float:
    """Distance over the surface of the Earth (haversine formula)."""
    lat1, lng1, lat2, lng2 = map(radians, (lat1, lng1, lat2, lng2))
    h = (
        sin((lat2 - lat1) / 2) ** 2
        + cos(lat1) * cos(lat2) * sin((lng2 - lng1) / 2) ** 2
    )
    return 2 * EARTH_RADIUS_KM * asin(min(1, sqrt(h)))


def distance_to(location, audience: Audience) -> float:
    return distance_km(
        audience.latitude, audience.longitude, location.latitude, location.longitude
    )


def in_circle(location, audience: Audience) -> bool:
    return (
        not audience.radius_km or distance_to(location, audience) <= audience.radius_km
    )


def contact_counts(audience: Audience):
    """Contacts per company (only the ones with the job title, if there is one)
    and how many of them can be emailed."""
    reachable = case((contacts_repository.reachable(), 1), else_=0)
    query = select(
        ContactRow.company_id,
        func.count().label("contacts"),
        func.sum(reachable).label("reachable"),
    ).group_by(ContactRow.company_id)
    if audience.job_title:
        title = audience.job_title.lower()
        query = query.where(func.lower(ContactRow.job_title).contains(title))
    return query.subquery()


def place_conditions(audience: Audience) -> list:
    """The filters on places and companies, without the job title. A circle
    becomes the box around it: in_circle then drops the corners."""
    L, C = CompanyLocationRow, CompanyRow  # noqa: N806
    conditions = []
    if audience.country_code:
        conditions.append(L.country_code == audience.country_code)
    if audience.region_code:
        conditions.append(L.region_code == audience.region_code)
    if audience.city:
        conditions.append(L.city == audience.city)
    if audience.industry:
        conditions.append(C.industry == audience.industry)
    if audience.size_range:
        conditions.append(C.size_range == audience.size_range)
    if audience.radius_km:
        lat, radius = audience.latitude, audience.radius_km / 111.2
        conditions.append(L.latitude.between(lat - radius, lat + radius))
        width = radius / max(cos(radians(min(abs(lat) + radius, 89.9))), 0.01)
        if width < 180 and abs(audience.longitude) + width < 180:
            low, high = audience.longitude - width, audience.longitude + width
            conditions.append(L.longitude.between(low, high))
    return conditions


def matching(audience: Audience, *columns):
    """The companies on the map that fit the audience, with their counts."""
    counts = contact_counts(audience)
    contacts = func.coalesce(counts.c.contacts, 0).label("contacts")
    reachable = func.coalesce(counts.c.reachable, 0).label("reachable")
    join = CompanyRow.id == CompanyLocationRow.company_id
    query = (
        select(*columns, contacts, reachable)
        .select_from(CompanyLocationRow)
        .join(CompanyRow, join)
        .join(
            counts,
            counts.c.company_id == CompanyLocationRow.company_id,
            isouter=not audience.job_title,
        )
        .where(*place_conditions(audience))
    )
    return query, contacts, reachable


def find_leads(session: Session, audience: Audience) -> list[Lead]:
    L = CompanyLocationRow  # noqa: N806
    query, _, _ = matching(audience, L.company_id, L.latitude, L.longitude)
    ids = [row.company_id for row in session.execute(query) if in_circle(row, audience)]
    wanted_title = (audience.job_title or "").lower()
    leads = []
    for start in range(0, len(ids), 1000):
        chunk = ids[start : start + 1000]
        companies = session.scalars(select(CompanyRow).where(CompanyRow.id.in_(chunk)))
        locations = {
            row.company_id: row
            for row in session.scalars(select(L).where(L.company_id.in_(chunk)))
        }
        people = defaultdict(list)
        query = select(ContactRow).where(ContactRow.company_id.in_(chunk))
        for contact in session.scalars(query.order_by(ContactRow.id)):
            if wanted_title in contact.job_title.lower():
                people[contact.company_id].append(contact)
        for company in companies:
            leads.append(Lead(company, locations[company.id], people[company.id]))
    return sorted(leads, key=lambda lead: lead.company.id)


def name_place(first, audience: Audience, nearest_city: str | None = None) -> str:
    """The name of the audience's place, from one of the offices inside it."""
    if first is None:
        return "Circle" if audience.radius_km else "Worldwide"
    if audience.radius_km:
        return f"{audience.radius_km:,.0f} km around {nearest_city}"
    parts = []
    if audience.city:
        parts.append(first.city)
    if audience.region_code and first.region not in parts:
        parts.append(first.region)
    if audience.country_code:
        parts.append(first.country)
    return ", ".join(parts) or "Worldwide"


def describe_place(leads: list[Lead], audience: Audience) -> str:
    if not leads:
        return name_place(None, audience)
    nearest = (
        min(leads, key=lambda lead: distance_to(lead.location, audience))
        if (audience.radius_km)
        else leads[0]
    )
    return name_place(leads[0].location, audience, nearest.location.city)


def size_order(size_range: str) -> float:
    midpoint = companies_service.size_midpoint(size_range)
    return float("inf") if midpoint is None else midpoint


def best_leads(session: Session, audience: Audience) -> list[BestLead]:
    """The people who can be emailed and fit the ideal customer best."""
    if not enrichment_service.list_rules(session):
        return []
    L = CompanyLocationRow  # noqa: N806
    places = select(L.company_id).join(CompanyRow, CompanyRow.id == L.company_id)
    where = [
        contacts_repository.reachable(),
        ContactRow.company_id.in_(places.where(*place_conditions(audience))),
    ]
    if audience.job_title:
        title = audience.job_title.lower()
        where.append(func.lower(ContactRow.job_title).contains(title))
    ranked = enrichment_service.rank(
        session, 5 if not audience.radius_km else 60, where
    )
    best = []
    for score, contact, company in ranked:
        if not score or len(best) == 5:
            break
        if audience.radius_km and not in_circle(session.get(L, company.id), audience):
            continue
        best.append(
            BestLead(
                contact_id=contact.id,
                name=f"{contact.first_name} {contact.last_name}",
                job_title=contact.job_title,
                company_id=company.id,
                company=company.name,
                score=score,
            )
        )
    return best


def area_level(audience: Audience):
    """The columns of the areas one level below the audience's place."""
    L = CompanyLocationRow  # noqa: N806
    if audience.country_code is None:
        return L.country_code, L.country
    if audience.region_code is None:
        return L.region_code, L.region
    return L.city, L.city


def group_areas(session: Session, audience: Audience) -> list[Area]:
    """Adds up the companies and people of each area, inside the database."""
    code, name = area_level(audience)
    L = CompanyLocationRow  # noqa: N806
    query, _, _ = matching(audience, code.label("code"), name.label("name"),
                           L.latitude, L.longitude)  # fmt: skip
    rows = query.subquery()
    per_area = select(
        rows.c.code, rows.c.name, func.count().label("companies"),
        func.sum(rows.c.contacts).label("contacts"),
        func.sum(rows.c.reachable).label("reachable"),
        func.avg(rows.c.latitude).label("latitude"),
        func.avg(rows.c.longitude).label("longitude"),
    ).group_by(rows.c.code, rows.c.name)  # fmt: skip
    areas = [Area.model_validate(row._asdict()) for row in session.execute(per_area)]
    return sorted(areas, key=lambda area: (-area.contacts, area.name))


def overview(session: Session, audience: Audience) -> Overview:
    """Counts, areas and offices of the audience. The database adds them up,
    and only the first MAX_PINS offices are sent: lights() has all of them."""
    L, C = CompanyLocationRow, CompanyRow  # noqa: N806
    columns = (L.company_id, C.name, C.industry, L.city, L.region, L.country,
               L.latitude, L.longitude)  # fmt: skip
    query, contacts, reachable = matching(audience, *columns)
    query = query.order_by(L.company_id)
    if audience.radius_km:
        rows = [row for row in session.execute(query) if in_circle(row, audience)]
        totals = (
            len(rows),
            sum(r.contacts for r in rows),
            sum(r.reachable for r in rows),
        )
        nearest = (
            min(rows, key=lambda r: distance_to(r, audience)).city if rows else None
        )
        rows = rows[:MAX_PINS]
    else:
        # SQL Server does not accept an ORDER BY inside a subquery.
        inner = query.order_by(None).subquery()
        totals = session.execute(
            select(
                func.count(),
                func.coalesce(func.sum(inner.c.contacts), 0),
                func.coalesce(func.sum(inner.c.reachable), 0),
            )  # fmt: skip
        ).one()
        rows, nearest = session.execute(query.limit(MAX_PINS)).all(), None
    has_areas = totals[0] and not audience.city and not audience.radius_km
    return Overview(
        place=name_place(rows[0] if rows else None, audience, nearest),
        companies=totals[0],
        contacts=totals[1],
        reachable=totals[2],
        unlocated=companies_service.count_companies(session)
        - repository.count_locations(session),
        areas=group_areas(session, audience) if has_areas else [],
        pins=[
            Pin(
                company_id=row.company_id,
                name=row.name,
                industry=row.industry,
                city=row.city,
                contacts=row.contacts,
                latitude=row.latitude,
                longitude=row.longitude,
            )  # fmt: skip
            for row in rows
        ],
        best=best_leads(session, audience),
        industries=list(
            session.scalars(select(C.industry).distinct().order_by(C.industry))
        ),
        size_ranges=sorted(
            session.scalars(select(C.size_range).distinct()), key=size_order
        ),
    )


def count_reachable(session: Session, audience: Audience) -> int:
    """How many people of the audience can be emailed, without loading them."""
    L = CompanyLocationRow  # noqa: N806
    query, _, reachable = matching(audience, L.latitude, L.longitude)
    if audience.radius_km:
        rows = session.execute(query)
        return sum(row.reachable for row in rows if in_circle(row, audience))
    inner = query.subquery()
    return session.scalar(select(func.coalesce(func.sum(inner.c.reachable), 0)))


def lights(session: Session, audience: Audience) -> list[tuple[float, float]]:
    """Where every office of the audience is, rounded to about a kilometre:
    enough to draw them as city lights."""
    L = CompanyLocationRow  # noqa: N806
    query, _, _ = matching(audience, L.longitude, L.latitude)
    return [
        (round(row.longitude, 2), round(row.latitude, 2))
        for row in session.execute(query)
        if in_circle(row, audience)
    ]


def plain(text: str) -> str:
    """Lower case without accents, so "cordoba" finds "Córdoba"."""
    letters = unicodedata.normalize("NFD", text.casefold())
    return "".join(c for c in letters if not unicodedata.combining(c))


_places: tuple[int, list[tuple[str, str, SearchResult]]] = (-1, [])


def place_index(session: Session) -> list[tuple[str, str, SearchResult]]:
    """Every country, region and city with offices, kept in memory until the
    number of offices changes."""
    global _places
    count = repository.count_locations(session)
    if _places[0] == count:
        return _places[1]
    L = CompanyLocationRow  # noqa: N806
    rows = session.execute(
        select(L.country_code, L.country, L.region_code, L.region, L.city).distinct()
    )
    found: dict[tuple, tuple[str, str, SearchResult]] = {}
    for row in rows:
        country = {"country_code": row.country_code, "country": row.country}
        region = country | {"region_code": row.region_code, "region": row.region}
        city = region | {"city": row.city}
        options = [
            ("country", row.country, "Country", country),
            ("region", row.region, f"Region, {row.country}", region),
            ("city", row.city, f"City, {row.country}", city),
        ]
        for kind, name, detail, place in options:
            key = (kind, *place.values())
            if key not in found:
                result = SearchResult(kind=kind, name=name, detail=detail, **place)
                found[key] = (plain(name), kind, result)
    _places = (count, list(found.values()))
    return _places[1]


def search(session: Session, text: str, limit: int = 8) -> list[SearchResult]:
    """Finds countries, regions, cities and companies on the map by name. Names
    that start with the text go first, and bigger places go before smaller ones."""
    wanted = plain(text.strip())
    if not wanted:
        return []
    found = [result for name, _, result in place_index(session) if wanted in name]
    L, C = CompanyLocationRow, CompanyRow  # noqa: N806
    name = func.lower(C.name)
    for condition in (name.startswith(text.strip().lower()), name.contains(wanted)):
        query = (
            select(C.id, C.name, L)
            .join(L, L.company_id == C.id)
            .where(condition)
            .order_by(C.id)
            .limit(limit)
        )
        for company_id, company_name, row in session.execute(query):
            found.append(
                SearchResult(
                    kind="company",
                    name=company_name,
                    detail=f"{row.city}, {row.country}",
                    company_id=company_id,
                    country_code=row.country_code,
                    country=row.country,
                    region_code=row.region_code,
                    region=row.region,
                    city=row.city,
                )  # fmt: skip
            )
    unique = {
        (r.kind, r.name, r.country_code, r.region_code, r.city, r.company_id): r
        for r in found
    }
    kinds = ["country", "city", "region", "company"]
    ranked = sorted(
        unique.values(),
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
            for contact in contacts_service.list_contacts(
                session, company_id=company_id
            )
        ],
    )
