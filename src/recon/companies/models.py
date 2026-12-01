from sqlalchemy import String
from sqlalchemy.orm import Mapped, mapped_column

from recon.db import Base


class CompanyRow(Base):
    __tablename__ = "companies"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(200))
    website: Mapped[str | None] = mapped_column(String(200))
    industry: Mapped[str] = mapped_column(String(100))
    country: Mapped[str] = mapped_column(String(100))
    size_range: Mapped[str] = mapped_column(String(20))
