"""Reads from and writes to the database. No business rules here."""
from sqlalchemy import select
from sqlalchemy.orm import Session

from recon.outreach.models import Template


def create_template(db: Session, name: str, subject: str, body: str) -> Template:
    template = Template(name=name, subject=subject, body=body)
    db.add(template)
    db.commit()
    db.refresh(template)
    return template


def get_template_by_name(db: Session, name: str) -> Template | None:
    return db.scalar(select(Template).where(Template.name == name))


def list_templates(db: Session, skip: int = 0, limit: int = 100) -> list[Template]:
    query = select(Template).order_by(Template.id).offset(skip).limit(limit)
    return list(db.scalars(query))
