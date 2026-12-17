from typing import Any

from app.core.neo4j_client import neo4j_client


class GraphStore:
    """Store repository structure and code relationships in Neo4j."""

    def __init__(self):
        self.client = neo4j_client

    @staticmethod
    def _repository_id(owner: str, repo: str, branch: str) -> str:
        return f"{owner}/{repo}@{branch}"

    @staticmethod
    def _file_id(
        owner: str,
        repo: str,
        branch: str,
        file_path: str,
    ) -> str:
        return f"{owner}/{repo}@{branch}:{file_path}"

    @staticmethod
    def _symbol_id(file_id: str, qualified_name: str) -> str:
        return f"{file_id}::{qualified_name}"

    def initialize_schema(self) -> None:
        """Create uniqueness constraints for graph entities."""

        queries = [
            """
            CREATE CONSTRAINT repository_id_unique IF NOT EXISTS
            FOR (n:Repository)
            REQUIRE n.id IS UNIQUE
            """,
            """
            CREATE CONSTRAINT file_id_unique IF NOT EXISTS
            FOR (n:File)
            REQUIRE n.id IS UNIQUE
            """,
            """
            CREATE CONSTRAINT class_id_unique IF NOT EXISTS
            FOR (n:Class)
            REQUIRE n.id IS UNIQUE
            """,
            """
            CREATE CONSTRAINT function_id_unique IF NOT EXISTS
            FOR (n:Function)
            REQUIRE n.id IS UNIQUE
            """,
        ]

        for query in queries:
            self.client.execute_query(query)

    def upsert_file_graph(
        self,
        owner: str,
        repo: str,
        branch: str,
        file_path: str,
        parsed_data: dict[str, Any],
        relationships: dict[str, Any],
    ) -> dict[str, int]:
        """Store one parsed Python file and its resolved relationships."""

        repository_id = self._repository_id(owner, repo, branch)
        file_id = self._file_id(owner, repo, branch, file_path)

        classes = parsed_data.get("classes", [])
        functions = parsed_data.get("functions", [])
        calls = relationships.get("calls", [])

        # Build stable class and function identifiers.
        class_records = []
        class_ids = {}

        for item in classes:
            name = item["name"]
            class_id = self._symbol_id(file_id, name)

            class_ids[name] = class_id

            class_records.append(
                {
                    "id": class_id,
                    "name": name,
                    "start_line": item.get("start_line"),
                    "end_line": item.get("end_line"),
                }
            )

        function_records = []
        function_ids = {}

        for item in functions:
            qualified_name = item["qualified_name"]
            function_id = self._symbol_id(file_id, qualified_name)

            function_ids[qualified_name] = function_id

            function_records.append(
                {
                    "id": function_id,
                    "name": item["name"],
                    "qualified_name": qualified_name,
                    "kind": item.get("kind", "function"),
                    "class_name": item.get("class_name"),
                    "parameters": item.get("parameters", ""),
                    "start_line": item.get("start_line"),
                    "end_line": item.get("end_line"),
                }
            )

        # Create repository and file nodes.
        self.client.execute_query(
            """
            MERGE (r:Repository {id: $repository_id})
            SET r.owner = $owner,
                r.name = $repo,
                r.branch = $branch

            MERGE (f:File {id: $file_id})
            SET f.path = $file_path,
                f.language = 'python',
                f.repository_id = $repository_id

            MERGE (r)-[:CONTAINS]->(f)
            """,
            {
                "repository_id": repository_id,
                "owner": owner,
                "repo": repo,
                "branch": branch,
                "file_id": file_id,
                "file_path": file_path,
            },
        )

        # Create class nodes and file-to-class relationships.
        if class_records:
            self.client.execute_query(
                """
                MATCH (f:File {id: $file_id})
                UNWIND $classes AS item

                MERGE (c:Class {id: item.id})
                SET c.name = item.name,
                    c.start_line = item.start_line,
                    c.end_line = item.end_line,
                    c.file_path = $file_path

                MERGE (f)-[:DEFINES]->(c)
                """,
                {
                    "file_id": file_id,
                    "file_path": file_path,
                    "classes": class_records,
                },
            )

        # Create function and method nodes.
        for item in function_records:
            if item["kind"] == "method" and item["class_name"]:
                class_id = class_ids.get(item["class_name"])

                if class_id:
                    self.client.execute_query(
                        """
                        MATCH (c:Class {id: $class_id})
                        MERGE (fn:Function {id: $function_id})
                        SET fn.name = $name,
                            fn.qualified_name = $qualified_name,
                            fn.kind = $kind,
                            fn.parameters = $parameters,
                            fn.start_line = $start_line,
                            fn.end_line = $end_line,
                            fn.file_path = $file_path

                        MERGE (c)-[:DEFINES]->(fn)
                        """,
                        {
                            **item,
                            "class_id": class_id,
                            "function_id": item["id"],
                            "file_path": file_path,
                        },
                    )
                    continue

            self.client.execute_query(
                """
                MATCH (f:File {id: $file_id})
                MERGE (fn:Function {id: $function_id})
                SET fn.name = $name,
                    fn.qualified_name = $qualified_name,
                    fn.kind = $kind,
                    fn.parameters = $parameters,
                    fn.start_line = $start_line,
                    fn.end_line = $end_line,
                    fn.file_path = $file_path

                MERGE (f)-[:DEFINES]->(fn)
                """,
                {
                    **item,
                    "file_id": file_id,
                    "function_id": item["id"],
                    "file_path": file_path,
                },
            )

        # Resolve and create CALLS relationships.
        # Only create an edge when caller and callee resolve uniquely.
        call_records = []

        for call in calls:
            caller = call.get("caller")
            callee = call.get("callee")

            if not caller or not callee:
                continue

            caller_id = function_ids.get(caller)

            if not caller_id:
                continue

            # Exact qualified-name match first.
            candidates = []

            if callee in function_ids:
                candidates = [function_ids[callee]]
            else:
                # A simple name is safe only if it resolves uniquely.
                candidates = [
                    item["id"] for item in function_records if item["name"] == callee
                ]

            if len(candidates) != 1:
                continue

            call_records.append(
                {
                    "caller_id": caller_id,
                    "callee_id": candidates[0],
                    "line": call.get("line"),
                }
            )

        if call_records:
            self.client.execute_query(
                """
                UNWIND $calls AS item

                MATCH (caller:Function {id: item.caller_id})
                MATCH (callee:Function {id: item.callee_id})

                MERGE (caller)-[rel:CALLS {
                    line: item.line
                }]->(callee)
                """,
                {"calls": call_records},
            )

        return {
            "classes_created_or_updated": len(class_records),
            "functions_created_or_updated": len(function_records),
            "calls_resolved": len(call_records),
        }

    def get_repository_graph(
        self,
        owner: str,
        repo: str,
        branch: str,
    ) -> list[dict]:
        """Retrieve files, classes and functions for a repository."""

        repository_id = self._repository_id(owner, repo, branch)

        return self.client.execute_query(
            """
            MATCH (r:Repository {id: $repository_id})
                  -[:CONTAINS]->(f:File)

            OPTIONAL MATCH (f)-[:DEFINES]->(c:Class)
            OPTIONAL MATCH (f)-[:DEFINES]->(fn:Function)
            OPTIONAL MATCH (c)-[:DEFINES]->(method:Function)

            RETURN
                f.path AS file_path,
                collect(DISTINCT c.name) AS classes,
                collect(DISTINCT fn.qualified_name)
                    + collect(DISTINCT method.qualified_name) AS functions
            ORDER BY file_path
            """,
            {"repository_id": repository_id},
        )

    def get_graph_counts(self) -> dict[str, int]:
        """Return total graph node and relationship counts."""

        result = self.client.execute_query(
            """
            MATCH (n)
            WITH count(n) AS node_count

            MATCH ()-[r]->()
            RETURN
                node_count,
                count(r) AS relationship_count
            """
        )

        if not result:
            return {"nodes": 0, "relationships": 0}

        return {
            "nodes": result[0]["node_count"],
            "relationships": result[0]["relationship_count"],
        }


graph_store = GraphStore()
