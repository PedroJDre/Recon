from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from recon.db import get_session
from recon.users import service
from recon.users.schemas import NewUser, UserOut

router = APIRouter(prefix="/api/users", tags=["users"])

SessionDep = Annotated[Session, Depends(get_session)]


@router.post("/", status_code=status.HTTP_201_CREATED)
def create_user(new: NewUser, session: SessionDep) -> UserOut:
    try:
        return service.create_user(session, new)
    except ValueError as error:
        raise HTTPException(status.HTTP_409_CONFLICT, str(error)) from None


@router.get("/")
def list_users(session: SessionDep) -> list[UserOut]:
    return service.list_users(session)
