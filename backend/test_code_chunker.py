from app.ingestion.code_chunker import CodeChunker

sample_code = """
import os

DATABASE_URL = "localhost"

class Animal:
    def speak(self):
        print("Animal speaks")

class Dog(Animal):
    def bark(self):
        self.speak()
        print("Woof")

def calculate(a, b):
    return a + b

def main():
    result = calculate(10, 20)
    dog = Dog()
    dog.bark()
"""


def main():
    chunker = CodeChunker(max_chars=6000)

    chunks = chunker.chunk_source(
        source_code=sample_code,
        file_path="src/example.py",
        repository_owner="demo",
        repository_name="repomind-test",
        branch="main",
        language="python",
    )

    print("\nCODE CHUNKING TEST")
    print("==================")

    print("Total chunks:", len(chunks))

    for chunk in chunks:
        print("\n------------------")
        print("Chunk index:", chunk["chunk_index"])
        print("Type:", chunk["chunk_type"])
        print("Name:", chunk["name"])
        print("File:", chunk["file_path"])
        print("Lines:", chunk["start_line"], "-", chunk["end_line"])
        print("Repository:", chunk["repository_name"])
        print("Content:")
        print(chunk["content"])
        print("Qualified name:", chunk["qualified_name"])

        print("Class name:", chunk["class_name"])
        print("Imports:", chunk["imports"])


if __name__ == "__main__":
    main()
