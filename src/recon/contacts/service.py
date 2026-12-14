from hashlib import sha256

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from recon.companies import service as companies_service
from recon.contacts import repository
from recon.contacts.models import ContactRow
from recon.contacts.schemas import ContactStats, NewContact
from recon.users import service as users_service


def validate_company(session: Session, company_id: int) -> None:
    try:
        companies_service.get_company(session, company_id)
    except LookupError:
        raise ValueError(f"there is no company with id {company_id}") from None


def validate_owner(session: Session, owner_id: int | None) -> None:
    if owner_id is not None and users_service.get_user(session, owner_id) is None:
        raise ValueError(f"there is no user with id {owner_id}")


def create_contact(session: Session, new: NewContact) -> ContactRow:
    validate_company(session, new.company_id)
    validate_owner(session, new.owner_id)
    contact = ContactRow(**new.model_dump())
    return repository.add_contact(session, contact)


def list_contacts(
    session: Session, skip: int = 0, limit: int | None = None, **filters
) -> list[ContactRow]:
    """Filters: text (name, email or job title), company_id, ids and status
    (reachable, no_email or opted_out)."""
    return repository.list_contacts(session, skip, limit, **filters)


def count_contacts(session: Session, **filters) -> int:
    return repository.count_contacts(session, **filters)[0]


def get_contact(session: Session, contact_id: int) -> ContactRow:
    contact = repository.get_contact(session, contact_id)

    if contact is None:
        raise ValueError(f"there is no contact with id {contact_id}")

    return contact


def update_contact(session: Session, contact_id: int, new: NewContact) -> ContactRow:
    contact = get_contact(session, contact_id)
    validate_company(session, new.company_id)
    validate_owner(session, new.owner_id)

    if "owner_id" not in new.model_fields_set:
        new.owner_id = contact.owner_id

    for field, value in new.model_dump().items():
        setattr(contact, field, value)

    return repository.update_contact(session, contact)


def opt_out_contact(session: Session, contact_id: int) -> ContactRow:
    contact = get_contact(session, contact_id)
    contact.opted_out = True
    return repository.update_contact(session, contact)


def is_reachable(contact: ContactRow) -> bool:
    return bool(contact.email and contact.email.strip()) and not contact.opted_out


def contact_stats(session: Session, company_id: int | None = None) -> ContactStats:
    if company_id is not None:
        validate_company(session, company_id)
    total, reachable = repository.count_contacts(session, company_id=company_id)
    percentage = round(reachable / total * 100, 2) if total else 0.0

    return ContactStats(
        total_contacts=total,
        reachable_contacts=reachable,
        reachability_percentage=percentage,
    )


def email_fingerprint(email: str | None) -> str | None:
    normalized = (email or "").strip().lower()

    if not normalized:
        return None

    return sha256(normalized.encode("utf-8")).hexdigest()


def is_erased(session: Session, email: str | None) -> bool:
    """Check whether an email belongs to a previously erased contact."""
    fingerprint = email_fingerprint(email)
    return fingerprint is not None and repository.is_erased(session, fingerprint)


def erased_fingerprints(session: Session) -> set[str]:
    """The fingerprints of every erased contact, for bulk imports."""
    return repository.list_erased(session)


class ContactInUseError(ValueError):
    """The contact has related records and cannot be deleted."""


def delete_contact(session: Session, contact_id: int) -> None:
    contact = get_contact(session, contact_id)

    try:
        repository.delete_contact(session, contact, email_fingerprint(contact.email))
    except IntegrityError:
        session.rollback()
        raise ContactInUseError(f"contact {contact_id} has related records") from None
