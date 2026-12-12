from sqlalchemy import Float, ForeignKey, Unicode
from sqlalchemy.orm import Mapped, mapped_column

from recon.db import Base


class CompanyLocationRow(Base):
    """Where a company's office is. Kept apart from the companies table, so
    databases that already exist only need a new table."""

    __tablename__ = "company_locations"

    company_id: Mapped[int] = mapped_column(
        ForeignKey("companies.id", ondelete="CASCADE"),
        primary_key=True,
        autoincrement=False,
    )
    country_code: Mapped[str] = mapped_column(Unicode(3), index=True)
    country: Mapped[str] = mapped_column(Unicode(100))
    region_code: Mapped[str] = mapped_column(Unicode(60), index=True)
    region: Mapped[str] = mapped_column(Unicode(100))
    city: Mapped[str] = mapped_column(Unicode(100))
    address: Mapped[str | None] = mapped_column(Unicode(200))
    latitude: Mapped[float] = mapped_column(Float)
    longitude: Mapped[float] = mapped_column(Float)
