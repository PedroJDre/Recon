from sqlalchemy import Select, case, false, func, or_, select, true
from sqlalchemy.orm import Session

from recon.contacts.models import ContactRow, ErasedContactRow


def add_contact(session: Session, contact: ContactRow) -> ContactRow:
    session.add(contact)
    session.commit()
    session.refresh(contact)
    return contact


def filtered(
    query: Select,
    text: str | None = None,
    company_id: int | None = None,
    ids: list[int] | None = None,
    status: str | None = None,
) -> Select:
    if text:
        words = text.lower()
        query = query.where(
            or_(
                func.lower(ContactRow.first_name + " " + ContactRow.last_name).contains(
                    words
                ),
                func.lower(ContactRow.email).contains(words),
                func.lower(ContactRow.job_title).contains(words),
            )
        )
    if company_id is not None:
        query = query.where(ContactRow.company_id == company_id)
    if ids is not None:
        query = query.where(ContactRow.id.in_(ids))
    if status == "reachable":
        query = query.where(reachable())
    elif status == "opted_out":
        query = query.where(ContactRow.opted_out == true())
    elif status == "no_email":
        no_email = (ContactRow.email.is_(None)) | (func.trim(ContactRow.email) == "")
        query = query.where(no_email, ContactRow.opted_out == false())
    return query


def list_contacts(
    session: Session, skip: int = 0, limit: int | None = None, **filters
) -> list[ContactRow]:
    query = filtered(select(ContactRow), **filters).order_by(ContactRow.id)
    return list(session.scalars(query.offset(skip).limit(limit)))


def reachable():
    """The condition for a contact who can be emailed."""
    return (
        (ContactRow.email.is_not(None))
        & (func.trim(ContactRow.email) != "")
        & (ContactRow.opted_out == false())
    )


def count_contacts(session: Session, **filters) -> tuple[int, int]:
    """How many contacts match, and how many of them can be emailed."""
    query = select(
        func.count(), func.coalesce(func.sum(case((reachable(), 1), else_=0)), 0)
    ).select_from(ContactRow)
    total, can_email = session.execute(filtered(query, **filters)).one()
    return total, int(can_email)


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
