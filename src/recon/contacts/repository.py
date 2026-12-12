from sqlalchemy import select
from sqlalchemy.orm import Session

from recon.contacts.models import ContactRow, ErasedContactRow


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


def list_erased(session: Session) -> set[str]:
    return set(session.scalars(select(ErasedContactRow.email_hash)))


def is_erased(session: Session, email_hash: str) -> bool:
    return session.get(ErasedContactRow, email_hash) is not None


def delete_contact(
    session: Session,
    contact: ContactRow,
    email_hash: str | None = None,
) -> None:
    if email_hash is not None and not is_erased(session, email_hash):
        session.add(ErasedContactRow(email_hash=email_hash))

    session.delete(contact)
    session.commit()
