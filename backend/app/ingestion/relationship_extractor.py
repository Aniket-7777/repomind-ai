from typing import Any

from app.ingestion.code_parser import python_parser


class CodeRelationshipExtractor:
    """Extract structured function calls, imports and inheritance."""

    def extract(self, source_code: str) -> dict[str, list[dict[str, Any]]]:
        source_bytes = source_code.encode("utf-8")
        tree = python_parser.parser.parse(source_bytes)
        root = tree.root_node

        relationships: dict[str, list[dict[str, Any]]] = {
            "calls": [],
            "class_relationships": [],
            "imports": [],
        }

        def get_text(node) -> str:
            return source_bytes[node.start_byte : node.end_byte].decode(
                "utf-8", errors="replace"
            )

        def add_import(node) -> None:
            """Extract normalized import information."""

            line = node.start_point.row + 1

            if node.type == "import_statement":
                for child in node.named_children:
                    if child.type != "aliased_import":
                        module = get_text(child)
                        relationships["imports"].append(
                            {
                                "module": module,
                                "imported_name": None,
                                "alias": None,
                                "relative_level": 0,
                                "statement": get_text(node),
                                "line": line,
                                "relationship": "IMPORTS",
                            }
                        )
                    else:
                        name_node = child.child_by_field_name("name")
                        alias_node = child.child_by_field_name("alias")

                        relationships["imports"].append(
                            {
                                "module": get_text(name_node) if name_node else "",
                                "imported_name": None,
                                "alias": get_text(alias_node) if alias_node else None,
                                "relative_level": 0,
                                "statement": get_text(node),
                                "line": line,
                                "relationship": "IMPORTS",
                            }
                        )

            elif node.type == "import_from_statement":
                module_node = node.child_by_field_name("module_name")
                module = get_text(module_node) if module_node else ""

                relative_level = len(module) - len(module.lstrip("."))

                for child in node.named_children:
                    if child == module_node:
                        continue

                    if child.type in ("dotted_name", "identifier"):
                        relationships["imports"].append(
                            {
                                "module": module.lstrip("."),
                                "imported_name": get_text(child),
                                "alias": None,
                                "relative_level": relative_level,
                                "statement": get_text(node),
                                "line": line,
                                "relationship": "IMPORTS",
                            }
                        )

                    elif child.type == "aliased_import":
                        name_node = child.child_by_field_name("name")
                        alias_node = child.child_by_field_name("alias")

                        relationships["imports"].append(
                            {
                                "module": module.lstrip("."),
                                "imported_name": get_text(name_node)
                                if name_node
                                else "",
                                "alias": get_text(alias_node) if alias_node else None,
                                "relative_level": relative_level,
                                "statement": get_text(node),
                                "line": line,
                                "relationship": "IMPORTS",
                            }
                        )

        def visit(node, scope=None, class_name=None) -> None:
            current_scope = scope
            current_class = class_name

            if node.type == "class_definition":
                name_node = node.child_by_field_name("name")

                if name_node:
                    class_name = get_text(name_node)
                    current_class = class_name

                    superclass_node = node.child_by_field_name("superclasses")

                    if superclass_node:
                        for base in superclass_node.named_children:
                            relationships["class_relationships"].append(
                                {
                                    "class": class_name,
                                    "inherits_from": get_text(base),
                                    "line": node.start_point.row + 1,
                                    "relationship": "INHERITS",
                                }
                            )

            elif node.type == "function_definition":
                name_node = node.child_by_field_name("name")

                if name_node:
                    function_name = get_text(name_node)
                    if class_name:
                        current_scope = f"{class_name}.{function_name}"
                    elif scope:
                        current_scope = f"{scope}.{function_name}"
                    else:
                        current_scope = function_name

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

            elif node.type in (
                "import_statement",
                "import_from_statement",
            ):
                add_import(node)

            for child in node.children:
                visit(child, current_scope, current_class)

        visit(root)

        return relationships


relationship_extractor = CodeRelationshipExtractor()
