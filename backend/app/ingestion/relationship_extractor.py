from app.ingestion.code_parser import python_parser


class CodeRelationshipExtractor:
    """Extract relationships between Python code structures."""

    def extract(self, source_code: str) -> dict:
        source_bytes = source_code.encode("utf-8")
        tree = python_parser.parser.parse(source_bytes)
        root = tree.root_node

        relationships = {"calls": [], "class_relationships": [], "imports": []}

        def get_text(node):
            return source_bytes[node.start_byte : node.end_byte].decode(
                "utf-8", errors="replace"
            )

        def visit(node, current_scope=None):
            if node.type == "class_definition":
                name_node = node.child_by_field_name("name")
                if name_node:
                    current_scope = get_text(name_node)

            elif node.type == "function_definition":
                name_node = node.child_by_field_name("name")
                if name_node:
                    function_name = get_text(name_node)
                    current_scope = (
                        f"{current_scope}.{function_name}"
                        if current_scope
                        else function_name
                    )

            if node.type == "call":
                function_node = node.child_by_field_name("function")

                if function_node:
                    relationships["calls"].append(
                        {
                            "caller": current_scope or "module",
                            "callee": get_text(function_node),
                            "line": node.start_point.row + 1,
                            "relationship": "CALLS",
                        }
                    )

            elif node.type == "class_definition":
                superclass_node = node.child_by_field_name("superclasses")

                if superclass_node:
                    for child in superclass_node.named_children:
                        relationships["class_relationships"].append(
                            {
                                "class": get_text(node.child_by_field_name("name")),
                                "inherits_from": get_text(child),
                                "relationship": "INHERITS",
                            }
                        )

            elif node.type in ("import_statement", "import_from_statement"):
                relationships["imports"].append(
                    {
                        "statement": get_text(node),
                        "line": node.start_point.row + 1,
                        "relationship": "IMPORTS",
                    }
                )

            for child in node.children:
                visit(child, current_scope)

        visit(root)
        return relationships


relationship_extractor = CodeRelationshipExtractor()
