from sqlalchemy import Boolean, String
from sqlalchemy.orm import Mapped, mapped_column

from recon.db import Base


class DataSourceRow(Base):
    __tablename__ = "data_sources"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(100), unique=True)
    kind: Mapped[str] = mapped_column(String(20))
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    