from pydantic import BaseModel, ConfigDict, Field


class NewDataSource(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    name: str = Field(min_length=1, max_length=100)
    kind: str = Field(min_length=1, max_length=20)
    is_active: bool = True


class DataSourceOut(NewDataSource):
    model_config = ConfigDict(from_attributes=True)

    id: int
