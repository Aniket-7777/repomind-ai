import tree_sitter
import tree_sitter_python as tspython

# Load Python grammar
PY_LANGUAGE = tree_sitter.Language(tspython.language())
parser = tree_sitter.Parser(PY_LANGUAGE)

# Sample Python source code
source_code = b"""
import os
from pathlib import Path

class UserService:
    def get_user(self, user_id):
        return user_id

def calculate_total(a, b):
    return a + b
"""

# Parse source code
tree = parser.parse(source_code)

print("Tree-sitter initialized successfully!")
print("\nParsed syntax tree:")
print(tree.root_node)

print("\nRoot node type:", tree.root_node.type)
print("Root node has errors:", tree.root_node.has_error)
