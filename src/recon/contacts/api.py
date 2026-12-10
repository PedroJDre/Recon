from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from recon.contacts import service
from recon.contacts.schemas import ContactOut, ContactStats, NewContact
from recon.db import get_session

router = APIRouter(prefix="/api/contacts", tags=["contacts"])

SessionDep = Annotated[Session, Depends(get_session)]


@router.post("/", status_code=status.HTTP_201_CREATED)
def create_contact(new: NewContact, session: SessionDep) -> ContactOut:
    try:
        return service.create_contact(session, new)
    except ValueError as error:
        raise HTTPException(status.HTTP_404_NOT_FOUND, str(error)) from None


@router.get("/")
def list_contacts(session: SessionDep) -> list[ContactOut]:
    return service.list_contacts(session)


@router.get("/stats")
def contact_stats(
    session: SessionDep,
    company_id: Annotated[int | None, Query(gt=0)] = None,
) -> ContactStats:
    try:
        return service.contact_stats(session, company_id)
    except ValueError as error:
        raise HTTPException(status.HTTP_404_NOT_FOUND, str(error)) from None


@router.get("/{contact_id}")
def get_contact(contact_id: int, session: SessionDep) -> ContactOut:
    try:
        return service.get_contact(session, contact_id)
    except ValueError as error:
        raise HTTPException(status.HTTP_404_NOT_FOUND, str(error)) from None


@router.put("/{contact_id}")
def update_contact(contact_id: int, new: NewContact, session: SessionDep) -> ContactOut:
    try:
        return service.update_contact(session, contact_id, new)
    except ValueError as error:
        raise HTTPException(status.HTTP_404_NOT_FOUND, str(error)) from None


@router.patch("/{contact_id}/opt-out")
def opt_out_contact(contact_id: int, session: SessionDep) -> ContactOut:
    try:
        return service.opt_out_contact(session, contact_id)
    except ValueError as error:
        raise HTTPException(status.HTTP_404_NOT_FOUND, str(error)) from None


@router.delete("/{contact_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_contact(contact_id: int, session: SessionDep) -> None:
    try:
        service.delete_contact(session, contact_id)
    except service.ContactInUseError as error:
        raise HTTPException(status.HTTP_409_CONFLICT, str(error)) from None
    except ValueError as error:
        raise HTTPException(status.HTTP_404_NOT_FOUND, str(error)) from None
