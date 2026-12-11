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
from recon.outreach.schemas import (
    NewDraft,
    NewTemplate,
    OutreachStats,
    TemplateDraftCount,
    UpdateTemplate,
)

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


class TemplateInUse(TemplateError):
    """Raised when deleting a template that still has generated drafts."""


class OutreachNotFound(LookupError):
    """Raised when a referenced template or contact does not exist."""


def find_placeholders(text: str) -> set[str]:
    """Return the names inside {curly braces}."""
    try:
        return {
            field for _, field, _, _ in Formatter().parse(text) if field is not None
        }
    except ValueError as exc:
        raise TemplateError(f"Broken curly braces in template: {exc}") from exc


def _validate_placeholders(subject: str, body: str) -> None:
    used = find_placeholders(subject) | find_placeholders(body)
    unknown = used - ALLOWED_PLACEHOLDERS
    if unknown:
        raise TemplateError(
            f"Unknown placeholders: {sorted(unknown)}. "
            f"Allowed: {sorted(ALLOWED_PLACEHOLDERS)}."
        )


def create_template(db: Session, data: NewTemplate) -> TemplateRow:
    name = data.name.strip()
    if not name:
        raise TemplateError("Template name cannot be blank.")

    _validate_placeholders(data.subject, data.body)

    if repository.get_template_by_name(db, name):
        raise TemplateNameTaken(f"A template called '{name}' already exists.")

    return repository.create_template(
        db, name=name, subject=data.subject, body=data.body
    )


def get_template(db: Session, template_id: int) -> TemplateRow:
    template = repository.get_template_by_id(db, template_id)
    if template is None:
        raise OutreachNotFound(f"Template {template_id} not found.")
    return template


def list_templates(db: Session, skip: int = 0, limit: int = 100) -> list[TemplateRow]:
    return repository.list_templates(db, skip=skip, limit=limit)


def update_template(db: Session, template_id: int, data: UpdateTemplate) -> TemplateRow:
    template = get_template(db, template_id)

    clean_name: str | None = None
    if data.name is not None:
        clean_name = data.name.strip()
        if not clean_name:
            raise TemplateError("Template name cannot be blank.")
        existing = repository.get_template_by_name(db, clean_name)
        if existing is not None and existing.id != template_id:
            raise TemplateNameTaken(f"A template called '{clean_name}' already exists.")

    new_subject = data.subject if data.subject is not None else template.subject
    new_body = data.body if data.body is not None else template.body
    _validate_placeholders(new_subject, new_body)

    return repository.update_template(
        db,
        template,
        name=clean_name,
        subject=data.subject,
        body=data.body,
    )


def delete_template(db: Session, template_id: int) -> None:
    template = get_template(db, template_id)
    draft_count = repository.count_drafts_for_template(db, template_id)
    if draft_count > 0:
        raise TemplateInUse(
            f"Cannot delete template '{template.name}' ({draft_count} drafts exist)."
        )
    repository.delete_template(db, template)


def render_text(text: str, values: dict[str, str]) -> str:
    """Fill allowed placeholders with concrete string values."""
    return text.format(**values)


def create_draft(db: Session, data: NewDraft) -> DraftRow:
    sender = data.sender_name.strip()
    if not sender:
        raise TemplateError("Sender name cannot be blank.")

    template = get_template(db, data.template_id)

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


def get_stats(db: Session) -> OutreachStats:
    templates = repository.list_templates(db, skip=0, limit=1000)
    drafts = repository.list_drafts(db, skip=0, limit=10000)

    counts_by_template_id: dict[int, int] = {}
    unique_contacts: set[int] = set()
    for draft in drafts:
        counts_by_template_id[draft.template_id] = (
            counts_by_template_id.get(draft.template_id, 0) + 1
        )
        unique_contacts.add(draft.contact_id)

    breakdown = [
        TemplateDraftCount(
            template_id=t.id,
            template_name=t.name,
            draft_count=counts_by_template_id.get(t.id, 0),
        )
        for t in templates
    ]

    return OutreachStats(
        total_templates=len(templates),
        total_drafts=len(drafts),
        unique_contacts_reached=len(unique_contacts),
        drafts_by_template=breakdown,
    )
