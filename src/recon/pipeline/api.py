from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from recon.db import get_session
from recon.pipeline import service
from recon.pipeline.schemas import (
    NewPipelineEntry,
    PipelineEntryOut,
    PipelineEntryUpdate,
    PipelineMetrics,
    StageChangeOut,
)

router = APIRouter(prefix="/api/pipeline", tags=["pipeline"])

SessionDep = Annotated[Session, Depends(get_session)]


@router.post("/", status_code=status.HTTP_201_CREATED)
def create_entry(new: NewPipelineEntry, session: SessionDep) -> PipelineEntryOut:
    try:
        return service.create_entry(session, new)
    except LookupError as error:
        raise HTTPException(status.HTTP_404_NOT_FOUND, str(error)) from None


@router.get("/")
def list_entries(session: SessionDep) -> list[PipelineEntryOut]:
    return service.list_entries(session)


# Declared before /{entry_id}, or "metrics" would be read as an entry id.
@router.get("/metrics")
def pipeline_metrics(session: SessionDep) -> PipelineMetrics:
    return service.pipeline_metrics(session)


@router.get("/{entry_id}")
def get_entry(entry_id: int, session: SessionDep) -> PipelineEntryOut:
    try:
        return service.get_entry(session, entry_id)
    except LookupError as error:
        raise HTTPException(status.HTTP_404_NOT_FOUND, str(error)) from None


@router.patch("/{entry_id}")
def update_entry(
    entry_id: int, changes: PipelineEntryUpdate, session: SessionDep
) -> PipelineEntryOut:
    try:
        return service.update_entry(session, entry_id, changes)
    except LookupError as error:
        raise HTTPException(status.HTTP_404_NOT_FOUND, str(error)) from None


@router.delete("/{entry_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_entry(entry_id: int, session: SessionDep) -> None:
    try:
        service.delete_entry(session, entry_id)
    except LookupError as error:
        raise HTTPException(status.HTTP_404_NOT_FOUND, str(error)) from None


@router.get("/{entry_id}/history")
def get_history(entry_id: int, session: SessionDep) -> list[StageChangeOut]:
    try:
        return service.get_history(session, entry_id)
    except LookupError as error:
        raise HTTPException(status.HTTP_404_NOT_FOUND, str(error)) from None
