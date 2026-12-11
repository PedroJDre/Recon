from sqlalchemy import select
from sqlalchemy.orm import Session

from recon.users.models import UserRow


def add_user(session: Session, row: UserRow) -> UserRow:
    session.add(row)
    session.commit()
    session.refresh(row)
    return row


def find_user(session: Session, email: str) -> UserRow | None:
    query = select(UserRow).where(UserRow.email == email)
    return session.scalars(query).first()


def get_user(session: Session, user_id: int) -> UserRow | None:
    return session.get(UserRow, user_id)


def list_users(session: Session) -> list[UserRow]:
    query = select(UserRow).order_by(UserRow.id)
    return list(session.scalars(query))


def save_user(session: Session, row: UserRow) -> UserRow:
    session.commit()
    session.refresh(row)
    return row


def delete_user(session: Session, row: UserRow) -> None:
    session.delete(row)
    session.commit()
