from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator


class Audience(BaseModel):
    """Who to look for: a place (country, region, city) or a circle, plus
    filters. An empty field means "any"."""

    model_config = ConfigDict(str_strip_whitespace=True)

    country_code: str | None = Field(default=None, max_length=3)
    region_code: str | None = Field(default=None, max_length=60)
    city: str | None = Field(default=None, max_length=100)
    industry: str | None = Field(default=None, max_length=100)
    size_range: str | None = Field(default=None, max_length=20)
    job_title: str | None = Field(default=None, max_length=100)
    latitude: float | None = Field(default=None, ge=-90, le=90)
    longitude: float | None = Field(default=None, ge=-180, le=180)
    radius_km: float | None = Field(default=None, gt=0, le=5000)

    @field_validator("*")
    @classmethod
    def blank_means_any(cls, value: str | float | None) -> str | float | None:
        return None if value == "" else value

    @model_validator(mode="after")
    def places_are_nested(self) -> Audience:
        if self.region_code and not self.country_code:
            raise ValueError("a region needs its country")
        if self.city and not self.region_code:
            raise ValueError("a city needs its region")
        circle = (self.latitude, self.longitude, self.radius_km)
        if any(part is not None for part in circle):
            if None in circle:
                raise ValueError("a circle needs latitude, longitude and radius_km")
            if self.country_code:
                raise ValueError("choose a place or a circle, not both")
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


class BestLead(BaseModel):
    contact_id: int
    name: str
    job_title: str
    company_id: int
    company: str
    score: int


class Overview(BaseModel):
    place: str
    companies: int
    contacts: int
    reachable: int
    unlocated: int
    areas: list[Area]
    pins: list[Pin]
    best: list[BestLead]
    industries: list[str]
    size_ranges: list[str]


class SearchResult(BaseModel):
    """A place or company found by name, with the place it belongs to."""

    kind: Literal["country", "region", "city", "company"]
    name: str
    detail: str
    country_code: str
    country: str
    region_code: str | None = None
    region: str | None = None
    city: str | None = None
    company_id: int | None = None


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
