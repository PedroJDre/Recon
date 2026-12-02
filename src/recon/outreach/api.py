from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from recon.db import get_session
from recon.outreach import service
from recon.outreach.schemas import TemplateCreate, TemplateRead

router = APIRouter(prefix="/api/outreach", tags=["outreach"])

SessionDep = Annotated[Session, Depends(get_session)]


@router.post("/", status_code=status.HTTP_201_CREATED)
def create_template(new: TemplateCreate, session: SessionDep) -> TemplateRead:
    try:
        return service.create_template(session, new)
    except service.TemplateNameTaken as error:
        raise HTTPException(status.HTTP_409_CONFLICT, str(error)) from None
    except service.TemplateError as error:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, str(error)) from None


@router.get("/")
def list_templates(session: SessionDep) -> list[TemplateRead]:
    return service.list_templates(session)
