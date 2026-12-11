from pydantic import BaseModel, ConfigDict, Field


class NewContact(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    company_id: int = Field(gt=0)
    first_name: str = Field(min_length=1, max_length=100)
    last_name: str = Field(min_length=1, max_length=100)
    email: str | None = Field(default=None, max_length=200)
    job_title: str = Field(min_length=1, max_length=100)
    owner_id: int | None = Field(default=None, gt=0)


class ContactOut(NewContact):
    model_config = ConfigDict(from_attributes=True)

    id: int
    opted_out: bool


class ContactStats(BaseModel):
    total_contacts: int
    reachable_contacts: int
    reachability_percentage: float
