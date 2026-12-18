from typing import Any

from app.core.neo4j_client import neo4j_client


class GraphStore:
    """Store repository structure and code relationships in Neo4j."""

    def __init__(self):
        self.client = neo4j_client

    # ---------------------------------------------------------
    # ID GENERATION
    # ---------------------------------------------------------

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

    # ---------------------------------------------------------
    # DATABASE SCHEMA
    # ---------------------------------------------------------

    def initialize_schema(self) -> None:
        """Create uniqueness constraints for graph entities."""

        queries = [
            """
            CREATE CONSTRAINT repository_id_unique IF NOT EXISTS
            FOR (n:Repository)
            REQUIRE n.id IS UNIQUE
            """,
            """
            CREATE CONSTRAINT call_declaration_id_unique IF NOT EXISTS
            FOR (n:CallDeclaration)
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
            """
            CREATE CONSTRAINT import_id_unique IF NOT EXISTS
            FOR (n:Import)
            REQUIRE n.id IS UNIQUE
            """,
            """
            CREATE CONSTRAINT inheritance_declaration_id_unique IF NOT EXISTS
            FOR (n:InheritanceDeclaration)
            REQUIRE n.id IS UNIQUE
            """,
        ]

        for query in queries:
            self.client.execute_query(query)

    # ---------------------------------------------------------
    # STORE ONE FILE
    # ---------------------------------------------------------

    def upsert_file_graph(
        self,
        owner: str,
        repo: str,
        branch: str,
        file_path: str,
        parsed_data: dict[str, Any],
        relationships: dict[str, Any],
    ) -> dict[str, int]:
        """Store one parsed Python file and its structural relationships."""

        repository_id = self._repository_id(owner, repo, branch)
        file_id = self._file_id(owner, repo, branch, file_path)

        classes = parsed_data.get("classes", [])
        functions = parsed_data.get("functions", [])

        calls = relationships.get("calls", [])
        imports = relationships.get("imports", [])
        inheritance = relationships.get("class_relationships", [])

        # Prepare class records.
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

        # Prepare function records.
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

        # Create repository and file.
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

        # Create class nodes.
        if class_records:
            self.client.execute_query(
                """
                MATCH (f:File {id: $file_id})
                UNWIND $classes AS item

                MERGE (c:Class {id: item.id})
                SET c.name = item.name,
                    c.start_line = item.start_line,
                    c.end_line = item.end_line,
                    c.file_path = $file_path,
                    c.repository_id = $repository_id

                MERGE (f)-[:DEFINES]->(c)
                """,
                {
                    "file_id": file_id,
                    "file_path": file_path,
                    "repository_id": repository_id,
                    "classes": class_records,
                },
            )

        # Create functions and methods.
        for item in function_records:
            class_id = class_ids.get(item["class_name"])

            if item["kind"] == "method" and class_id:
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
                        fn.file_path = $file_path,
                        fn.repository_id = $repository_id

                    MERGE (c)-[:DEFINES]->(fn)
                    """,
                    {
                        **item,
                        "class_id": class_id,
                        "function_id": item["id"],
                        "file_path": file_path,
                        "repository_id": repository_id,
                    },
                )

            else:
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
                        fn.file_path = $file_path,
                        fn.repository_id = $repository_id

                    MERGE (f)-[:DEFINES]->(fn)
                    """,
                    {
                        **item,
                        "file_id": file_id,
                        "function_id": item["id"],
                        "file_path": file_path,
                        "repository_id": repository_id,
                    },
                )

        # -----------------------------------------------------
        # STORE IMPORT DECLARATIONS
        # -----------------------------------------------------

        import_records = []

        for item in imports:
            imported_name = item.get("imported_name") or ""
            alias = item.get("alias")
            local_name = alias or imported_name

            import_records.append(
                {
                    "id": (
                        f"{file_id}::import::{item.get('line')}::"
                        f"{item.get('statement', '')}"
                    ),
                    "module": item.get("module") or "",
                    "imported_name": imported_name,
                    "local_name": local_name,
                    "alias": alias,
                    "relative_level": item.get("relative_level", 0),
                    "line": item.get("line"),
                    "statement": item.get("statement", ""),
                }
            )

        if import_records:
            self.client.execute_query(
                """
                MATCH (f:File {id: $file_id})
                UNWIND $imports AS item

                MERGE (imp:Import {id: item.id})

                SET imp.module = item.module,
                    imp.imported_name = item.imported_name,
                    imp.local_name = item.local_name,
                    imp.relative_level = item.relative_level,
                    imp.line = item.line,
                    imp.statement = item.statement,
                    imp.repository_id = $repository_id

                FOREACH (_ IN CASE
                    WHEN item.alias IS NOT NULL THEN [1]
                    ELSE []
                END |
                    SET imp.alias = item.alias
                )

                MERGE (f)-[:DECLARES_IMPORT]->(imp)
                """,
                {
                    "file_id": file_id,
                    "repository_id": repository_id,
                    "imports": import_records,
                },
            )

        # -----------------------------------------------------
        # STORE INHERITANCE DECLARATIONS
        # -----------------------------------------------------

        inheritance_records = []

        for item in inheritance:
            class_id = class_ids.get(item.get("class"))

            if not class_id:
                continue

            line = item.get("line")
            base_name = item.get("inherits_from")

            if not base_name:
                continue

            inheritance_records.append(
                {
                    "id": f"{class_id}::inheritance::{base_name}::{line}",
                    "class_id": class_id,
                    "base_name": base_name,
                    "line": line,
                }
            )

        if inheritance_records:
            self.client.execute_query(
                """
                UNWIND $items AS item
                MATCH (child:Class {id: item.class_id})

                MERGE (decl:InheritanceDeclaration {id: item.id})

                SET decl.base_name = item.base_name,
                    decl.line = item.line,
                    decl.repository_id = $repository_id

                MERGE (child)-[:DECLARES_INHERITANCE]->(decl)
                """,
                {
                    "items": inheritance_records,
                    "repository_id": repository_id,
                },
            )

        # -----------------------------------------------------
        # STORE EVERY CALL DECLARATION
        # -----------------------------------------------------

        call_records = []

        for index, call in enumerate(calls):
            caller_name = call.get("caller") or "module"
            callee_name = call.get("callee")

            if not callee_name:
                continue

            caller_id = function_ids.get(caller_name)

            # Resolve a same-file callee when unambiguous.
            candidates = []

            if callee_name in function_ids:
                candidates = [function_ids[callee_name]]
            else:
                candidates = [
                    item["id"]
                    for item in function_records
                    if item["name"] == callee_name
                ]

            callee_id = candidates[0] if len(candidates) == 1 else None

            call_records.append(
                {
                    "id": f"{file_id}::call::{index}",
                    "caller_id": caller_id,
                    "caller_name": caller_name,
                    "callee_id": callee_id,
                    "callee_name": callee_name,
                    "line": call.get("line"),
                }
            )

        if call_records:
            self.client.execute_query(
                """
                MATCH (f:File {id: $file_id})
                UNWIND $calls AS item

                MERGE (decl:CallDeclaration {id: item.id})

                SET decl.caller_name = item.caller_name,
                    decl.callee_name = item.callee_name,
                    decl.line = item.line,
                    decl.repository_id = $repository_id

                FOREACH (_ IN CASE
                    WHEN item.caller_id IS NOT NULL THEN [1]
                    ELSE []
                END |
                    SET decl.caller_id = item.caller_id
                )

                FOREACH (_ IN CASE
                    WHEN item.callee_id IS NOT NULL THEN [1]
                    ELSE []
                END |
                    SET decl.callee_id = item.callee_id
                )

                MERGE (f)-[:DECLARES_CALL]->(decl)
                """,
                {
                    "file_id": file_id,
                    "repository_id": repository_id,
                    "calls": call_records,
                },
            )

            # Create same-file CALLS relationships when both ends
            # have been resolved.
            same_file_calls = [
                item for item in call_records if item["caller_id"] and item["callee_id"]
            ]

            if same_file_calls:
                self.client.execute_query(
                    """
                    UNWIND $calls AS item

                    MATCH (caller:Function {id: item.caller_id})
                    MATCH (callee:Function {id: item.callee_id})

                    MERGE (caller)-[rel:CALLS {
                        declaration_id: item.id
                    }]->(callee)

                    SET rel.line = item.line
                    """,
                    {"calls": same_file_calls},
                )

        return {
            "classes_created_or_updated": len(class_records),
            "functions_created_or_updated": len(function_records),
            "calls_resolved": sum(
                1 for item in call_records if item["caller_id"] and item["callee_id"]
            ),
            "call_declarations_stored": len(call_records),
            "imports_stored": len(import_records),
            "inheritance_declarations_stored": len(inheritance_records),
        }

    # ---------------------------------------------------------
    # REPOSITORY-WIDE RELATIONSHIP RESOLUTION
    # ---------------------------------------------------------

    def resolve_repository_relationships(
        self,
        owner: str,
        repo: str,
        branch: str,
    ) -> dict[str, int]:
        """Resolve unambiguous imports, inheritance and function calls."""

        repository_id = self._repository_id(owner, repo, branch)

        # Resolve imports only when exactly one repository file matches.
        import_result = self.client.execute_query(
            """
            MATCH (source:File)-[:DECLARES_IMPORT]->(imp:Import)
            WHERE source.repository_id = $repository_id
              AND imp.repository_id = $repository_id
              AND coalesce(imp.relative_level, 0) = 0
              AND coalesce(imp.module, '') <> ''

            MATCH (target:File)
            WHERE target.repository_id = $repository_id
              AND (
                target.path = replace(imp.module, '.', '/') + '.py'
                OR target.path =
                    replace(imp.module, '.', '/') + '/__init__.py'
              )

            WITH source, imp, collect(DISTINCT target) AS candidates
            WHERE size(candidates) = 1
            WITH source, imp, candidates[0] AS target

            MERGE (source)-[rel:IMPORTS {
                line: imp.line,
                imported_name: coalesce(imp.imported_name, '')
            }]->(target)

            RETURN count(rel) AS resolved
            """,
            {"repository_id": repository_id},
        )

        imports_resolved = int(import_result[0]["resolved"]) if import_result else 0

        # Resolve inheritance only when the parent class name is unique.
        inheritance_result = self.client.execute_query(
            """
            MATCH (child:Class)-[:DECLARES_INHERITANCE]->
                  (decl:InheritanceDeclaration)

            WHERE child.repository_id = $repository_id
              AND decl.repository_id = $repository_id

            MATCH (parent:Class)
            WHERE parent.repository_id = $repository_id
              AND parent.name = decl.base_name
              AND parent.id <> child.id

            WITH child, collect(DISTINCT parent) AS candidates
            WHERE size(candidates) = 1
            WITH child, candidates[0] AS parent

            MERGE (child)-[rel:INHERITS]->(parent)

            RETURN count(rel) AS resolved
            """,
            {"repository_id": repository_id},
        )

        inheritance_resolved = (
            int(inheritance_result[0]["resolved"]) if inheritance_result else 0
        )

        # Resolve cross-file calls through imported function names.
        # local_name is always stored as a string, avoiding nullable
        # alias-property lookups.
        cross_call_result = self.client.execute_query(
            """
            MATCH (source:File)-[:DECLARES_CALL]->
                  (decl:CallDeclaration)

            MATCH (source)-[:DECLARES_IMPORT]->(imp:Import)
            MATCH (source)-[:IMPORTS]->(target:File)
            MATCH (target)-[:DEFINES]->(callee:Function)

            MATCH (caller:Function {id: decl.caller_id})

            WHERE source.repository_id = $repository_id
              AND decl.repository_id = $repository_id
              AND target.repository_id = $repository_id
              AND coalesce(imp.relative_level, 0) = 0
              AND imp.imported_name <> ''
              AND decl.callee_name = imp.local_name
              AND callee.name = imp.imported_name
              AND callee.kind = 'function'

            WITH
                decl,
                caller,
                collect(DISTINCT callee) AS candidates

            WHERE size(candidates) = 1

            WITH decl, caller, candidates[0] AS callee

            MERGE (caller)-[rel:CALLS {
                declaration_id: decl.id
            }]->(callee)

            SET rel.line = decl.line

            RETURN count(DISTINCT decl) AS resolved
            """,
            {"repository_id": repository_id},
        )

        cross_file_calls_resolved = (
            int(cross_call_result[0]["resolved"]) if cross_call_result else 0
        )

        # Count all declarations with a known caller.
        total_result = self.client.execute_query(
            """
            MATCH (f:File)-[:DECLARES_CALL]->(decl:CallDeclaration)
            WHERE f.repository_id = $repository_id
              AND decl.repository_id = $repository_id
              AND decl.caller_id IS NOT NULL

            RETURN count(DISTINCT decl) AS total
            """,
            {"repository_id": repository_id},
        )

        total_resolvable_calls = int(total_result[0]["total"]) if total_result else 0

        # Count declarations that now have a corresponding CALLS edge.
        resolved_result = self.client.execute_query(
            """
            MATCH (f:File)-[:DECLARES_CALL]->(decl:CallDeclaration)
            WHERE f.repository_id = $repository_id
              AND decl.repository_id = $repository_id
              AND decl.caller_id IS NOT NULL

            MATCH (caller:Function {id: decl.caller_id})
                  -[rel:CALLS]->(:Function)

            WHERE rel.declaration_id = decl.id

            RETURN count(DISTINCT decl) AS total
            """,
            {"repository_id": repository_id},
        )

        total_resolved_calls = (
            int(resolved_result[0]["total"]) if resolved_result else 0
        )

        unresolved_calls = max(
            0,
            total_resolvable_calls - total_resolved_calls,
        )

        return {
            "imports_resolved": imports_resolved,
            "inheritance_resolved": inheritance_resolved,
            "cross_file_calls_resolved": cross_file_calls_resolved,
            "unresolved_calls": unresolved_calls,
        }

    # ---------------------------------------------------------
    # GET REPOSITORY GRAPH
    # ---------------------------------------------------------

    def get_repository_graph(
        self,
        owner: str,
        repo: str,
        branch: str,
    ) -> list[dict]:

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

    # ---------------------------------------------------------
    # REPOSITORY GRAPH COUNTS
    # ---------------------------------------------------------

    def get_graph_counts(
        self,
        owner: str | None = None,
        repo: str | None = None,
        branch: str | None = None,
    ) -> dict[str, int]:
        """Return graph counts, optionally scoped to one repository."""

        if any((owner, repo, branch)) and not all((owner, repo, branch)):
            raise ValueError(
                "owner, repo, and branch must either all be provided or all be omitted"
            )

        if owner and repo and branch:
            repository_id = self._repository_id(owner, repo, branch)

            node_queries = [
                """
                MATCH (r:Repository {id: $repository_id})
                OPTIONAL MATCH (r)-[:CONTAINS]->(f:File)
                RETURN count(DISTINCT r) + count(DISTINCT f) AS total
                """,
                """
                MATCH (c:Class)
                WHERE c.repository_id = $repository_id
                RETURN count(DISTINCT c) AS total
                """,
                """
                MATCH (fn:Function)
                WHERE fn.repository_id = $repository_id
                RETURN count(DISTINCT fn) AS total
                """,
                """
                MATCH (imp:Import)
                WHERE imp.repository_id = $repository_id
                RETURN count(DISTINCT imp) AS total
                """,
                """
                MATCH (decl:InheritanceDeclaration)
                WHERE decl.repository_id = $repository_id
                RETURN count(DISTINCT decl) AS total
                """,
                """
                MATCH (decl:CallDeclaration)
                WHERE decl.repository_id = $repository_id
                RETURN count(DISTINCT decl) AS total
                """,
            ]

            relationship_queries = [
                """
                MATCH (r:Repository {id: $repository_id})
                      -[rel:CONTAINS]->(:File)
                RETURN count(rel) AS total
                """,
                """
                MATCH (f:File)-[rel:DEFINES]->(:Class)
                WHERE f.repository_id = $repository_id
                RETURN count(rel) AS total
                """,
                """
                MATCH (f:File)-[rel:DEFINES]->(:Function)
                WHERE f.repository_id = $repository_id
                RETURN count(rel) AS total
                """,
                """
                MATCH (:Class)-[rel:DEFINES]->(fn:Function)
                WHERE fn.repository_id = $repository_id
                RETURN count(rel) AS total
                """,
                """
                MATCH (f:File)-[rel:DECLARES_IMPORT]->(:Import)
                WHERE f.repository_id = $repository_id
                RETURN count(rel) AS total
                """,
                """
                MATCH (:Class)-[rel:DECLARES_INHERITANCE]->
                      (decl:InheritanceDeclaration)
                WHERE decl.repository_id = $repository_id
                RETURN count(rel) AS total
                """,
                """
                MATCH (source:File)-[rel:IMPORTS]->(target:File)
                WHERE source.repository_id = $repository_id
                  AND target.repository_id = $repository_id
                RETURN count(rel) AS total
                """,
                """
                MATCH (caller:Function)-[rel:CALLS]->(callee:Function)
                WHERE caller.repository_id = $repository_id
                  AND callee.repository_id = $repository_id
                RETURN count(rel) AS total
                """,
                """
                MATCH (child:Class)-[rel:INHERITS]->(parent:Class)
                WHERE child.repository_id = $repository_id
                  AND parent.repository_id = $repository_id
                RETURN count(rel) AS total
                """,
                """
                MATCH (f:File)-[rel:DECLARES_CALL]->
                      (decl:CallDeclaration)
                WHERE f.repository_id = $repository_id
                  AND decl.repository_id = $repository_id
                RETURN count(rel) AS total
                """,
            ]

            def sum_query_counts(queries: list[str]) -> int:
                total = 0

                for query in queries:
                    rows = self.client.execute_query(
                        query,
                        {"repository_id": repository_id},
                    )

                    if rows:
                        total += int(rows[0].get("total", 0) or 0)

                return total

            return {
                "nodes": sum_query_counts(node_queries),
                "relationships": sum_query_counts(relationship_queries),
            }

        # Database-wide counts, including isolated nodes.
        result = self.client.execute_query(
            """
            MATCH (n)
            WITH count(n) AS node_count

            OPTIONAL MATCH ()-[r]->()

            RETURN
                node_count,
                count(r) AS relationship_count
            """
        )

        if not result:
            return {
                "nodes": 0,
                "relationships": 0,
            }

        return {
            "nodes": int(result[0]["node_count"]),
            "relationships": int(result[0]["relationship_count"]),
        }


graph_store = GraphStore()
