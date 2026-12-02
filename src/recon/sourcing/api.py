from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from recon.db import get_session
from recon.sourcing import service
from recon.sourcing.schemas import DataSourceOut, NewDataSource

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
