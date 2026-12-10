from decimal import Decimal

from sqlalchemy import ForeignKey, Numeric, String
from sqlalchemy.orm import Mapped, mapped_column

from recon.db import Base


class PipelineEntryRow(Base):
    __tablename__ = "pipeline_entries"

    id: Mapped[int] = mapped_column(primary_key=True)
    contact_id: Mapped[int] = mapped_column(
        ForeignKey("contacts.id", ondelete="CASCADE")
    )
    stage: Mapped[str] = mapped_column(String(20))
    deal_value: Mapped[Decimal] = mapped_column(Numeric(12, 2))
