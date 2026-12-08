from app.ingestion.embedding_service import EmbeddingService
from app.ingestion.vector_store import VectorStore


def main():
    print("Initializing embedding service...")
    embedding_service = EmbeddingService()

    print("Initializing Supabase vector store...")
    store = VectorStore()

    sample_text = """
    def calculate_total(price, quantity):
        return price * quantity
    """

    print("Generating embedding...")
    embedding = embedding_service.generate_embedding(sample_text)

    test_chunk = {
        "repository_owner": "repomind-test",
        "repository_name": "vector-store-test",
        "branch": "main",
        "file_path": "src/calculator.py",
        "chunk_index": 0,
        "content": sample_text,
        "start_line": 1,
        "end_line": 3,
        "language": "python",
        "chunk_type": "function",
        "name": "calculate_total",
        "qualified_name": "calculate_total",
        "embedding": embedding,
    }

    print("Inserting test chunk...")
    saved_count = store.upsert_chunks([test_chunk])

    print("Chunks inserted or updated:", saved_count)

    print("Searching for similar code...")
    query = "How is the total price calculated?"
    query_embedding = embedding_service.generate_embedding(query)

    results = store.search_similar_chunks(
        query_embedding=query_embedding,
        top_k=5,
        repository_owner="repomind-test",
        repository_name="vector-store-test",
    )

    print("Search results:", len(results))

    for index, result in enumerate(results, start=1):
        print(f"\nResult {index}")
        print("File:", result["file_path"])
        print("Lines:", result["start_line"], "-", result["end_line"])
        print("Similarity:", round(result["similarity"], 4))
        print("Content:", result["content"])


if __name__ == "__main__":
    main()
