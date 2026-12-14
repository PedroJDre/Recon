from sqlalchemy.orm import Session

from recon.campaigns import repository
from recon.campaigns.models import CampaignRow
from recon.campaigns.schemas import (
    CampaignFunnel,
    CampaignOut,
    NewCampaign,
    SimulatedReplies,
)
from recon.outreach import service as outreach_service
from recon.pipeline import service as pipeline_service
from recon.territory import service as territory_service
from recon.territory.schemas import Audience

MAX_RECIPIENTS = 500


def to_out(campaign: CampaignRow, drafts: int) -> CampaignOut:
    return CampaignOut(
        id=campaign.id,
        name=campaign.name,
        place=campaign.place,
        audience=Audience.model_validate(campaign.audience),
        template_name=campaign.template_name,
        sender_name=campaign.sender_name,
        created_at=campaign.created_at,
        drafts=drafts,
    )


def create_campaign(session: Session, new: NewCampaign) -> CampaignOut:
    """Writes one draft for every person in the audience who can be emailed
    and starts their deals in the pipeline. It does not send anything."""
    template = outreach_service.get_template(session, new.template_id)
    # Counted first, so a whole continent is refused without loading it.
    people = territory_service.count_reachable(session, new.audience)
    if not people:
        raise ValueError("nobody in this audience can be emailed")
    if people > MAX_RECIPIENTS:
        raise ValueError(
            f"this audience has {people} people and the limit is "
            f"{MAX_RECIPIENTS}: choose a smaller area or add a filter"
        )
    leads = territory_service.find_leads(session, new.audience)
    contact_ids = [contact.id for lead in leads for contact in lead.reachable]
    campaign = CampaignRow(
        name=new.name,
        place=territory_service.describe_place(leads, new.audience),
        audience=new.audience.model_dump(exclude_none=True),
        template_name=template.name,
        sender_name=new.sender_name,
    )
    drafts = outreach_service.create_drafts(
        session, template.id, contact_ids, new.sender_name
    )
    pipeline_service.add_contacts(session, contact_ids, new.deal_value)
    repository.add_campaign(session, campaign, [draft.id for draft in drafts])
    return to_out(campaign, len(drafts))


def list_campaigns(session: Session) -> list[CampaignOut]:
    counts = repository.count_drafts(session)
    return [
        to_out(campaign, counts.get(campaign.id, 0))
        for campaign in repository.list_campaigns(session)
    ]


def campaign_contacts(session: Session, campaign_id: int) -> list[int]:
    if repository.get_campaign(session, campaign_id) is None:
        raise LookupError(f"there is no campaign with id {campaign_id}")
    draft_ids = repository.list_draft_ids(session, campaign_id)
    return outreach_service.list_draft_contacts(session, draft_ids)


def get_funnel(session: Session, campaign_id: int) -> CampaignFunnel:
    contact_ids = campaign_contacts(session, campaign_id)
    return CampaignFunnel(reached=pipeline_service.funnel_of(session, contact_ids))


def simulate_replies(session: Session, campaign_id: int) -> SimulatedReplies:
    contact_ids = campaign_contacts(session, campaign_id)
    moved = pipeline_service.simulate_replies(session, contact_ids)
    reached = pipeline_service.funnel_of(session, contact_ids)
    return SimulatedReplies(reached=reached, moved=moved)
