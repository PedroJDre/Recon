from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from recon.cache import remember
from recon.db import get_session
from recon.enrichment import service
from recon.enrichment.schemas import ContactScore, IcpRuleOut, NewIcpRule, ScoreSummary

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


@router.get("/scores")
def score_all(
    session: SessionDep, limit: Annotated[int, Query(ge=1, le=500)] = 100
) -> ScoreSummary:
    return remember(f"scores{limit}", lambda: service.score_all(session, limit))


@router.get("/{rule_id}")
def get_rule(rule_id: int, session: SessionDep) -> IcpRuleOut:
    row = service.get_rule(session, rule_id)
    if row is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Rule not found")
    return row


@router.put("/{rule_id}")
def update_rule(rule_id: int, new: NewIcpRule, session: SessionDep) -> IcpRuleOut:
    try:
        row = service.update_rule(session, rule_id, new)
    except ValueError as error:
        raise HTTPException(status.HTTP_409_CONFLICT, str(error)) from None
    if row is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Rule not found")
    return row


@router.delete("/{rule_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_rule(rule_id: int, session: SessionDep) -> None:
    if not service.delete_rule(session, rule_id):
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Rule not found")


@router.get("/score/{contact_id}")
def score_contact(contact_id: int, session: SessionDep) -> ContactScore:
    result = service.score_contact(session, contact_id)
    if result is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Contact not found")
    return result
