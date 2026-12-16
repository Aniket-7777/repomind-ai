from typing import Any

from app.ingestion.embedding_service import EmbeddingService
from app.ingestion.vector_store import vector_store
from app.schemas.chat import SourceCitation
from app.services.llm_service import llm_service


class RAGService:
    """Retrieve repository code and generate grounded answers."""

    def __init__(self):
        self.embedding_service = EmbeddingService()
        self.vector_store = vector_store
        self.llm_service = llm_service

    def _build_context(
        self,
        results: list[dict[str, Any]],
    ) -> tuple[str, list[SourceCitation]]:

        context_parts = []
        citations = []
        seen_chunks = set()

        max_context_chars = 24000
        current_chars = 0

        for result in results:
            file_path = result.get("file_path", "")

            start_line = result.get("start_line")
            end_line = result.get("end_line")

            chunk_key = (
                file_path,
                start_line,
                end_line,
            )

            if chunk_key in seen_chunks:
                continue

            seen_chunks.add(chunk_key)

            content = result.get("content", "")

            if not content:
                continue

            source_id = f"S{len(citations) + 1}"

            location = file_path

            if start_line is not None:
                location += f":{start_line}"

                if end_line is not None:
                    location += f"-{end_line}"

            section = (
                f"[{source_id}]\n"
                f"File: {location}\n"
                f"Function: {result.get('function_name', 'Unknown')}\n"
                f"Type: {result.get('chunk_type', 'Unknown')}\n"
                f"Code:\n{content}\n"
            )

            remaining = max_context_chars - current_chars

            if remaining <= 0:
                break

            if len(section) > remaining:
                section = section[:remaining]

            context_parts.append(section)
            current_chars += len(section)

            citations.append(
                SourceCitation(
                    source_id=source_id,
                    repository_owner=result.get("repository_owner", ""),
                    repository_name=result.get("repository_name", ""),
                    branch=result.get("branch", ""),
                    file_path=file_path,
                    start_line=start_line,
                    end_line=end_line,
                    function_name=result.get("function_name"),
                    chunk_type=result.get("chunk_type"),
                    similarity=result.get("final_score"),
                    content_preview=content[:500],
                )
            )

            if current_chars >= max_context_chars:
                break

        return "\n\n".join(context_parts), citations

    def ask(
        self,
        question: str,
        repository_owner: str,
        repository_name: str,
        top_k: int = 8,
    ) -> dict[str, Any]:

        query_embedding = self.embedding_service.generate_embedding(question)

        results = self.vector_store.search_hybrid_chunks(
            query_text=question,
            query_embedding=query_embedding,
            top_k=top_k,
            repository_owner=repository_owner,
            repository_name=repository_name,
        )

        if not results:
            return {
                "answer": (
                    "I couldn't find relevant indexed code in this "
                    "repository. Please check that the repository "
                    "has been indexed and try a more specific question."
                ),
                "sources": [],
            }

        context, citations = self._build_context(results)

        if not citations:
            return {
                "answer": (
                    "Relevant search results were returned, but no "
                    "usable source code was available."
                ),
                "sources": [],
            }

        answer = self.llm_service.generate_answer(
            question=question,
            context=context,
        )

        return {
            "answer": answer,
            "sources": citations,
        }


rag_service = RAGService()
