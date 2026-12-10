"""The rules for outreach.

Other modules that need outreach data should call functions in THIS file,
never repository.py or models.py directly.
"""

from string import Formatter

from sqlalchemy.orm import Session

from recon.companies import service as companies_service
from recon.contacts import service as contacts_service
from recon.outreach import repository
from recon.outreach.models import DraftRow, TemplateRow
from recon.outreach.schemas import NewDraft, NewTemplate

# The only blanks a template may use. When we build drafts, these get filled
# with real data from the contacts and companies modules.
ALLOWED_PLACEHOLDERS = {
    "first_name",
    "last_name",
    "job_title",
    "company_name",
    "sender_name",
}


class TemplateError(ValueError):
    """Raised when a template breaks one of our rules."""


class TemplateNameTaken(TemplateError):
    """Raised when a template with the same name already exists."""


class OutreachNotFound(LookupError):
    """Raised when a referenced template or contact does not exist."""


def find_placeholders(text: str) -> set[str]:
    """Return the names inside {curly braces}.

    Example: 'Hi {first_name}' -> {'first_name'}
    """
    try:
        return {
            field for _, field, _, _ in Formatter().parse(text) if field is not None
        }
    except ValueError as exc:
        raise TemplateError(f"Broken curly braces in template: {exc}") from exc


def create_template(db: Session, data: NewTemplate) -> TemplateRow:
    name = data.name.strip()
    if not name:
        raise TemplateError("Template name cannot be blank.")

    used = find_placeholders(data.subject) | find_placeholders(data.body)
    unknown = used - ALLOWED_PLACEHOLDERS
    if unknown:
        raise TemplateError(
            f"Unknown placeholders: {sorted(unknown)}. "
            f"Allowed: {sorted(ALLOWED_PLACEHOLDERS)}."
        )

    if repository.get_template_by_name(db, name):
        raise TemplateNameTaken(f"A template called '{name}' already exists.")

    return repository.create_template(
        db, name=name, subject=data.subject, body=data.body
    )


def list_templates(db: Session, skip: int = 0, limit: int = 100) -> list[TemplateRow]:
    return repository.list_templates(db, skip=skip, limit=limit)


def render_text(text: str, values: dict[str, str]) -> str:
    """Fill allowed placeholders with concrete string values."""
    return text.format(**values)


def create_draft(db: Session, data: NewDraft) -> DraftRow:
    sender = data.sender_name.strip()
    if not sender:
        raise TemplateError("Sender name cannot be blank.")

    template = repository.get_template_by_id(db, data.template_id)
    if template is None:
        raise OutreachNotFound(f"Template {data.template_id} not found.")

    contacts = contacts_service.list_contacts(db)
    contact = next((c for c in contacts if c.id == data.contact_id), None)
    if contact is None:
        raise OutreachNotFound(f"Contact {data.contact_id} not found.")

    if contact.opted_out:
        raise TemplateError("This contact has opted out of outreach.")

    companies = companies_service.list_companies(db)
    company = next((co for co in companies if co.id == contact.company_id), None)

    values = {
        "first_name": getattr(contact, "first_name", "") or "",
        "last_name": getattr(contact, "last_name", "") or "",
        "job_title": getattr(contact, "job_title", "")
        or getattr(contact, "role", "")
        or "",
        "company_name": getattr(company, "name", "") if company else "",
        "sender_name": sender,
    }

    rendered_subject = render_text(template.subject, values)
    rendered_body = render_text(template.body, values)

    return repository.create_draft(
        db,
        template_id=template.id,
        contact_id=contact.id,
        sender_name=sender,
        subject=rendered_subject,
        body=rendered_body,
    )


def list_drafts(db: Session, skip: int = 0, limit: int = 100) -> list[DraftRow]:
    return repository.list_drafts(db, skip=skip, limit=limit)
