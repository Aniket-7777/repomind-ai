import logging
from typing import Any

from app.ingestion.graph_store import graph_store

logger = logging.getLogger(__name__)


class GraphRetrievalService:
    """Retrieve repository-related symbols from the Neo4j code graph."""

    def __init__(self):
        self.graph_store = graph_store

    @staticmethod
    def _repository_id(owner: str, repo: str, branch: str) -> str:
        return f"{owner}/{repo}@{branch}"

    def retrieve_related_symbols(
        self,
        owner: str,
        repo: str,
        branch: str,
        seed_results: list[dict[str, Any]],
        max_symbols: int = 30,
    ) -> list[dict[str, Any]]:

        if not seed_results:
            return []

        if max_symbols < 1:
            raise ValueError("max_symbols must be at least 1.")

        repository_id = self._repository_id(owner, repo, branch)

        seed_files = sorted(
            {item.get("file_path") for item in seed_results if item.get("file_path")}
        )

        seed_functions = sorted(
            {
                item.get("function_name")
                for item in seed_results
                if item.get("function_name")
            }
        )

        if not seed_files:
            return []

        candidates: dict[tuple, dict[str, Any]] = {}

        # -----------------------------------------------------
        # 1. CALLS: Retrieve connected functions and methods.
        # Function nodes are scoped through their owning files.
        # -----------------------------------------------------

        if seed_functions:
            call_query = """
                MATCH (source:File)
                WHERE source.repository_id = $repository_id
                  AND source.path IN $seed_files

                MATCH (source)-[:DEFINES]->(seed:Function)
                WHERE seed.name IN $seed_functions
                   OR seed.qualified_name IN $seed_functions

                MATCH (seed)-[rel:CALLS]-(related:Function)

                MATCH (related_file:File)-[:DEFINES]->(related)
                WHERE related_file.repository_id = $repository_id
                  AND related.id <> seed.id

                RETURN DISTINCT
                    related.name AS function_name,
                    related.qualified_name AS qualified_name,
                    related.file_path AS file_path,
                    related.start_line AS start_line,
                    related.end_line AS end_line,
                    related.kind AS chunk_type,
                    type(rel) AS relationship

                LIMIT $max_symbols
            """

            rows = self.graph_store.client.execute_query(
                call_query,
                {
                    "repository_id": repository_id,
                    "seed_files": seed_files,
                    "seed_functions": seed_functions,
                    "max_symbols": max_symbols,
                },
            )

            for row in rows:
                self._add_candidate(candidates, row, "CALLS")

            # Also include methods attached through Class nodes.
            method_call_query = """
                MATCH (source:File)-[:DEFINES]->(seed_class:Class)
                      -[:DEFINES]->(seed:Function)

                WHERE source.repository_id = $repository_id
                  AND source.path IN $seed_files
                  AND (
                      seed.name IN $seed_functions
                      OR seed.qualified_name IN $seed_functions
                  )

                MATCH (seed)-[rel:CALLS]-(related:Function)

                MATCH (related_file:File)-[:DEFINES]->(related)
                WHERE related_file.repository_id = $repository_id

                RETURN DISTINCT
                    related.name AS function_name,
                    related.qualified_name AS qualified_name,
                    related.file_path AS file_path,
                    related.start_line AS start_line,
                    related.end_line AS end_line,
                    related.kind AS chunk_type,
                    type(rel) AS relationship

                LIMIT $max_symbols
            """

            rows = self.graph_store.client.execute_query(
                method_call_query,
                {
                    "repository_id": repository_id,
                    "seed_files": seed_files,
                    "seed_functions": seed_functions,
                    "max_symbols": max_symbols,
                },
            )

            for row in rows:
                self._add_candidate(candidates, row, "CALLS")

        # -----------------------------------------------------
        # 2. IMPORTS: Retrieve functions from connected files.
        # -----------------------------------------------------

        import_query = """
            MATCH (seed:File)-[:IMPORTS]-(related:File)

            WHERE seed.repository_id = $repository_id
              AND related.repository_id = $repository_id
              AND seed.path IN $seed_files

            OPTIONAL MATCH (related)-[:DEFINES]->(top_fn:Function)

            OPTIONAL MATCH (related)-[:DEFINES]->(:Class)
                          -[:DEFINES]->(method:Function)

            WITH collect(DISTINCT top_fn)
                 + collect(DISTINCT method) AS functions

            UNWIND functions AS fn
            WITH DISTINCT fn
            WHERE fn IS NOT NULL

            RETURN
                fn.name AS function_name,
                fn.qualified_name AS qualified_name,
                fn.file_path AS file_path,
                fn.start_line AS start_line,
                fn.end_line AS end_line,
                fn.kind AS chunk_type,
                'IMPORTS' AS relationship

            LIMIT $max_symbols
        """

        rows = self.graph_store.client.execute_query(
            import_query,
            {
                "repository_id": repository_id,
                "seed_files": seed_files,
                "max_symbols": max_symbols,
            },
        )

        for row in rows:
            self._add_candidate(candidates, row, "IMPORTS")

        # -----------------------------------------------------
        # 3. INHERITS: Retrieve methods of related classes.
        # -----------------------------------------------------

        inheritance_query = """
            MATCH (seed_file:File)-[:DEFINES]->(seed_class:Class)
                  -[:INHERITS]-(related_class:Class)

            WHERE seed_file.repository_id = $repository_id
              AND related_class.repository_id = $repository_id
              AND seed_file.path IN $seed_files

            MATCH (related_file:File)-[:DEFINES]->(related_class)

            OPTIONAL MATCH (related_class)-[:DEFINES]->(method:Function)

            RETURN DISTINCT
                method.name AS function_name,
                method.qualified_name AS qualified_name,
                method.file_path AS file_path,
                method.start_line AS start_line,
                method.end_line AS end_line,
                method.kind AS chunk_type,
                'INHERITS' AS relationship

            LIMIT $max_symbols
        """

        rows = self.graph_store.client.execute_query(
            inheritance_query,
            {
                "repository_id": repository_id,
                "seed_files": seed_files,
                "max_symbols": max_symbols,
            },
        )

        for row in rows:
            self._add_candidate(candidates, row, "INHERITS")

        return list(candidates.values())[:max_symbols]

    @staticmethod
    def _add_candidate(
        candidates: dict,
        item: dict[str, Any],
        relationship: str,
    ) -> None:

        file_path = item.get("file_path")
        function_name = item.get("function_name")

        if not file_path or not function_name:
            return

        key = (
            file_path,
            function_name,
            item.get("start_line"),
            item.get("end_line"),
        )

        if key in candidates:
            relationships = set(candidates[key]["relationships"])
            relationships.add(relationship)
            candidates[key]["relationships"] = sorted(relationships)
            return

        candidates[key] = {
            "file_path": file_path,
            "function_name": function_name,
            "qualified_name": item.get("qualified_name"),
            "start_line": item.get("start_line"),
            "end_line": item.get("end_line"),
            "chunk_type": item.get("chunk_type") or "function",
            "relationships": [relationship],
        }


graph_retrieval_service = GraphRetrievalService()
