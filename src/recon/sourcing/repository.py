from sqlalchemy import select
from sqlalchemy.orm import Session

from recon.sourcing.models import DataSourceRow


def add_source(session: Session, source: DataSourceRow) -> DataSourceRow:
    session.add(source)
    session.commit()
    session.refresh(source)
    return source


def find_source_by_name(session: Session, name: str) -> DataSourceRow | None:
    query = select(DataSourceRow).where(DataSourceRow.name == name)
    return session.scalars(query).first()


def list_sources(session: Session) -> list[DataSourceRow]:
    query = select(DataSourceRow).order_by(DataSourceRow.id)
    return list(session.scalars(query))
