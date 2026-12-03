"""The rules for outreach.

Other modules that need outreach data should call functions in THIS file,
never repository.py or models.py directly.
"""

from string import Formatter

from sqlalchemy.orm import Session

from recon.outreach import repository
from recon.outreach.models import TemplateRow
from recon.outreach.schemas import NewTemplate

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


def find_placeholders(text: str) -> set[str]:
    """Return the names inside {curly braces}.

    Example: 'Hi {first_name}' -> {'first_name'}
    """
    try:
        return {
            field for _, field, _, _ in Formatter().parse(text) if field is not None
        }
    except ValueError as exc:  # e.g. a lone "{" with no closing "}"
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
