from datetime import UTC, datetime

from pydantic import BaseModel, ConfigDict, Field, field_validator

from recon.territory.schemas import Audience


class NewCampaign(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    name: str = Field(min_length=1, max_length=100)
    template_id: int = Field(gt=0)
    sender_name: str = Field(min_length=1, max_length=100)
    audience: Audience


class CampaignOut(BaseModel):
    id: int
    name: str
    place: str
    audience: Audience
    template_name: str
    sender_name: str
    created_at: datetime
    drafts: int

    @field_validator("created_at")
    @classmethod
    def assume_utc(cls, value: datetime) -> datetime:
        return value if value.tzinfo else value.replace(tzinfo=UTC)
