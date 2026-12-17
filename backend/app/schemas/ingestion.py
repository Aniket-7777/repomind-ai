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
    # Repository processing statistics
    total_eligible_python_files: int
    files_selected: int
    files_skipped: int
    max_files: int
    file_limit_reached: bool
    tree_truncated: bool

    # Supabase vector indexing statistics
    files_indexed: int
    chunks_stored: int
    files_failed: int

    # Neo4j graph indexing statistics
    graph_files_indexed: int
    graph_classes_stored: int
    graph_functions_stored: int
    graph_calls_resolved: int
    graph_files_failed: int


class IngestionResponse(BaseModel):
    success: bool
    repository: str
    branch: str
    summary: IngestionSummary
    failed_files: list[FailedFile]
    graph_failed_files: list[FailedFile]
