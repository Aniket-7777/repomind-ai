from app.ingestion.embedding_service import EmbeddingService


def main():
    service = EmbeddingService()

    code_samples = [
        """
        def connect_database():
            return database.connect()
        """,
        """
        def calculate_total(price, quantity):
            return price * quantity
        """,
        """
        def authenticate_user(username, password):
            return verify_credentials(username, password)
        """,
    ]

    embeddings = service.generate_embeddings(code_samples)

    print("\nEmbedding service test successful!")
    print("Number of embeddings:", len(embeddings))
    print("Dimensions:", service.get_dimensions())

    for index, embedding in enumerate(embeddings):
        print(f"Code chunk {index + 1}: {len(embedding)} dimensions")

    similarity = service.model.similarity(embeddings, embeddings)

    print("\nSimilarity matrix:")
    print(similarity)


if __name__ == "__main__":
    main()
