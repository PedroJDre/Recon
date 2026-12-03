from typing import Annotated

from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from recon.db import get_session
from recon.pipeline import service
from recon.pipeline.schemas import NewPipelineEntry, PipelineEntryOut

router = APIRouter(prefix="/api/pipeline", tags=["pipeline"])

SessionDep = Annotated[Session, Depends(get_session)]


@router.post("/", status_code=status.HTTP_201_CREATED)
def create_entry(new: NewPipelineEntry, session: SessionDep) -> PipelineEntryOut:
    return service.create_entry(session, new)


@router.get("/")
def list_entries(session: SessionDep) -> list[PipelineEntryOut]:
    return service.list_entries(session)
