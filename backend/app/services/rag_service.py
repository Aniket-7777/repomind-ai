import logging
from typing import Any

from app.ingestion.embedding_service import EmbeddingService
from app.ingestion.vector_store import vector_store
from app.schemas.chat import SourceCitation
from app.services.graph_retrieval_service import graph_retrieval_service
from app.services.llm_service import llm_service

logger = logging.getLogger(__name__)


class RAGService:
    """Retrieve code using hybrid search and graph expansion."""

    def __init__(self):
        self.embedding_service = EmbeddingService()
        self.vector_store = vector_store
        self.graph_retrieval_service = graph_retrieval_service
        self.llm_service = llm_service

        self.max_graph_symbols = 30
        self.max_graph_chunks = 20
        self.max_context_chars = 24000

    def _build_context(
        self,
        results: list[dict[str, Any]],
    ) -> tuple[str, list[SourceCitation]]:
        """Build bounded context and source citations."""

        context_parts = []
        citations = []
        seen_chunks = set()
        current_chars = 0

        for result in results:
            file_path = result.get("file_path", "")
            start_line = result.get("start_line")
            end_line = result.get("end_line")
            branch = result.get("branch", "")

            chunk_key = (
                branch,
                file_path,
                start_line,
                end_line,
            )

            if chunk_key in seen_chunks:
                continue

            content = result.get("content", "")

            if not content:
                continue

            seen_chunks.add(chunk_key)

            source_id = f"S{len(citations) + 1}"

            location = file_path

            if start_line is not None:
                location += f":{start_line}"

                if end_line is not None:
                    location += f"-{end_line}"

            graph_relationships = result.get("graph_relationships", [])

            graph_note = ""

            if graph_relationships:
                graph_note = (
                    "Graph relationships: " + ", ".join(graph_relationships) + "\n"
                )

            section = (
                f"[{source_id}]\n"
                f"File: {location}\n"
                f"Branch: {branch}\n"
                f"Function: {result.get('function_name', 'Unknown')}\n"
                f"Type: {result.get('chunk_type', 'Unknown')}\n"
                f"{graph_note}"
                f"Code:\n{content}\n"
            )

            remaining = self.max_context_chars - current_chars

            if remaining <= 0:
                break

            if len(section) > remaining:
                # Do not include truncated source code as if it were
                # a complete evidence chunk.
                break

            context_parts.append(section)
            current_chars += len(section)

            citations.append(
                SourceCitation(
                    source_id=source_id,
                    repository_owner=result.get("repository_owner", ""),
                    repository_name=result.get("repository_name", ""),
                    branch=branch,
                    file_path=file_path,
                    start_line=start_line,
                    end_line=end_line,
                    function_name=result.get("function_name"),
                    chunk_type=result.get("chunk_type"),
                    similarity=result.get("final_score"),
                    content_preview=content[:500],
                )
            )

        return "\n\n".join(context_parts), citations

    def ask(
        self,
        question: str,
        repository_owner: str,
        repository_name: str,
        top_k: int = 8,
    ) -> dict[str, Any]:

        query_embedding = self.embedding_service.generate_embedding(question)

        vector_results = self.vector_store.search_hybrid_chunks(
            query_text=question,
            query_embedding=query_embedding,
            top_k=top_k,
            repository_owner=repository_owner,
            repository_name=repository_name,
        )

        if not vector_results:
            return {
                "answer": (
                    "I couldn't find relevant indexed code in this "
                    "repository. Please check that the repository "
                    "has been indexed and try a more specific question."
                ),
                "sources": [],
            }

        combined_results = list(vector_results)

        # Graph expansion is performed separately for each branch.
        branches: dict[str, list[dict[str, Any]]] = {}

        for result in vector_results:
            branch = result.get("branch")

            if branch:
                branches.setdefault(branch, []).append(result)

        for branch, branch_results in branches.items():
            try:
                graph_symbols = self.graph_retrieval_service.retrieve_related_symbols(
                    owner=repository_owner,
                    repo=repository_name,
                    branch=branch,
                    seed_results=branch_results,
                    max_symbols=self.max_graph_symbols,
                )

                graph_chunks = self.vector_store.get_chunks_for_graph_symbols(
                    repository_owner=repository_owner,
                    repository_name=repository_name,
                    branch=branch,
                    symbols=graph_symbols,
                    max_chunks_per_file=self.max_graph_chunks,
                )

                combined_results.extend(graph_chunks)

                logger.info(
                    "GraphRAG expansion completed for %s/%s@%s: "
                    "%s symbols, %s source chunks",
                    repository_owner,
                    repository_name,
                    branch,
                    len(graph_symbols),
                    len(graph_chunks),
                )

            except Exception:
                logger.exception(
                    "Graph retrieval failed for %s/%s@%s. "
                    "Continuing with vector results.",
                    repository_owner,
                    repository_name,
                    branch,
                )

        context, citations = self._build_context(combined_results)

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
