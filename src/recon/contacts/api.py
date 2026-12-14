from typing import Annotated, Literal

from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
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
def list_contacts(
    session: SessionDep,
    response: Response,
    q: Annotated[str | None, Query(max_length=100)] = None,
    company_id: Annotated[int | None, Query(gt=0)] = None,
    ids: Annotated[str | None, Query(pattern=r"^\d+(,\d+){0,199}$")] = None,
    status: Literal["reachable", "no_email", "opted_out"] | None = None,
    skip: Annotated[int, Query(ge=0)] = 0,
    limit: Annotated[int | None, Query(ge=1, le=1000)] = None,
) -> list[ContactOut]:
    """Without limit it returns every contact. The total that match the
    filters goes in the X-Total-Count header, for pages."""
    filters = {
        "text": q,
        "company_id": company_id,
        "ids": [int(i) for i in ids.split(",")] if ids else None,
        "status": status,
    }
    response.headers["X-Total-Count"] = str(service.count_contacts(session, **filters))
    return service.list_contacts(session, skip, limit, **filters)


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
