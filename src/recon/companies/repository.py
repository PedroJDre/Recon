from sqlalchemy import Select, func, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from recon.companies.models import CompanyRow


def add_company(session: Session, company: CompanyRow) -> CompanyRow:
    session.add(company)
    session.commit()
    session.refresh(company)
    return company


def find_company(session: Session, name: str, country: str) -> CompanyRow | None:
    query = select(CompanyRow).where(
        CompanyRow.name == name, CompanyRow.country == country
    )
    return session.scalars(query).first()


def filtered(
    query: Select,
    text: str | None = None,
    industry: str | None = None,
    country: str | None = None,
    ids: list[int] | None = None,
) -> Select:
    if text:
        words = text.lower()
        columns = [CompanyRow.name, CompanyRow.industry, CompanyRow.country]
        query = query.where(
            or_(
                *(func.lower(column).contains(words) for column in columns),
                func.lower(CompanyRow.website).contains(words),
            )
        )
    if industry:
        query = query.where(CompanyRow.industry == industry)
    if country:
        query = query.where(CompanyRow.country == country)
    if ids is not None:
        query = query.where(CompanyRow.id.in_(ids))
    return query


def list_companies(
    session: Session, skip: int = 0, limit: int | None = None, **filters
) -> list[CompanyRow]:
    query = filtered(select(CompanyRow), **filters).order_by(CompanyRow.id)
    return list(session.scalars(query.offset(skip).limit(limit)))


def count_companies(session: Session, **filters) -> int:
    query = filtered(select(func.count()).select_from(CompanyRow), **filters)
    return session.scalar(query) or 0


def count_by(session: Session, column) -> dict[str, int]:
    """How many companies have each value of a column, most common first."""
    query = select(column, func.count()).group_by(column)
    counts = sorted(session.execute(query), key=lambda row: (-row[1], row[0]))
    return dict(counts)


def get_company(session: Session, company_id: int) -> CompanyRow | None:
    return session.get(CompanyRow, company_id)


def save_company(session: Session, company: CompanyRow) -> CompanyRow:
    session.commit()
    session.refresh(company)
    return company


def delete_company(session: Session, company: CompanyRow) -> None:
    session.delete(company)
    try:
        session.commit()
    except IntegrityError:
        session.rollback()
        raise
