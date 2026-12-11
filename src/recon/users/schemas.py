from pydantic import BaseModel, ConfigDict, Field


class NewUser(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    name: str = Field(min_length=1, max_length=100)
    email: str = Field(min_length=3, max_length=200)


class UserOut(NewUser):
    model_config = ConfigDict(from_attributes=True)

    id: int


class UserSummary(BaseModel):
    total_users: int
    by_domain: dict[str, int]
