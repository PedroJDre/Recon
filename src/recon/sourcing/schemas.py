from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class NewDataSource(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    name: str = Field(min_length=1, max_length=100)
    kind: str = Field(min_length=1, max_length=20)
    is_active: bool = True


class DataSourceOut(NewDataSource):
    model_config = ConfigDict(from_attributes=True)

    id: int


class SyncRunOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    source_id: int
    started_at: datetime
    status: str
    companies_added: int
    contacts_added: int
    duplicates_skipped: int


class SyncStats(BaseModel):
    total_runs: int
    success_rate: float
    average_records_per_run: float
