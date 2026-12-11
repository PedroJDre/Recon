from sqlalchemy.orm import Session

from recon.users import repository
from recon.users.models import UserRow
from recon.users.schemas import NewUser


def create_user(session: Session, new: NewUser) -> UserRow:
    if repository.find_user(session, new.email) is not None:
        raise ValueError(f"{new.email} is already registered")
    row = UserRow(name=new.name, email=new.email)
    return repository.add_user(session, row)


def list_users(session: Session) -> list[UserRow]:
    return repository.list_users(session)


def get_user(session: Session, user_id: int) -> UserRow | None:
    return repository.get_user(session, user_id)


def update_user(session: Session, user_id: int, new: NewUser) -> UserRow | None:
    row = repository.get_user(session, user_id)
    if row is None:
        return None
    other = repository.find_user(session, new.email)
    if other is not None and other.id != user_id:
        raise ValueError(f"{new.email} is already registered")
    row.name = new.name
    row.email = new.email
    return repository.save_user(session, row)


def delete_user(session: Session, user_id: int) -> bool:
    row = repository.get_user(session, user_id)
    if row is None:
        return False
    repository.delete_user(session, row)
    return True


def summarise_users(session: Session) -> dict:
    by_domain = {}
    users = repository.list_users(session)
    for user in users:
        domain = user.email.split("@")[-1].lower()
        by_domain[domain] = by_domain.get(domain, 0) + 1
    return {"total_users": len(users), "by_domain": by_domain}
