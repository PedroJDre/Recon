from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from recon.pipeline import repository
from recon.pipeline.models import PipelineEntryRow, StageChangeRow
from recon.pipeline.schemas import NewPipelineEntry, PipelineEntryUpdate


def create_entry(session: Session, new: NewPipelineEntry) -> PipelineEntryRow:
    entry = PipelineEntryRow(**new.model_dump())
    try:
        repository.add_entry(session, entry)
    except IntegrityError:
        raise LookupError(f"there is no contact with id {new.contact_id}") from None
    first_change = StageChangeRow(
        entry_id=entry.id, from_stage=None, to_stage=entry.stage
    )
    repository.add_stage_change(session, first_change)
    return repository.save_entry(session, entry)


def list_entries(session: Session) -> list[PipelineEntryRow]:
    return repository.list_entries(session)


def get_entry(session: Session, entry_id: int) -> PipelineEntryRow:
    entry = repository.get_entry(session, entry_id)
    if entry is None:
        raise LookupError(f"there is no pipeline entry with id {entry_id}")
    return entry


def update_entry(
    session: Session, entry_id: int, changes: PipelineEntryUpdate
) -> PipelineEntryRow:
    entry = get_entry(session, entry_id)
    values = changes.model_dump(exclude_none=True)
    new_stage = values.get("stage")
    if new_stage is not None and new_stage != entry.stage:
        change = StageChangeRow(
            entry_id=entry.id, from_stage=entry.stage, to_stage=new_stage
        )
        repository.add_stage_change(session, change)
    for field, value in values.items():
        setattr(entry, field, value)
    return repository.save_entry(session, entry)


def delete_entry(session: Session, entry_id: int) -> None:
    entry = get_entry(session, entry_id)
    repository.delete_entry(session, entry)


def get_history(session: Session, entry_id: int) -> list[StageChangeRow]:
    entry = get_entry(session, entry_id)
    return repository.list_stage_changes(session, entry.id)
