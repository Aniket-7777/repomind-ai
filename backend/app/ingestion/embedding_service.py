from functools import lru_cache

from sentence_transformers import SentenceTransformer

from app.core.config import settings


@lru_cache(maxsize=1)
def get_embedding_model() -> SentenceTransformer:
    """
    Load the embedding model once and reuse it.
    """
    print(f"Loading embedding model: {settings.EMBEDDING_MODEL}")

    return SentenceTransformer(settings.EMBEDDING_MODEL)


class EmbeddingService:
    """
    Generate normalized embeddings for repository code.
    """

    def __init__(self):
        self.model = get_embedding_model()

    def generate_embedding(self, text: str) -> list[float]:
        """
        Generate an embedding for one text.
        """
        if not text or not text.strip():
            raise ValueError("Text cannot be empty.")

        embedding = self.model.encode(
            text, normalize_embeddings=True, convert_to_numpy=True
        )

        return embedding.tolist()

    def generate_embeddings(self, texts: list[str]) -> list[list[float]]:
        """
        Generate embeddings for multiple code chunks.
        """
        if not texts:
            return []

        if any(not text or not text.strip() for text in texts):
            raise ValueError("All texts must be non-empty.")

        embeddings = self.model.encode(
            texts,
            normalize_embeddings=True,
            convert_to_numpy=True,
            batch_size=32,
            show_progress_bar=False,
        )

        return embeddings.tolist()

    def get_dimensions(self) -> int:
        """
        Return the embedding vector dimensions.
        """
        return self.model.get_embedding_dimension()
