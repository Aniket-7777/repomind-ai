import logging

from fastapi import APIRouter, HTTPException

from app.core.config import settings
from app.schemas.chat import ChatRequest, ChatResponse
from app.services.rag_service import rag_service

logger = logging.getLogger(__name__)

router = APIRouter(
    prefix="/chat",
    tags=["AI Codebase Chat"],
)


@router.post(
    "/ask",
    response_model=ChatResponse,
)
def ask_repository(request: ChatRequest):
    """
    Ask questions about an indexed GitHub repository
    using retrieval-augmented generation.
    """

    if not settings.GEMINI_API_KEY:
        raise HTTPException(
            status_code=503,
            detail="Gemini API is not configured.",
        )

    try:
        result = rag_service.ask(
            question=request.question,
            repository_owner=request.repository_owner,
            repository_name=request.repository_name,
            top_k=request.top_k,
        )

        return ChatResponse(
            question=request.question,
            answer=result["answer"],
            repository=(f"{request.repository_owner}/{request.repository_name}"),
            total_sources=len(result["sources"]),
            sources=result["sources"],
            model=settings.GEMINI_MODEL,
        )

    except ValueError as exc:
        raise HTTPException(
            status_code=422,
            detail=str(exc),
        ) from exc

    except Exception as exc:
        logger.exception("Repository chat failed")

        raise HTTPException(
            status_code=502,
            detail="Unable to generate the repository answer.",
        ) from exc
