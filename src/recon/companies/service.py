from sqlalchemy.exc import IntegrityError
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


def get_company(session: Session, company_id: int) -> CompanyRow:
    company = repository.get_company(session, company_id)
    if company is None:
        raise LookupError(f"there is no company with id {company_id}")
    return company


def update_company(session: Session, company_id: int, new: NewCompany) -> CompanyRow:
    company = get_company(session, company_id)
    other = repository.find_company(session, new.name, new.country)
    if other is not None and other.id != company.id:
        raise ValueError(f"{new.name} in {new.country} is already registered")
    for field, value in new.model_dump().items():
        setattr(company, field, value)
    return repository.save_company(session, company)


def delete_company(session: Session, company_id: int) -> None:
    company = get_company(session, company_id)
    try:
        repository.delete_company(session, company)
    except IntegrityError:
        raise ValueError(
            f"{company.name} is still used by contacts or outreach drafts"
        ) from None
