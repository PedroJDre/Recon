from datetime import UTC, datetime

from sqlalchemy import JSON, DateTime, ForeignKey, Unicode
from sqlalchemy.orm import Mapped, mapped_column

from recon.db import Base


class CampaignRow(Base):
    __tablename__ = "campaigns"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(Unicode(100))
    place: Mapped[str] = mapped_column(Unicode(320))
    audience: Mapped[dict] = mapped_column(JSON)
    template_name: Mapped[str] = mapped_column(Unicode(100))
    sender_name: Mapped[str] = mapped_column(Unicode(100))
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(UTC)
    )


class CampaignDraftRow(Base):
    """Links a campaign to its drafts. Erasing a contact deletes their drafts,
    and the database then deletes these links too."""

    __tablename__ = "campaign_drafts"

    campaign_id: Mapped[int] = mapped_column(
        ForeignKey("campaigns.id", ondelete="CASCADE"), primary_key=True
    )
    draft_id: Mapped[int] = mapped_column(
        ForeignKey("drafts.id", ondelete="CASCADE"), primary_key=True
    )
