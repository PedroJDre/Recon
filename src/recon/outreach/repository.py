"""Reads from and writes to the database. No business rules here."""

from sqlalchemy import select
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


def list_templates(db: Session, skip: int = 0, limit: int = 100) -> list[TemplateRow]:
    query = select(TemplateRow).order_by(TemplateRow.id).offset(skip).limit(limit)
    return list(db.scalars(query))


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


def list_drafts(db: Session, skip: int = 0, limit: int = 100) -> list[DraftRow]:
    query = select(DraftRow).order_by(DraftRow.id).offset(skip).limit(limit)
    return list(db.scalars(query))
