from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from recon.contacts import service
from recon.contacts.schemas import ContactOut, NewContact
from recon.db import get_session

router = APIRouter(prefix="/api/contacts", tags=["contacts"])

SessionDep = Annotated[Session, Depends(get_session)]


@router.post("/", status_code=status.HTTP_201_CREATED)
def create_contact(new: NewContact, session: SessionDep) -> ContactOut:
    try:
        return service.create_contact(session, new)
    except ValueError as error:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, str(error)) from None


@router.get("/")
def list_contacts(session: SessionDep) -> list[ContactOut]:
    return service.list_contacts(session)
