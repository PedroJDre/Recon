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


class UpdateTemplate(BaseModel):
    """What the user sends to update a template (PATCH)."""

    name: str | None = Field(default=None, min_length=1, max_length=100)
    subject: str | None = Field(default=None, min_length=1, max_length=200)
    body: str | None = Field(default=None, min_length=1)


class TemplateOut(BaseModel):
    """What the API sends back (POST, GET, PATCH)."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    subject: str
    body: str
    created_at: datetime


class NewDraft(BaseModel):
    """What the user sends to generate a personalised draft (POST)."""

    template_id: int = Field(gt=0, examples=[1])
    contact_id: int = Field(gt=0, examples=[1])
    sender_name: str = Field(min_length=1, max_length=100, examples=["Lucrezia"])


class DraftOut(BaseModel):
    """What the API sends back for a draft."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    template_id: int
    contact_id: int
    sender_name: str
    subject: str
    body: str
    created_at: datetime


class TemplateDraftCount(BaseModel):
    """Draft count per template."""

    template_id: int
    template_name: str
    draft_count: int


class CompanyDraftCount(BaseModel):
    company_id: int
    company_name: str
    draft_count: int


class OutreachStats(BaseModel):
    """Summary statistics for the outreach module."""

    total_templates: int
    total_drafts: int
    unique_contacts_reached: int
    drafts_by_template: list[TemplateDraftCount]
    eligible_contacts: int
    contacts_with_drafts: int
    coverage_percentage: float
    drafts_by_company: list[CompanyDraftCount]
