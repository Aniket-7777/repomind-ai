from typing import Any

from fastapi import HTTPException

from app.ingestion.code_chunker import CodeChunker
from app.ingestion.code_parser import python_parser
from app.ingestion.embedding_service import EmbeddingService
from app.ingestion.filters import MAX_FILE_SIZE, is_allowed_file
from app.ingestion.github_client import GitHubClient
from app.ingestion.graph_store import graph_store
from app.ingestion.relationship_extractor import relationship_extractor
from app.ingestion.vector_store import VectorStore


class RepositoryIngestionService:
    """Coordinate GitHub fetching, code parsing, graph storage,
    chunking, embedding generation and vector storage.
    """

    def __init__(self):
        self.github = GitHubClient()
        self.chunker = CodeChunker()
        self.embedding_service = EmbeddingService()
        self.vector_store = VectorStore()
        self.graph_store = graph_store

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
        tree_data = await self.github.get_repository_tree(
            owner,
            repo,
            selected_branch,
        )

        eligible_files = []
        skipped_files = 0

        for item in tree_data.get("tree", []):
            if item.get("type") != "blob":
                continue

            path = item.get("path", "")
            size = item.get("size", 0)

            # Currently, the parser and chunker support Python files.
            if not path.lower().endswith(".py"):
                skipped_files += 1
                continue

            if not is_allowed_file(path, size):
                skipped_files += 1
                continue

            eligible_files.append(item)

        total_eligible_files = len(eligible_files)
        files_to_process = eligible_files[:max_files]

        # Supabase statistics.
        indexed_files = 0
        chunks_stored = 0

        # Neo4j statistics.
        graph_files_indexed = 0
        graph_classes_stored = 0
        graph_functions_stored = 0
        graph_calls_resolved = 0

        # Repository-wide relationship resolution statistics.
        graph_imports_resolved = 0
        graph_inheritance_resolved = 0
        graph_cross_file_calls_resolved = 0
        graph_resolution_error = None

        # Error tracking.
        failed_files: list[dict[str, str]] = []
        graph_failed_files: list[dict[str, str]] = []

        # 3. Process each selected Python file.
        for item in files_to_process:
            path = item["path"]

            try:
                # 4. Download the source file from GitHub.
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

                # 5. Parse Python source code using Tree-sitter.
                parsed_data = python_parser.parse(source_code)

                # 6. Extract code relationships.
                relationships = relationship_extractor.extract(source_code)

                # 7. Store structural information in Neo4j.
                # Graph failures are tracked separately so that
                # Supabase indexing can continue.
                try:
                    graph_result = self.graph_store.upsert_file_graph(
                        owner=owner,
                        repo=repo,
                        branch=selected_branch,
                        file_path=path,
                        parsed_data=parsed_data,
                        relationships=relationships,
                    )

                    graph_files_indexed += 1

                    graph_classes_stored += graph_result["classes_created_or_updated"]

                    graph_functions_stored += graph_result[
                        "functions_created_or_updated"
                    ]

                    graph_calls_resolved += graph_result["calls_resolved"]

                except Exception as exc:
                    graph_failed_files.append(
                        {
                            "path": path,
                            "reason": str(exc),
                        }
                    )

                # 8. Split source code into chunks for vector search.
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

                # 9. Generate embeddings for code chunks.
                texts = [chunk["content"] for chunk in chunks]

                embeddings = self.embedding_service.generate_embeddings(texts)

                if len(embeddings) != len(chunks):
                    raise ValueError("Embedding count does not match chunk count.")

                for chunk, embedding in zip(chunks, embeddings):
                    chunk["embedding"] = embedding

                # 10. Store code chunks and embeddings in Supabase.
                stored_count = self.vector_store.upsert_chunks(chunks)

                chunks_stored += stored_count
                indexed_files += 1

            except HTTPException as exc:
                # Stop processing when GitHub rate limits or access
                # restrictions prevent further repository processing.
                if exc.status_code in (403, 429):
                    raise

                failed_files.append(
                    {
                        "path": path,
                        "reason": str(exc.detail),
                    }
                )

            except Exception as exc:
                # Track unexpected parsing, embedding or storage errors.
                failed_files.append(
                    {
                        "path": path,
                        "reason": str(exc),
                    }
                )

        # 11. Resolve repository-wide relationships.
        # This must happen AFTER all selected files have been stored
        # so imports and calls can find their target files and symbols.
        if graph_files_indexed > 0:
            try:
                resolution_result = self.graph_store.resolve_repository_relationships(
                    owner=owner,
                    repo=repo,
                    branch=selected_branch,
                )

                graph_imports_resolved = resolution_result.get("imports_resolved", 0)

                graph_inheritance_resolved = resolution_result.get(
                    "inheritance_resolved", 0
                )

                graph_cross_file_calls_resolved = resolution_result.get(
                    "cross_file_calls_resolved", 0
                )

                # Include cross-file calls in the overall call count.
                graph_calls_resolved += graph_cross_file_calls_resolved

            except Exception as exc:
                graph_resolution_error = str(exc)

                graph_failed_files.append(
                    {
                        "path": "<repository-relationship-resolution>",
                        "reason": graph_resolution_error,
                    }
                )

        # 12. Prepare the final ingestion response.
        success = len(failed_files) == 0 and len(graph_failed_files) == 0

        return {
            "success": success,
            "repository": f"{owner}/{repo}",
            "branch": selected_branch,
            "summary": {
                # Repository processing statistics.
                "total_eligible_python_files": total_eligible_files,
                "files_selected": len(files_to_process),
                "files_skipped": skipped_files,
                "max_files": max_files,
                "file_limit_reached": total_eligible_files > max_files,
                "tree_truncated": tree_data.get("truncated", False),
                # Supabase vector indexing statistics.
                "files_indexed": indexed_files,
                "chunks_stored": chunks_stored,
                "files_failed": len(failed_files),
                # Neo4j graph indexing statistics.
                "graph_files_indexed": graph_files_indexed,
                "graph_classes_stored": graph_classes_stored,
                "graph_functions_stored": graph_functions_stored,
                "graph_calls_resolved": graph_calls_resolved,
                "graph_files_failed": len(graph_failed_files),
                # Repository-wide relationship resolution statistics.
                "graph_imports_resolved": graph_imports_resolved,
                "graph_inheritance_resolved": graph_inheritance_resolved,
                "graph_cross_file_calls_resolved": (graph_cross_file_calls_resolved),
                "graph_resolution_failed": (graph_resolution_error is not None),
            },
            "failed_files": failed_files,
            "graph_failed_files": graph_failed_files,
            "graph_resolution_error": graph_resolution_error,
        }


ingestion_service = RepositoryIngestionService()
