from sqlalchemy.orm import Session

from recon.pipeline import repository
from recon.pipeline.models import PipelineEntryRow
from recon.pipeline.schemas import NewPipelineEntry


def create_entry(session: Session, new: NewPipelineEntry) -> PipelineEntryRow:
    entry = PipelineEntryRow(**new.model_dump())
    return repository.add_entry(session, entry)


def list_entries(session: Session) -> list[PipelineEntryRow]:
    return repository.list_entries(session)
