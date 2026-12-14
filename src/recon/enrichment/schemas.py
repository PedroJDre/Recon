from pydantic import BaseModel, ConfigDict, Field


class NewIcpRule(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    field: str = Field(min_length=1, max_length=50)
    value: str = Field(min_length=1, max_length=100)
    points: int = Field(ge=0, le=100)


class IcpRuleOut(NewIcpRule):
    model_config = ConfigDict(from_attributes=True)

    id: int


class ContactScore(BaseModel):
    contact_id: int
    score: int
    reasons: list[str]


class RankedContact(ContactScore):
    name: str
    job_title: str
    company: str


class ScoreSummary(BaseModel):
    contacts: int
    average: float | None
    best: list[RankedContact]
