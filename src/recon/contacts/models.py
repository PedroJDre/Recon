from sqlalchemy import ForeignKey, String
from sqlalchemy.orm import Mapped, mapped_column

from recon.db import Base


class ContactRow(Base):
    __tablename__ = "contacts"

    id: Mapped[int] = mapped_column(primary_key=True)
    company_id: Mapped[int] = mapped_column(ForeignKey("companies.id"), index=True)
    first_name: Mapped[str] = mapped_column(String(100))
    last_name: Mapped[str] = mapped_column(String(100))
    email: Mapped[str | None] = mapped_column(String(200))
    job_title: Mapped[str] = mapped_column(String(100))
    opted_out: Mapped[bool] = mapped_column(default=False)
    owner_id: Mapped[int | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), default=None
    )


class ErasedContactRow(Base):
    """Fingerprint retained to prevent unwanted contact reimports."""

    __tablename__ = "erased_contacts"

    email_hash: Mapped[str] = mapped_column(String(64), primary_key=True)
