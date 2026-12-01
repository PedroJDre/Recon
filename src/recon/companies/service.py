from sqlalchemy.orm import Session

from recon.companies import repository
from recon.companies.models import CompanyRow
from recon.companies.schemas import NewCompany


def create_company(session: Session, new: NewCompany) -> CompanyRow:
    if repository.find_company(session, new.name, new.country) is not None:
        raise ValueError(f"{new.name} in {new.country} is already registered")
    company = CompanyRow(**new.model_dump())
    return repository.add_company(session, company)


def list_companies(session: Session) -> list[CompanyRow]:
    return repository.list_companies(session)
