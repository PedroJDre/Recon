"""Reads from and writes to the database. No business rules here."""

from sqlalchemy import select
from sqlalchemy.orm import Session

from recon.outreach.models import TemplateRow


def create_template(db: Session, name: str, subject: str, body: str) -> TemplateRow:
    template = TemplateRow(name=name, subject=subject, body=body)
    db.add(template)
    db.commit()
    db.refresh(template)
    return template


def get_template_by_name(db: Session, name: str) -> TemplateRow | None:
    return db.scalar(select(TemplateRow).where(TemplateRow.name == name))


def list_templates(db: Session, skip: int = 0, limit: int = 100) -> list[TemplateRow]:
    query = select(TemplateRow).order_by(TemplateRow.id).offset(skip).limit(limit)
    return list(db.scalars(query))
