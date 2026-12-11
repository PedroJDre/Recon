from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from recon.db import get_session
from recon.sourcing import service
from recon.sourcing.schemas import DataSourceOut, NewDataSource, SyncRunOut, SyncStats

router = APIRouter(prefix="/api/sourcing", tags=["sourcing"])

SessionDep = Annotated[Session, Depends(get_session)]


@router.post("/", status_code=status.HTTP_201_CREATED)
def create_source(new: NewDataSource, session: SessionDep) -> DataSourceOut:
    try:
        return service.create_source(session, new)
    except ValueError as error:
        raise HTTPException(status.HTTP_409_CONFLICT, str(error)) from None


@router.get("/")
def list_sources(session: SessionDep) -> list[DataSourceOut]:
    return service.list_sources(session)


@router.get("/runs")
def list_runs(session: SessionDep) -> list[SyncRunOut]:
    return service.list_runs(session)


@router.get("/stats")
def sync_stats(session: SessionDep) -> SyncStats:
    return service.sync_stats(session)


@router.get("/{source_id}")
def get_source(source_id: int, session: SessionDep) -> DataSourceOut:
    try:
        return service.get_source(session, source_id)
    except LookupError as error:
        raise HTTPException(status.HTTP_404_NOT_FOUND, str(error)) from None


@router.put("/{source_id}")
def update_source(
    source_id: int, new: NewDataSource, session: SessionDep
) -> DataSourceOut:
    try:
        return service.update_source(session, source_id, new)
    except LookupError as error:
        raise HTTPException(status.HTTP_404_NOT_FOUND, str(error)) from None
    except ValueError as error:
        raise HTTPException(status.HTTP_409_CONFLICT, str(error)) from None


@router.delete("/{source_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_source(source_id: int, session: SessionDep) -> None:
    try:
        service.delete_source(session, source_id)
    except LookupError as error:
        raise HTTPException(status.HTTP_404_NOT_FOUND, str(error)) from None


@router.post("/{source_id}/sync", status_code=status.HTTP_201_CREATED)
def sync_source(source_id: int, session: SessionDep) -> SyncRunOut:
    try:
        return service.sync_source(session, source_id)
    except LookupError as error:
        raise HTTPException(status.HTTP_404_NOT_FOUND, str(error)) from None
    except ValueError as error:
        raise HTTPException(status.HTTP_409_CONFLICT, str(error)) from None
