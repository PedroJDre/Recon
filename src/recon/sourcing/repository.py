from sqlalchemy import select
from sqlalchemy.orm import Session

from recon.sourcing.models import DataSourceRow, SyncRunRow


def add_source(session: Session, source: DataSourceRow) -> DataSourceRow:
    session.add(source)
    session.commit()
    session.refresh(source)
    return source


def get_source(session: Session, source_id: int) -> DataSourceRow | None:
    return session.get(DataSourceRow, source_id)


def find_source_by_name(session: Session, name: str) -> DataSourceRow | None:
    query = select(DataSourceRow).where(DataSourceRow.name == name)
    return session.scalars(query).first()


def list_sources(session: Session) -> list[DataSourceRow]:
    query = select(DataSourceRow).order_by(DataSourceRow.id)
    return list(session.scalars(query))


def save_source(session: Session, source: DataSourceRow) -> DataSourceRow:
    session.commit()
    session.refresh(source)
    return source


def delete_source(session: Session, source: DataSourceRow) -> None:
    session.delete(source)
    session.commit()


def add_run(session: Session, run: SyncRunRow) -> SyncRunRow:
    session.add(run)
    session.commit()
    session.refresh(run)
    return run


def list_runs(session: Session) -> list[SyncRunRow]:
    query = select(SyncRunRow).order_by(SyncRunRow.id.desc())
    return list(session.scalars(query))
