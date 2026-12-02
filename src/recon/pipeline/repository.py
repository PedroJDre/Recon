from sqlalchemy import select
from sqlalchemy.orm import Session

from recon.pipeline.models import PipelineEntryRow


def add_entry(session: Session, entry: PipelineEntryRow) -> PipelineEntryRow:
    session.add(entry)
    session.commit()
    session.refresh(entry)
    return entry


def list_entries(session: Session) -> list[PipelineEntryRow]:
    query = select(PipelineEntryRow).order_by(PipelineEntryRow.id)
    return list(session.scalars(query))
