from sqlalchemy.orm import Session

from recon.companies import service as companies_service
from recon.contacts import repository
from recon.contacts.models import ContactRow
from recon.contacts.schemas import NewContact


def create_contact(session: Session, new: NewContact) -> ContactRow:
    companies = companies_service.list_companies(session)

    if not any(company.id == new.company_id for company in companies):
        raise ValueError(f"there is no company with id {new.company_id}")

    contact = ContactRow(**new.model_dump())
    return repository.add_contact(session, contact)


def list_contacts(session: Session) -> list[ContactRow]:
    return repository.list_contacts(session)
