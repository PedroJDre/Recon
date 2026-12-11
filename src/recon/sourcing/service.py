from sqlalchemy.orm import Session

from recon.sourcing import repository
from recon.sourcing.models import DataSourceRow
from recon.sourcing.schemas import NewDataSource


def create_source(session: Session, new: NewDataSource) -> DataSourceRow:
    if repository.find_source_by_name(session, new.name) is not None:
        raise ValueError(f"A data source called {new.name} already exists")
    source = DataSourceRow(**new.model_dump())
    return repository.add_source(session, source)


def list_sources(session: Session) -> list[DataSourceRow]:
    return repository.list_sources(session)


def get_source(session: Session, source_id: int) -> DataSourceRow:
    source = repository.get_source(session, source_id)
    if source is None:
        raise LookupError(f"There is no data source with id {source_id}")
    return source


def update_source(
    session: Session, source_id: int, new: NewDataSource
) -> DataSourceRow:
    source = get_source(session, source_id)
    same_name = repository.find_source_by_name(session, new.name)
    if same_name is not None and same_name.id != source_id:
        raise ValueError(f"A data source called {new.name} already exists")
    source.name = new.name
    source.kind = new.kind
    source.is_active = new.is_active
    return repository.save_source(session, source)


def delete_source(session: Session, source_id: int) -> None:
    source = get_source(session, source_id)
    repository.delete_source(session, source)
