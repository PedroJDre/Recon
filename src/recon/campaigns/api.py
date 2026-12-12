from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from recon.campaigns import service
from recon.campaigns.schemas import (
    CampaignFunnel,
    CampaignOut,
    NewCampaign,
    SimulatedReplies,
)
from recon.db import get_session

router = APIRouter(prefix="/api/campaigns", tags=["campaigns"])

SessionDep = Annotated[Session, Depends(get_session)]


@router.post("/", status_code=status.HTTP_201_CREATED)
def create_campaign(new: NewCampaign, session: SessionDep) -> CampaignOut:
    try:
        return service.create_campaign(session, new)
    except LookupError as error:
        raise HTTPException(status.HTTP_404_NOT_FOUND, str(error)) from None
    except ValueError as error:
        raise HTTPException(422, str(error)) from None


@router.get("/")
def list_campaigns(session: SessionDep) -> list[CampaignOut]:
    return service.list_campaigns(session)


@router.get("/{campaign_id}/funnel")
def get_funnel(campaign_id: int, session: SessionDep) -> CampaignFunnel:
    try:
        return service.get_funnel(session, campaign_id)
    except LookupError as error:
        raise HTTPException(status.HTTP_404_NOT_FOUND, str(error)) from None


# For demos: the app does not send emails yet, so nobody can really reply.
@router.post("/{campaign_id}/simulate")
def simulate_replies(campaign_id: int, session: SessionDep) -> SimulatedReplies:
    try:
        return service.simulate_replies(session, campaign_id)
    except LookupError as error:
        raise HTTPException(status.HTTP_404_NOT_FOUND, str(error)) from None
