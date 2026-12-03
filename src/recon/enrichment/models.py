from sqlalchemy import String
from sqlalchemy.orm import Mapped, mapped_column

from recon.db import Base


class IcpRuleRow(Base):
    __tablename__ = "icp_rules"

    id: Mapped[int] = mapped_column(primary_key=True)
    field: Mapped[str] = mapped_column(String(50))
    value: Mapped[str] = mapped_column(String(100))
    points: Mapped[int]
