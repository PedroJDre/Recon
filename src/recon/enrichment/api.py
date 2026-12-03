from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from recon.db import get_session
from recon.enrichment import service
from recon.enrichment.schemas import IcpRuleOut, NewIcpRule

router = APIRouter(prefix="/api/enrichment", tags=["enrichment"])

SessionDep = Annotated[Session, Depends(get_session)]


@router.post("/", status_code=status.HTTP_201_CREATED)
def create_rule(new: NewIcpRule, session: SessionDep) -> IcpRuleOut:
    try:
        return service.create_rule(session, new)
    except ValueError as error:
        raise HTTPException(status.HTTP_409_CONFLICT, str(error)) from None


@router.get("/")
def list_rules(session: SessionDep) -> list[IcpRuleOut]:
    return service.list_rules(session)
