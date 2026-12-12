from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from recon.pipeline.models import PipelineEntryRow, StageChangeRow


def add_entry(session: Session, entry: PipelineEntryRow) -> PipelineEntryRow:
    """Sends the new entry to the database so it gets an id, without committing.
    save_entry commits it together with its first stage change."""
    session.add(entry)
    try:
        session.flush()
    except IntegrityError:
        session.rollback()
        raise
    return entry


def list_entries(session: Session) -> list[PipelineEntryRow]:
    query = select(PipelineEntryRow).order_by(PipelineEntryRow.id)
    return list(session.scalars(query))


def list_entries_of(session: Session, contact_ids: list[int]) -> list[PipelineEntryRow]:
    query = (
        select(PipelineEntryRow)
        .where(PipelineEntryRow.contact_id.in_(contact_ids))
        .order_by(PipelineEntryRow.id)
    )
    return list(session.scalars(query))


def add_entries(session: Session, entries: list[PipelineEntryRow]) -> None:
    """Adds many entries without committing: the caller decides when to save."""
    session.add_all(entries)
    session.flush()


def get_entry(session: Session, entry_id: int) -> PipelineEntryRow | None:
    return session.get(PipelineEntryRow, entry_id)


def save_entry(session: Session, entry: PipelineEntryRow) -> PipelineEntryRow:
    session.commit()
    session.refresh(entry)
    return entry


def delete_entry(session: Session, entry: PipelineEntryRow) -> None:
    session.delete(entry)
    session.commit()


def add_stage_change(session: Session, change: StageChangeRow) -> None:
    """Adds a stage change to the session. It is saved with the next commit."""
    session.add(change)


def list_all_stage_changes(session: Session) -> list[StageChangeRow]:
    query = select(StageChangeRow).order_by(StageChangeRow.id)
    return list(session.scalars(query))


def list_stage_changes_of(
    session: Session, contact_ids: list[int]
) -> list[StageChangeRow]:
    query = (
        select(StageChangeRow)
        .join(PipelineEntryRow, StageChangeRow.entry_id == PipelineEntryRow.id)
        .where(PipelineEntryRow.contact_id.in_(contact_ids))
    )
    return list(session.scalars(query))


def list_stage_changes(session: Session, entry_id: int) -> list[StageChangeRow]:
    query = (
        select(StageChangeRow)
        .where(StageChangeRow.entry_id == entry_id)
        .order_by(StageChangeRow.id)
    )
    return list(session.scalars(query))
