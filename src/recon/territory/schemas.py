from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator


class Audience(BaseModel):
    """A place on the map plus filters. An empty field means "any"."""

    model_config = ConfigDict(str_strip_whitespace=True)

    country_code: str | None = Field(default=None, max_length=3)
    region_code: str | None = Field(default=None, max_length=60)
    city: str | None = Field(default=None, max_length=100)
    industry: str | None = Field(default=None, max_length=100)
    size_range: str | None = Field(default=None, max_length=20)
    job_title: str | None = Field(default=None, max_length=100)

    @field_validator("*")
    @classmethod
    def blank_means_any(cls, value: str | None) -> str | None:
        return value or None

    @model_validator(mode="after")
    def places_are_nested(self) -> Audience:
        if self.region_code and not self.country_code:
            raise ValueError("a region needs its country")
        if self.city and not self.region_code:
            raise ValueError("a city needs its region")
        return self


class NewLocation(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    country_code: str = Field(min_length=3, max_length=3)
    country: str = Field(min_length=1, max_length=100)
    region_code: str = Field(min_length=1, max_length=60)
    region: str = Field(min_length=1, max_length=100)
    city: str = Field(min_length=1, max_length=100)
    address: str | None = Field(default=None, max_length=200)
    latitude: float = Field(ge=-90, le=90)
    longitude: float = Field(ge=-180, le=180)


class LocationOut(NewLocation):
    model_config = ConfigDict(from_attributes=True)

    company_id: int


class UnlocatedCompany(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    country: str


class Area(BaseModel):
    """A country, region or city, with what there is inside it."""

    code: str
    name: str
    companies: int
    contacts: int
    reachable: int
    latitude: float
    longitude: float


class Pin(BaseModel):
    company_id: int
    name: str
    industry: str
    city: str
    contacts: int
    latitude: float
    longitude: float


class Overview(BaseModel):
    companies: int
    contacts: int
    reachable: int
    unlocated: int
    areas: list[Area]
    pins: list[Pin]
    industries: list[str]
    size_ranges: list[str]


class Person(BaseModel):
    id: int
    name: str
    job_title: str
    reachable: bool


class CompanyDetail(BaseModel):
    id: int
    name: str
    website: str | None
    industry: str
    size_range: str
    location: LocationOut
    people: list[Person]
