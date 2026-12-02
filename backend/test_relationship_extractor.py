from app.ingestion.relationship_extractor import relationship_extractor

sample_code = """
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

result = relationship_extractor.extract(sample_code)

print("\n========== CODE RELATIONSHIPS ==========")

print("\nFUNCTION CALL RELATIONSHIPS:")
for item in result["calls"]:
    print(item)

print("\nCLASS INHERITANCE RELATIONSHIPS:")
for item in result["class_relationships"]:
    print(item)

print("\nIMPORT RELATIONSHIPS:")
for item in result["imports"]:
    print(item)

print("\n========== TEST COMPLETE ==========")
