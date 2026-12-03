from sqlalchemy.orm import Session

from recon.users import repository
from recon.users.models import UserRow
from recon.users.schemas import NewUser


def create_user(session: Session, new: NewUser) -> UserRow:
    if repository.find_user(session, new.email) is not None:
        raise ValueError(f"{new.email} is already registered")

    user = UserRow(**new.model_dump())
    return repository.add_user(session, user)


def list_users(session: Session) -> list[UserRow]:
    return repository.list_users(session)
