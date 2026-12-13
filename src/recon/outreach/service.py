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
    CompanyDraftCount,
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
    if not subject.strip() or not body.strip():
        raise TemplateError("Template subject and body cannot be blank.")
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

    found = contacts_service.list_contacts(db, ids=[data.contact_id])
    contact = found[0] if found else None
    if contact is None:
        raise OutreachNotFound(f"Contact {data.contact_id} not found.")

    if contact.opted_out:
        raise TemplateError("This contact has opted out of outreach.")

    companies = companies_service.list_companies(db, ids=[contact.company_id])
    company = companies[0] if companies else None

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


def create_drafts(
    db: Session, template_id: int, contact_ids: list[int], sender_name: str
) -> list[DraftRow]:
    """Write one draft per contact, skipping the ones who opted out.

    The drafts are not committed: the caller saves them with its own records.
    """
    template = get_template(db, template_id)
    contacts = []
    for start in range(0, len(contact_ids), 1000):
        chunk = contact_ids[start : start + 1000]
        contacts += contacts_service.list_contacts(db, ids=chunk)
    company_ids = sorted({contact.company_id for contact in contacts})
    companies = {}
    for start in range(0, len(company_ids), 1000):
        chunk = company_ids[start : start + 1000]
        for company in companies_service.list_companies(db, ids=chunk):
            companies[company.id] = company.name
    drafts = []
    for contact in sorted(contacts, key=lambda c: c.id):
        if contact.opted_out:
            continue
        values = {
            "first_name": contact.first_name,
            "last_name": contact.last_name,
            "job_title": contact.job_title,
            "company_name": companies[contact.company_id],
            "sender_name": sender_name,
        }
        drafts.append(
            DraftRow(
                template_id=template.id,
                contact_id=contact.id,
                sender_name=sender_name,
                subject=render_text(template.subject, values),
                body=render_text(template.body, values),
            )
        )
    return repository.add_drafts(db, drafts)


def list_draft_contacts(db: Session, draft_ids: list[int]) -> list[int]:
    """The ids of the contacts these drafts were written for."""
    return repository.list_draft_contacts(db, draft_ids)


def list_drafts(
    db: Session,
    skip: int = 0,
    limit: int = 100,
    contact_id: int | None = None,
    company_id: int | None = None,
) -> list[DraftRow]:
    contact_ids = None

    if company_id is not None:
        contact_ids = {
            contact.id
            for contact in contacts_service.list_contacts(db, company_id=company_id)
        }

    if contact_id is not None:
        contact_ids = (
            {contact_id} if contact_ids is None else contact_ids & {contact_id}
        )

    return repository.list_drafts(db, skip=skip, limit=limit, contact_ids=contact_ids)


def get_stats(db: Session) -> OutreachStats:
    templates = repository.list_templates(db, limit=None)
    drafts = repository.list_drafts(db, limit=None)
    # Only the people with drafts and their companies are loaded: with many
    # thousands of contacts, the rest are counted by the database.
    drafted = sorted({draft.contact_id for draft in drafts})
    contacts = []
    for start in range(0, len(drafted), 1000):
        contacts += contacts_service.list_contacts(
            db, ids=drafted[start : start + 1000]
        )
    contacts_by_id = {contact.id: contact for contact in contacts}
    company_ids = sorted({contact.company_id for contact in contacts})
    companies = []
    for start in range(0, len(company_ids), 1000):
        chunk = company_ids[start : start + 1000]
        companies += companies_service.list_companies(db, ids=chunk)

    eligible_count = contacts_service.contact_stats(db).reachable_contacts
    eligible = {
        contact.id for contact in contacts if contacts_service.is_reachable(contact)
    }

    by_template: dict[int, int] = {}
    by_company: dict[int, int] = {}
    unique_contacts: set[int] = set()

    for draft in drafts:
        unique_contacts.add(draft.contact_id)

        by_template[draft.template_id] = by_template.get(draft.template_id, 0) + 1

        contact = contacts_by_id.get(draft.contact_id)

        if contact is not None:
            company_id = contact.company_id
            by_company[company_id] = by_company.get(company_id, 0) + 1

    covered = eligible & unique_contacts

    coverage = round(len(covered) / eligible_count * 100, 2) if eligible_count else 0.0

    return OutreachStats(
        total_templates=len(templates),
        total_drafts=len(drafts),
        unique_contacts_reached=len(unique_contacts),
        eligible_contacts=eligible_count,
        contacts_with_drafts=len(covered),
        coverage_percentage=coverage,
        drafts_by_template=[
            TemplateDraftCount(
                template_id=template.id,
                template_name=template.name,
                draft_count=by_template.get(template.id, 0),
            )
            for template in templates
        ],
        drafts_by_company=[
            CompanyDraftCount(
                company_id=company.id,
                company_name=company.name,
                draft_count=by_company.get(company.id, 0),
            )
            for company in companies
        ],
    )
