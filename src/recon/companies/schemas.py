from pydantic import BaseModel, ConfigDict, Field


class NewCompany(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    name: str = Field(min_length=1, max_length=200)
    website: str | None = Field(default=None, max_length=200)
    industry: str = Field(min_length=1, max_length=100)
    country: str = Field(min_length=1, max_length=100)
    size_range: str = Field(min_length=1, max_length=20)


class CompanyOut(NewCompany):
    model_config = ConfigDict(from_attributes=True)

    id: int


class MarketSummary(BaseModel):
    total: int
    by_industry: dict[str, int]
    by_country: dict[str, int]
    average_size: float | None
