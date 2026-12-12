"""Reads from and writes to the database. No business rules here."""

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from recon.outreach.models import DraftRow, TemplateRow


def create_template(db: Session, name: str, subject: str, body: str) -> TemplateRow:
    template = TemplateRow(name=name, subject=subject, body=body)
    db.add(template)
    db.commit()
    db.refresh(template)
    return template


def get_template_by_id(db: Session, template_id: int) -> TemplateRow | None:
    return db.get(TemplateRow, template_id)


def get_template_by_name(db: Session, name: str) -> TemplateRow | None:
    return db.scalar(select(TemplateRow).where(TemplateRow.name == name))


def list_templates(
    db: Session, skip: int = 0, limit: int | None = 100
) -> list[TemplateRow]:
    query = select(TemplateRow).order_by(TemplateRow.id).offset(skip).limit(limit)
    return list(db.scalars(query))


def update_template(
    db: Session,
    template: TemplateRow,
    name: str | None = None,
    subject: str | None = None,
    body: str | None = None,
) -> TemplateRow:
    if name is not None:
        template.name = name
    if subject is not None:
        template.subject = subject
    if body is not None:
        template.body = body
    db.commit()
    db.refresh(template)
    return template


def count_drafts_for_template(db: Session, template_id: int) -> int:
    query = select(func.count(DraftRow.id)).where(DraftRow.template_id == template_id)
    return int(db.scalar(query) or 0)


def delete_template(db: Session, template: TemplateRow) -> None:
    db.delete(template)
    db.commit()


def create_draft(
    db: Session,
    template_id: int,
    contact_id: int,
    sender_name: str,
    subject: str,
    body: str,
) -> DraftRow:
    draft = DraftRow(
        template_id=template_id,
        contact_id=contact_id,
        sender_name=sender_name,
        subject=subject,
        body=body,
    )
    db.add(draft)
    db.commit()
    db.refresh(draft)
    return draft


def add_drafts(db: Session, drafts: list[DraftRow]) -> list[DraftRow]:
    """Add many drafts without committing: the caller decides when to save."""
    db.add_all(drafts)
    db.flush()
    return drafts


def list_draft_contacts(db: Session, draft_ids: list[int]) -> list[int]:
    query = select(DraftRow.contact_id).where(DraftRow.id.in_(draft_ids))
    return list(db.scalars(query))


def list_drafts(
    db: Session,
    skip: int = 0,
    limit: int | None = 100,
    contact_ids: set[int] | None = None,
) -> list[DraftRow]:
    query = select(DraftRow)

    if contact_ids is not None:
        query = query.where(DraftRow.contact_id.in_(contact_ids))

    query = query.order_by(DraftRow.id).offset(skip).limit(limit)
    return list(db.scalars(query))
