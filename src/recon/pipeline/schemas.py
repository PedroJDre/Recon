from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

Stage = Literal["new", "contacted", "replied", "meeting"]


class NewPipelineEntry(BaseModel):
    contact_id: int = Field(gt=0)
    stage: Stage = "new"
    deal_value: Decimal = Field(ge=0, max_digits=12, decimal_places=2)


class PipelineEntryOut(NewPipelineEntry):
    model_config = ConfigDict(from_attributes=True)

    id: int
