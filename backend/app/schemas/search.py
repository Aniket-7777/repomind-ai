from pydantic import BaseModel, Field


class SemanticSearchRequest(BaseModel):
    query: str = Field(min_length=3, max_length=2000)
    top_k: int = Field(default=5, ge=1, le=20)
    repository_owner: str | None = Field(default=None, max_length=39)
    repository_name: str | None = Field(default=None, max_length=100)


class SearchResult(BaseModel):
    id: str
    repository_owner: str
    repository_name: str
    branch: str
    file_path: str
    content: str
    start_line: int | None = None
    end_line: int | None = None
    language: str | None = None
    similarity: float


class SemanticSearchResponse(BaseModel):
    query: str
    total_results: int
    results: list[SearchResult]
