from sqlalchemy import select
from sqlalchemy.orm import Session

from recon.contacts.models import ContactRow


def add_contact(session: Session, contact: ContactRow) -> ContactRow:
    session.add(contact)
    session.commit()
    session.refresh(contact)
    return contact


def list_contacts(session: Session) -> list[ContactRow]:
    query = select(ContactRow).order_by(ContactRow.id)
    return list(session.scalars(query))


def get_contact(session: Session, contact_id: int) -> ContactRow | None:
    return session.get(ContactRow, contact_id)


def update_contact(session: Session, contact: ContactRow) -> ContactRow:
    session.commit()
    session.refresh(contact)
    return contact


def delete_contact(session: Session, contact: ContactRow) -> None:
    session.delete(contact)
    session.commit()
