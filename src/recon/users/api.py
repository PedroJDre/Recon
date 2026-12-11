from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from recon.db import get_session
from recon.users import service
from recon.users.schemas import NewUser, UserOut, UserSummary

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


@router.get("/summary")
def summarise_users(session: SessionDep) -> UserSummary:
    return service.summarise_users(session)


@router.get("/{user_id}")
def get_user(user_id: int, session: SessionDep) -> UserOut:
    row = service.get_user(session, user_id)
    if row is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "User not found")
    return row


@router.put("/{user_id}")
def update_user(user_id: int, new: NewUser, session: SessionDep) -> UserOut:
    try:
        row = service.update_user(session, user_id, new)
    except ValueError as error:
        raise HTTPException(status.HTTP_409_CONFLICT, str(error)) from None
    if row is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "User not found")
    return row


@router.delete("/{user_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_user(user_id: int, session: SessionDep) -> None:
    if not service.delete_user(session, user_id):
        raise HTTPException(status.HTTP_404_NOT_FOUND, "User not found")
