from sqlalchemy import select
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


def list_companies(session: Session) -> list[CompanyRow]:
    query = select(CompanyRow).order_by(CompanyRow.id)
    return list(session.scalars(query))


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
