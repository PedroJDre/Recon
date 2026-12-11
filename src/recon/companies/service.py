from collections import Counter

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from recon.companies import repository
from recon.companies.models import CompanyRow
from recon.companies.schemas import MarketSummary, NewCompany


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


def size_midpoint(size_range: str) -> float | None:
    """The middle of a size range: "11-50" gives 30.5 and "10001+" gives 10001.
    Returns None when the text is not a range."""
    text = size_range.replace(",", "").strip()
    if text.endswith("+"):
        low = text[:-1]
        return float(low) if low.isdigit() else None
    low, separator, high = text.partition("-")
    if separator and low.isdigit() and high.isdigit():
        return (int(low) + int(high)) / 2
    return None


def market_summary(session: Session) -> MarketSummary:
    companies = repository.list_companies(session)
    sizes = [size_midpoint(company.size_range) for company in companies]
    known_sizes = [size for size in sizes if size is not None]
    average_size = (
        round(sum(known_sizes) / len(known_sizes), 1) if known_sizes else None
    )
    return MarketSummary(
        total=len(companies),
        by_industry=dict(Counter(c.industry for c in companies).most_common()),
        by_country=dict(Counter(c.country for c in companies).most_common()),
        average_size=average_size,
    )
