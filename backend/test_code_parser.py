from app.ingestion.code_parser import python_parser

sample_code = """
import os
from pathlib import Path

class UserService:

    def get_user(self, user_id):
        return user_id

    def delete_user(self, user_id):
        print("Deleting user")
        return True


def calculate_total(a, b):
    return a + b


def main():
    service = UserService()
    service.get_user(101)
    total = calculate_total(10, 20)
    print(total)
"""

result = python_parser.parse(sample_code)

print("\n========== PARSER RESULTS ==========")

print("\nSyntax Errors:", result["has_errors"])

print("\nCLASSES:")
for item in result["classes"]:
    print(item)

print("\nFUNCTIONS AND METHODS:")
for item in result["functions"]:
    print(item)

print("\nIMPORTS:")
for item in result["imports"]:
    print(item)

print("\nFUNCTION CALLS:")
for item in result["calls"]:
    print(item)

print("\n========== TEST COMPLETE ==========")
