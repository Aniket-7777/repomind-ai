from pydantic import BaseModel, Field


class ChatRequest(BaseModel):
    question: str = Field(min_length=3, max_length=2000)

    repository_owner: str = Field(min_length=1, max_length=39)

    repository_name: str = Field(min_length=1, max_length=100)

    top_k: int = Field(default=8, ge=1, le=12)


class SourceCitation(BaseModel):
    source_id: str
    repository_owner: str
    repository_name: str
    branch: str
    file_path: str
    start_line: int | None = None
    end_line: int | None = None
    function_name: str | None = None
    chunk_type: str | None = None
    similarity: float | None = None
    content_preview: str


class ChatResponse(BaseModel):
    question: str
    answer: str
    repository: str
    total_sources: int
    sources: list[SourceCitation]
    model: str
