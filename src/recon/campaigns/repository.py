from sqlalchemy import func, select
from sqlalchemy.orm import Session

from recon.campaigns.models import CampaignDraftRow, CampaignRow


def add_campaign(
    session: Session, campaign: CampaignRow, draft_ids: list[int]
) -> CampaignRow:
    """Saves the campaign and its drafts together: either all or nothing."""
    session.add(campaign)
    session.flush()
    session.add_all(
        CampaignDraftRow(campaign_id=campaign.id, draft_id=draft_id)
        for draft_id in draft_ids
    )
    session.commit()
    session.refresh(campaign)
    return campaign


def list_campaigns(session: Session) -> list[CampaignRow]:
    return list(session.scalars(select(CampaignRow).order_by(CampaignRow.id.desc())))


def get_campaign(session: Session, campaign_id: int) -> CampaignRow | None:
    return session.get(CampaignRow, campaign_id)


def list_draft_ids(session: Session, campaign_id: int) -> list[int]:
    query = select(CampaignDraftRow.draft_id).where(
        CampaignDraftRow.campaign_id == campaign_id
    )
    return list(session.scalars(query))


def count_drafts(session: Session) -> dict[int, int]:
    query = select(CampaignDraftRow.campaign_id, func.count()).group_by(
        CampaignDraftRow.campaign_id
    )
    return {campaign_id: count for campaign_id, count in session.execute(query)}
