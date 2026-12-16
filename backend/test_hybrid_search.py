from app.ingestion.embedding_service import EmbeddingService
from app.ingestion.vector_store import VectorStore


def main():
    query = "Where is the GET request function implemented?"

    print("Initializing embedding service...")
    embedding_service = EmbeddingService()

    print("Initializing vector store...")
    vector_store = VectorStore()

    print("\nGenerating query embedding...")
    query_embedding = embedding_service.generate_embedding(query)

    print("\nRunning hybrid search...")

    results = vector_store.search_hybrid_chunks(
        query_text=query,
        query_embedding=query_embedding,
        top_k=5,
        repository_owner="psf",
        repository_name="requests",
    )

    print(f"\nResults found: {len(results)}")

    for index, result in enumerate(results, start=1):
        print(f"\nResult {index}")
        print("File:", result["file_path"])
        print("Function:", result.get("function_name"))
        print("Chunk type:", result.get("chunk_type"))
        print("Lines:", result["start_line"], "-", result["end_line"])
        print("Vector similarity:", result["vector_similarity"])
        print("Keyword score:", result["keyword_score"])
        print("Final score:", result["final_score"])
        print("Content:")
        print(result["content"][:500])


if __name__ == "__main__":
    main()
