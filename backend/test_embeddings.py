from sentence_transformers import SentenceTransformer

print("Loading embedding model...")

model = SentenceTransformer("sentence-transformers/all-MiniLM-L6-v2")

texts = [
    "This function connects to a database.",
    "This method establishes a database connection.",
    "This function calculates the total price.",
]

embeddings = model.encode(texts)

print("\nEmbedding test successful!")
print("Number of sentences:", len(embeddings))
print("Embedding dimensions:", len(embeddings[0]))

similarities = model.similarity(embeddings, embeddings)

print("\nSimilarity matrix:")
print(similarities)

print("\nDevice:", model.device)
