import math
from typing import Any

from app.core.config import settings
from app.core.supabase_client import get_supabase_admin_client


class VectorStore:
    """Store and retrieve code embeddings using Supabase pgvector."""

    def __init__(self):
        self.client = get_supabase_admin_client()
        self.embedding_dimensions = settings.EMBEDDING_DIMENSIONS

    def _validate_embedding(self, embedding: list[float]) -> None:
        if not isinstance(embedding, list):
            raise TypeError("Embedding must be a list of numbers.")

        if len(embedding) != self.embedding_dimensions:
            raise ValueError(
                f"Expected {self.embedding_dimensions} dimensions, "
                f"received {len(embedding)}."
            )

        if not all(
            isinstance(value, (int, float))
            and not isinstance(value, bool)
            and math.isfinite(value)
            for value in embedding
        ):
            raise TypeError("Embedding must contain only finite numbers.")

    @staticmethod
    def _format_vector(embedding: list[float]) -> str:
        """Format a Python list as a pgvector literal."""
        return "[" + ",".join(str(float(value)) for value in embedding) + "]"

    def upsert_chunks(
        self,
        chunks: list[dict[str, Any]],
        batch_size: int = 100,
    ) -> int:
        """Insert or update code chunks."""
        if not chunks:
            return 0

        if batch_size < 1:
            raise ValueError("batch_size must be at least 1.")

        records = []

        for chunk in chunks:
            required_fields = [
                "repository_owner",
                "repository_name",
                "branch",
                "file_path",
                "chunk_index",
                "content",
                "embedding",
            ]

            missing_fields = [field for field in required_fields if field not in chunk]

            if missing_fields:
                raise ValueError(f"Chunk is missing required fields: {missing_fields}")

            embedding = chunk["embedding"]
            self._validate_embedding(embedding)

            core_fields = {
                "repository_owner",
                "repository_name",
                "branch",
                "file_path",
                "chunk_index",
                "content",
                "embedding",
                "start_line",
                "end_line",
                "language",
            }

            metadata = {
                key: value for key, value in chunk.items() if key not in core_fields
            }

            records.append(
                {
                    "repository_owner": chunk["repository_owner"],
                    "repository_name": chunk["repository_name"],
                    "branch": chunk["branch"],
                    "file_path": chunk["file_path"],
                    "chunk_index": chunk["chunk_index"],
                    "content": chunk["content"],
                    "start_line": chunk.get("start_line"),
                    "end_line": chunk.get("end_line"),
                    "language": chunk.get("language"),
                    "metadata": metadata,
                    "embedding": self._format_vector(embedding),
                }
            )

        inserted_or_updated = 0

        for start in range(0, len(records), batch_size):
            batch = records[start : start + batch_size]

            response = (
                self.client.table("code_chunks")
                .upsert(
                    batch,
                    on_conflict=(
                        "repository_owner,repository_name,branch,file_path,chunk_index"
                    ),
                )
                .execute()
            )

            inserted_or_updated += len(response.data or [])

        return inserted_or_updated

    def search_similar_chunks(
        self,
        query_embedding: list[float],
        top_k: int = 5,
        repository_owner: str | None = None,
        repository_name: str | None = None,
    ) -> list[dict[str, Any]]:
        """Retrieve the most semantically similar code chunks."""
        self._validate_embedding(query_embedding)

        if top_k < 1:
            raise ValueError("top_k must be at least 1.")

        response = self.client.rpc(
            "match_code_chunks",
            {
                "query_embedding": self._format_vector(query_embedding),
                "match_count": top_k,
                "filter_owner": repository_owner,
                "filter_repo": repository_name,
            },
        ).execute()

        return response.data or []

    def search_hybrid_chunks(
        self,
        query_text: str,
        query_embedding: list[float],
        top_k: int = 10,
        repository_owner: str | None = None,
        repository_name: str | None = None,
    ) -> list[dict[str, Any]]:
        """
        Retrieve code chunks using vector similarity,
        keyword relevance and metadata-aware ranking.
        """
        if not query_text or not query_text.strip():
            raise ValueError("Query text cannot be empty.")

        self._validate_embedding(query_embedding)

        if top_k < 1:
            raise ValueError("top_k must be at least 1.")

        response = self.client.rpc(
            "hybrid_search_code_chunks",
            {
                "query_text": query_text,
                "query_embedding": self._format_vector(query_embedding),
                "match_count": top_k,
                "filter_owner": repository_owner,
                "filter_repo": repository_name,
            },
        ).execute()

        return response.data or []


vector_store = VectorStore()
