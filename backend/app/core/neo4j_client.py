from functools import lru_cache
from typing import Any

from neo4j import Driver, GraphDatabase

from app.core.config import settings


class Neo4jClient:
    """Manage the Neo4j AuraDB connection for RepoMind AI."""

    def __init__(self):
        self.driver: Driver | None = None

    def connect(self) -> Driver:
        """Create and verify the Neo4j database connection."""

        if not settings.NEO4J_URI:
            raise RuntimeError("Neo4j URI is not configured.")

        if not settings.NEO4J_USERNAME:
            raise RuntimeError("Neo4j username is not configured.")

        if not settings.NEO4J_PASSWORD:
            raise RuntimeError("Neo4j password is not configured.")

        if self.driver is None:
            self.driver = GraphDatabase.driver(
                settings.NEO4J_URI,
                auth=(
                    settings.NEO4J_USERNAME,
                    settings.NEO4J_PASSWORD,
                ),
            )

        return self.driver

    def verify_connection(self) -> dict[str, Any]:
        """Verify that Neo4j AuraDB is reachable and authenticated."""

        driver = self.connect()

        try:
            driver.verify_connectivity()

            return {
                "connected": True,
                "database": settings.NEO4J_DATABASE,
                "message": "Neo4j connection successful.",
            }

        except Exception:
            self.close()
            raise

    def execute_query(
        self,
        query: str,
        parameters: dict | None = None,
    ) -> list[dict]:
        """Execute a Cypher query and return records as dictionaries."""

        if not query or not query.strip():
            raise ValueError("Cypher query cannot be empty.")

        driver = self.connect()

        records, summary, keys = driver.execute_query(
            query,
            parameters_=parameters or {},
            database_=settings.NEO4J_DATABASE,
        )

        return [record.data() for record in records]

    def close(self) -> None:
        """Close the Neo4j driver safely."""

        if self.driver is not None:
            self.driver.close()
            self.driver = None


@lru_cache(maxsize=1)
def get_neo4j_client() -> Neo4jClient:
    """Return a shared Neo4j client instance."""

    return Neo4jClient()


neo4j_client = get_neo4j_client()
