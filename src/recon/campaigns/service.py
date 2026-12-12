from sqlalchemy.orm import Session

from recon.campaigns import repository
from recon.campaigns.models import CampaignRow
from recon.campaigns.schemas import CampaignOut, NewCampaign
from recon.outreach import service as outreach_service
from recon.territory import service as territory_service
from recon.territory.schemas import Audience

MAX_RECIPIENTS = 500


def describe_place(leads: list[territory_service.Lead], audience: Audience) -> str:
    location = leads[0].location
    parts = []
    if audience.city:
        parts.append(location.city)
    if audience.region_code and location.region not in parts:
        parts.append(location.region)
    if audience.country_code:
        parts.append(location.country)
    return ", ".join(parts) or "Worldwide"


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
    """Writes one draft for every person in the audience who can be emailed.
    It does not send anything."""
    template = outreach_service.get_template(session, new.template_id)
    leads = territory_service.find_leads(session, new.audience)
    contact_ids = [contact.id for lead in leads for contact in lead.reachable]
    if not contact_ids:
        raise ValueError("nobody in this audience can be emailed")
    if len(contact_ids) > MAX_RECIPIENTS:
        raise ValueError(
            f"this audience has {len(contact_ids)} people and the limit is "
            f"{MAX_RECIPIENTS}: choose a smaller area or add a filter"
        )
    campaign = CampaignRow(
        name=new.name,
        place=describe_place(leads, new.audience),
        audience=new.audience.model_dump(exclude_none=True),
        template_name=template.name,
        sender_name=new.sender_name,
    )
    drafts = outreach_service.create_drafts(
        session, template.id, contact_ids, new.sender_name
    )
    repository.add_campaign(session, campaign, [draft.id for draft in drafts])
    return to_out(campaign, len(drafts))


def list_campaigns(session: Session) -> list[CampaignOut]:
    counts = repository.count_drafts(session)
    return [
        to_out(campaign, counts.get(campaign.id, 0))
        for campaign in repository.list_campaigns(session)
    ]
