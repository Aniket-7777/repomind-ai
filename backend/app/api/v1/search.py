from fastapi import APIRouter, HTTPException

from app.ingestion.embedding_service import EmbeddingService
from app.ingestion.vector_store import vector_store
from app.schemas.search import (
    SemanticSearchRequest,
    SemanticSearchResponse,
)

router = APIRouter(
    prefix="/search",
    tags=["Semantic Code Search"],
)

embedding_service = EmbeddingService()


@router.post(
    "/semantic",
    response_model=SemanticSearchResponse,
)
async def semantic_search(request: SemanticSearchRequest):
    """
    Search indexed repository code using natural language.
    """
    try:
        query_embedding = embedding_service.generate_embedding(request.query)

        results = vector_store.search_similar_chunks(
            query_embedding=query_embedding,
            top_k=request.top_k,
            repository_owner=request.repository_owner,
            repository_name=request.repository_name,
        )

        return {
            "query": request.query,
            "total_results": len(results),
            "results": results,
        }

    except ValueError as exc:
        raise HTTPException(
            status_code=422,
            detail=str(exc),
        ) from exc

    except Exception as exc:
        raise HTTPException(
            status_code=500,
            detail="Semantic search failed.",
        ) from exc
