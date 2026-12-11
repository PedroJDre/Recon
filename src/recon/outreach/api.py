from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from sqlalchemy.orm import Session

from recon.db import get_session
from recon.outreach import service
from recon.outreach.schemas import (
    DraftOut,
    NewDraft,
    NewTemplate,
    OutreachStats,
    TemplateOut,
    UpdateTemplate,
)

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


@router.get("/stats")
def get_outreach_stats(session: SessionDep) -> OutreachStats:
    return service.get_stats(session)


@router.post("/drafts", status_code=status.HTTP_201_CREATED)
def create_draft(new: NewDraft, session: SessionDep) -> DraftOut:
    try:
        return service.create_draft(session, new)
    except service.OutreachNotFound as error:
        raise HTTPException(status.HTTP_404_NOT_FOUND, str(error)) from None
    except service.TemplateError as error:
        raise HTTPException(422, str(error)) from None


@router.get("/drafts")
def list_drafts(
    session: SessionDep,
    contact_id: Annotated[int | None, Query(gt=0)] = None,
    company_id: Annotated[int | None, Query(gt=0)] = None,
) -> list[DraftOut]:
    return service.list_drafts(session, contact_id=contact_id, company_id=company_id)


@router.get("/{template_id}")
def get_template(template_id: int, session: SessionDep) -> TemplateOut:
    try:
        return service.get_template(session, template_id)
    except service.OutreachNotFound as error:
        raise HTTPException(status.HTTP_404_NOT_FOUND, str(error)) from None


@router.patch("/{template_id}")
def update_template(
    template_id: int, patch: UpdateTemplate, session: SessionDep
) -> TemplateOut:
    try:
        return service.update_template(session, template_id, patch)
    except service.OutreachNotFound as error:
        raise HTTPException(status.HTTP_404_NOT_FOUND, str(error)) from None
    except service.TemplateNameTaken as error:
        raise HTTPException(status.HTTP_409_CONFLICT, str(error)) from None
    except service.TemplateError as error:
        raise HTTPException(422, str(error)) from None


@router.delete("/{template_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_template(template_id: int, session: SessionDep) -> Response:
    try:
        service.delete_template(session, template_id)
    except service.OutreachNotFound as error:
        raise HTTPException(status.HTTP_404_NOT_FOUND, str(error)) from None
    except service.TemplateInUse as error:
        raise HTTPException(status.HTTP_409_CONFLICT, str(error)) from None
    return Response(status_code=status.HTTP_204_NO_CONTENT)
