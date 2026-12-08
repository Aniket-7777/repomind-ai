from fastapi import APIRouter, HTTPException

from app.ingestion.ingestion_service import ingestion_service
from app.schemas.ingestion import (
    IngestionRequest,
    IngestionResponse,
)

router = APIRouter(
    prefix="/ingestion",
    tags=["Repository Ingestion"],
)


@router.post("/index", response_model=IngestionResponse)
async def index_repository(request: IngestionRequest):
    """
    Fetch, parse, chunk, embed and index a GitHub repository.
    """
    try:
        result = await ingestion_service.ingest_repository(
            owner=request.owner,
            repo=request.repo,
            branch=request.branch,
            max_files=request.max_files,
        )

        return result

    except HTTPException:
        raise

    except ValueError as exc:
        raise HTTPException(
            status_code=422,
            detail=str(exc),
        ) from exc
