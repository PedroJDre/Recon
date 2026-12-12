from datetime import UTC, datetime
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

Stage = Literal["new", "contacted", "replied", "meeting"]


class NewPipelineEntry(BaseModel):
    contact_id: int = Field(gt=0)
    stage: Stage = "new"
    deal_value: Decimal = Field(ge=0, max_digits=12, decimal_places=2)


class PipelineEntryOut(NewPipelineEntry):
    model_config = ConfigDict(from_attributes=True)

    id: int


class PipelineEntryUpdate(BaseModel):
    stage: Stage | None = None
    deal_value: Decimal | None = Field(
        default=None, ge=0, max_digits=12, decimal_places=2
    )


class StageChangeOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    from_stage: Stage | None
    to_stage: Stage
    changed_at: datetime

    @field_validator("changed_at")
    @classmethod
    def assume_utc(cls, value: datetime) -> datetime:
        # SQLite returns dates without a time zone, and we store them in UTC.
        return value if value.tzinfo else value.replace(tzinfo=UTC)


class StageSummary(BaseModel):
    count: int
    value: Decimal


class PipelineMetrics(BaseModel):
    total_deals: int
    pipeline_value: Decimal
    expected_revenue: Decimal
    by_stage: dict[Stage, StageSummary]
    reached: dict[Stage, int]
    conversion_rates: dict[str, float | None]
