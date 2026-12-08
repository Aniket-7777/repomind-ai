from typing import Any

from fastapi import HTTPException

from app.ingestion.code_chunker import CodeChunker
from app.ingestion.embedding_service import EmbeddingService
from app.ingestion.filters import MAX_FILE_SIZE, is_allowed_file
from app.ingestion.github_client import GitHubClient
from app.ingestion.vector_store import VectorStore


class RepositoryIngestionService:
    """Coordinate GitHub fetching, chunking, embedding and storage."""

    def __init__(self):
        self.github = GitHubClient()
        self.chunker = CodeChunker()
        self.embedding_service = EmbeddingService()
        self.vector_store = VectorStore()

    async def ingest_repository(
        self,
        owner: str,
        repo: str,
        branch: str | None = None,
        max_files: int = 500,
    ) -> dict[str, Any]:

        if max_files < 1:
            raise ValueError("max_files must be at least 1.")

        # 1. Fetch repository metadata.
        repository = await self.github.get_repository(owner, repo)
        selected_branch = branch or repository["default_branch"]

        # 2. Fetch the recursive repository tree.
        tree_data = await self.github.get_repository_tree(owner, repo, selected_branch)

        eligible_files = []
        skipped_files = 0

        for item in tree_data.get("tree", []):
            if item.get("type") != "blob":
                continue

            path = item.get("path", "")
            size = item.get("size", 0)

            # The current CodeChunker supports Python only.
            if not path.lower().endswith(".py"):
                skipped_files += 1
                continue

            if not is_allowed_file(path, size):
                skipped_files += 1
                continue

            eligible_files.append(item)

        total_eligible_files = len(eligible_files)
        files_to_process = eligible_files[:max_files]

        indexed_files = 0
        chunks_stored = 0
        failed_files: list[dict[str, str]] = []

        # 3. Download, chunk, embed and store each Python file.
        for item in files_to_process:
            path = item["path"]

            try:
                file_data = await self.github.get_file(
                    owner,
                    repo,
                    path,
                    selected_branch,
                )

                if file_data.get("type") != "file":
                    skipped_files += 1
                    continue

                file_size = file_data.get("size", 0)

                if file_size > MAX_FILE_SIZE:
                    skipped_files += 1
                    continue

                source_code = self.github.decode_file_content(file_data)

                chunks = self.chunker.chunk_source(
                    source_code=source_code,
                    file_path=path,
                    repository_owner=owner,
                    repository_name=repo,
                    branch=selected_branch,
                    language="python",
                )

                if not chunks:
                    skipped_files += 1
                    continue

                # 4. Generate one embedding for each chunk.
                texts = [chunk["content"] for chunk in chunks]
                embeddings = self.embedding_service.generate_embeddings(texts)

                for chunk, embedding in zip(chunks, embeddings):
                    chunk["embedding"] = embedding

                # 5. Save the file's chunks in Supabase.
                stored_count = self.vector_store.upsert_chunks(chunks)

                chunks_stored += stored_count
                indexed_files += 1

            except HTTPException as exc:
                # Do not continue if GitHub rate limiting or access
                # restrictions prevent further repository processing.
                if exc.status_code in (403, 429):
                    raise

                failed_files.append(
                    {
                        "path": path,
                        "reason": str(exc.detail),
                    }
                )

        return {
            "success": len(failed_files) == 0,
            "repository": f"{owner}/{repo}",
            "branch": selected_branch,
            "summary": {
                "total_eligible_python_files": total_eligible_files,
                "files_selected": len(files_to_process),
                "files_indexed": indexed_files,
                "chunks_stored": chunks_stored,
                "files_skipped": skipped_files,
                "files_failed": len(failed_files),
                "max_files": max_files,
                "file_limit_reached": total_eligible_files > max_files,
                "tree_truncated": tree_data.get("truncated", False),
            },
            "failed_files": failed_files,
        }


ingestion_service = RepositoryIngestionService()
