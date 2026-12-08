from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from recon.db import get_session
from recon.outreach import service
from recon.outreach.schemas import DraftOut, NewDraft, NewTemplate, TemplateOut

router = APIRouter(prefix="/api/outreach", tags=["outreach"])

SessionDep = Annotated[Session, Depends(get_session)]


@router.post("/", status_code=status.HTTP_201_CREATED)
def create_template(new: NewTemplate, session: SessionDep) -> TemplateOut:
    try:
        return service.create_template(session, new)
    except service.TemplateNameTaken as error:
        raise HTTPException(status.HTTP_409_CONFLICT, str(error)) from None
    except service.TemplateError as error:
        raise HTTPException(422, str(error)) from None


@router.get("/")
def list_templates(session: SessionDep) -> list[TemplateOut]:
    return service.list_templates(session)


@router.post("/drafts", status_code=status.HTTP_201_CREATED)
def create_draft(new: NewDraft, session: SessionDep) -> DraftOut:
    try:
        return service.create_draft(session, new)
    except service.OutreachNotFound as error:
        raise HTTPException(status.HTTP_404_NOT_FOUND, str(error)) from None
    except service.TemplateError as error:
        raise HTTPException(422, str(error)) from None


@router.get("/drafts")
def list_drafts(session: SessionDep) -> list[DraftOut]:
    return service.list_drafts(session)
