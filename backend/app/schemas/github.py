from pydantic import BaseModel, Field


class RepositoryInspectRequest(BaseModel):
    owner: str = Field(
        min_length=1,
        max_length=39,
        pattern=r"^[A-Za-z0-9](?:[A-Za-z0-9-]*[A-Za-z0-9])?$",
    )

    repo: str = Field(min_length=1, max_length=100, pattern=r"^[A-Za-z0-9._-]+$")

    branch: str | None = Field(default=None, min_length=1, max_length=250)
