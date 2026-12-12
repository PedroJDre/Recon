from sqlalchemy import func, select
from sqlalchemy.orm import Session

from recon.territory.models import CompanyLocationRow


def list_locations(
    session: Session,
    country_code: str | None = None,
    region_code: str | None = None,
    city: str | None = None,
) -> list[CompanyLocationRow]:
    query = select(CompanyLocationRow).order_by(CompanyLocationRow.company_id)
    if country_code is not None:
        query = query.where(CompanyLocationRow.country_code == country_code)
    if region_code is not None:
        query = query.where(CompanyLocationRow.region_code == region_code)
    if city is not None:
        query = query.where(CompanyLocationRow.city == city)
    return list(session.scalars(query))


def count_locations(session: Session) -> int:
    return session.scalar(select(func.count()).select_from(CompanyLocationRow)) or 0


def get_location(session: Session, company_id: int) -> CompanyLocationRow | None:
    return session.get(CompanyLocationRow, company_id)


def save_location(session: Session, location: CompanyLocationRow) -> CompanyLocationRow:
    session.add(location)
    session.commit()
    session.refresh(location)
    return location


def delete_location(session: Session, location: CompanyLocationRow) -> None:
    session.delete(location)
    session.commit()
