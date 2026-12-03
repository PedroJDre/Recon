from sqlalchemy import select
from sqlalchemy.orm import Session

from recon.users.models import UserRow


def add_user(session: Session, user: UserRow) -> UserRow:
    session.add(user)
    session.commit()
    session.refresh(user)
    return user


def find_user(session: Session, email: str) -> UserRow | None:
    query = select(UserRow).where(UserRow.email == email)
    return session.scalars(query).first()


def list_users(session: Session) -> list[UserRow]:
    query = select(UserRow).order_by(UserRow.id)
    return list(session.scalars(query))
