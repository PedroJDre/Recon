from sqlalchemy import String, Unicode
from sqlalchemy.orm import Mapped, mapped_column

from recon.db import Base


class CompanyRow(Base):
    __tablename__ = "companies"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(Unicode(200), index=True)
    website: Mapped[str | None] = mapped_column(Unicode(200))
    industry: Mapped[str] = mapped_column(String(100), index=True)
    country: Mapped[str] = mapped_column(Unicode(100), index=True)
    size_range: Mapped[str] = mapped_column(String(20))
