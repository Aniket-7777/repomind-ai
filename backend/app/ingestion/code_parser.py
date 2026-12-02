import tree_sitter
import tree_sitter_python as tspython


class PythonCodeParser:
    """Extract structural information from Python source code."""

    def __init__(self):
        language = tree_sitter.Language(tspython.language())
        self.parser = tree_sitter.Parser(language)

    @staticmethod
    def get_node_text(node, source_code: bytes) -> str:
        """Return the source text represented by a syntax node."""
        return source_code[node.start_byte : node.end_byte].decode(
            "utf-8", errors="replace"
        )

    def parse(self, source_code: str) -> dict:
        """Parse Python source and extract code structures."""

        source_bytes = source_code.encode("utf-8")
        tree = self.parser.parse(source_bytes)
        root = tree.root_node

        result = {
            "language": "python",
            "has_errors": root.has_error,
            "functions": [],
            "classes": [],
            "imports": [],
            "calls": [],
        }

        def visit(node, class_context=None):
            if class_context is None:
                class_context = []

            node_type = node.type

            # Extract class definitions
            if node_type == "class_definition":
                name_node = node.child_by_field_name("name")
                class_name = (
                    self.get_node_text(name_node, source_bytes)
                    if name_node
                    else "unknown"
                )

                result["classes"].append(
                    {
                        "name": class_name,
                        "start_line": node.start_point.row + 1,
                        "end_line": node.end_point.row + 1,
                    }
                )

                class_context = class_context + [class_name]

            # Extract functions and methods
            elif node_type == "function_definition":
                name_node = node.child_by_field_name("name")
                parameters_node = node.child_by_field_name("parameters")

                function_name = (
                    self.get_node_text(name_node, source_bytes)
                    if name_node
                    else "unknown"
                )

                parameters = (
                    self.get_node_text(parameters_node, source_bytes)
                    if parameters_node
                    else "()"
                )

                qualified_name = ".".join(class_context + [function_name])

                result["functions"].append(
                    {
                        "name": function_name,
                        "qualified_name": qualified_name,
                        "kind": "method" if class_context else "function",
                        "class_name": class_context[-1] if class_context else None,
                        "parameters": parameters,
                        "start_line": node.start_point.row + 1,
                        "end_line": node.end_point.row + 1,
                    }
                )

            # Extract import statements
            elif node_type in ("import_statement", "import_from_statement"):
                result["imports"].append(
                    {
                        "statement": self.get_node_text(node, source_bytes),
                        "start_line": node.start_point.row + 1,
                        "end_line": node.end_point.row + 1,
                    }
                )

            # Extract function and method calls
            elif node_type == "call":
                function_node = node.child_by_field_name("function")

                if function_node:
                    result["calls"].append(
                        {
                            "name": self.get_node_text(function_node, source_bytes),
                            "line": node.start_point.row + 1,
                        }
                    )

            # Visit child nodes
            for child in node.children:
                visit(child, class_context)

        visit(root)

        return result


# Convenient reusable parser instance
python_parser = PythonCodeParser()
