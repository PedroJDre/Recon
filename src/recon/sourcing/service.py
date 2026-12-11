from sqlalchemy.orm import Session

from recon.sourcing import repository, sync
from recon.sourcing.models import DataSourceRow, SyncRunRow
from recon.sourcing.schemas import NewDataSource, SyncStats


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


def sync_source(session: Session, source_id: int) -> SyncRunRow:
    source = get_source(session, source_id)
    if not source.is_active:
        raise ValueError(f"{source.name} is not active")
    return sync.run_sync(session, source)


def list_runs(session: Session) -> list[SyncRunRow]:
    return repository.list_runs(session)


def sync_stats(session: Session) -> SyncStats:
    runs = repository.list_runs(session)
    if not runs:
        return SyncStats(total_runs=0, success_rate=0, average_records_per_run=0)
    successful = [run for run in runs if run.status == "success"]
    records = sum(run.companies_added + run.contacts_added for run in runs)
    return SyncStats(
        total_runs=len(runs),
        success_rate=round(100 * len(successful) / len(runs), 1),
        average_records_per_run=round(records / len(runs), 1),
    )
