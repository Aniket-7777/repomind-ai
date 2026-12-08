from pydantic import BaseModel, Field


class IngestionRequest(BaseModel):
    owner: str = Field(min_length=1, max_length=39)
    repo: str = Field(min_length=1, max_length=100)
    branch: str | None = Field(default=None, max_length=250)
    max_files: int = Field(default=5, ge=1, le=500)


class FailedFile(BaseModel):
    path: str
    reason: str


class IngestionSummary(BaseModel):
    total_eligible_python_files: int
    files_selected: int
    files_indexed: int
    chunks_stored: int
    files_skipped: int
    files_failed: int
    max_files: int
    file_limit_reached: bool
    tree_truncated: bool


class IngestionResponse(BaseModel):
    success: bool
    repository: str
    branch: str
    summary: IngestionSummary
    failed_files: list[FailedFile]
