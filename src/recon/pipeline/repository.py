from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from recon.pipeline.models import PipelineEntryRow


def add_entry(session: Session, entry: PipelineEntryRow) -> PipelineEntryRow:
    session.add(entry)
    try:
        session.commit()
    except IntegrityError:
        session.rollback()
        raise
    session.refresh(entry)
    return entry


def list_entries(session: Session) -> list[PipelineEntryRow]:
    query = select(PipelineEntryRow).order_by(PipelineEntryRow.id)
    return list(session.scalars(query))


def get_entry(session: Session, entry_id: int) -> PipelineEntryRow | None:
    return session.get(PipelineEntryRow, entry_id)


def save_entry(session: Session, entry: PipelineEntryRow) -> PipelineEntryRow:
    session.commit()
    session.refresh(entry)
    return entry


def delete_entry(session: Session, entry: PipelineEntryRow) -> None:
    session.delete(entry)
    session.commit()
