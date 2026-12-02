"""What data goes in and out of the outreach API, and what counts as valid."""

from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class NewTemplate(BaseModel):
    """What the user sends to create a template (POST)."""

    name: str = Field(min_length=1, max_length=100, examples=["First contact"])
    subject: str = Field(
        min_length=1, max_length=200, examples=["Quick idea for {company_name}"]
    )
    body: str = Field(
        min_length=1,
        examples=["Hi {first_name}, I noticed {company_name} is growing..."],
    )


class TemplateOut(BaseModel):
    """What the API sends back (POST response and GET list)."""

    model_config = ConfigDict(from_attributes=True)  # lets Pydantic read a database row

    id: int
    name: str
    subject: str
    body: str
    created_at: datetime
