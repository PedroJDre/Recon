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
