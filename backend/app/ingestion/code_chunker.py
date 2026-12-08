from typing import Any

from app.ingestion.code_parser import python_parser


class CodeChunker:
    """Create source-aware Python code chunks."""

    def __init__(self, max_chars: int = 6000):
        self.parser = python_parser
        self.max_chars = max_chars

    def _split_large_chunk(
        self, content: str, start_line: int, metadata: dict[str, Any]
    ) -> list[dict[str, Any]]:

        lines = content.splitlines()

        if not lines:
            return []

        chunks = []
        current_lines = []
        current_length = 0
        chunk_start = start_line

        for index, line in enumerate(lines):
            if current_lines and current_length + len(line) + 1 > self.max_chars:
                chunks.append(
                    {
                        **metadata,
                        "content": "\n".join(current_lines),
                        "start_line": chunk_start,
                        "end_line": chunk_start + len(current_lines) - 1,
                    }
                )

                chunk_start = start_line + index
                current_lines = []
                current_length = 0

            current_lines.append(line)
            current_length += len(line) + 1

        if current_lines:
            chunks.append(
                {
                    **metadata,
                    "content": "\n".join(current_lines),
                    "start_line": chunk_start,
                    "end_line": chunk_start + len(current_lines) - 1,
                }
            )

        return chunks

    def chunk_source(
        self,
        source_code: str,
        file_path: str,
        repository_owner: str,
        repository_name: str,
        branch: str = "main",
        language: str = "python",
    ) -> list[dict[str, Any]]:

        if not source_code or not source_code.strip():
            return []

        if language.lower() != "python":
            raise ValueError(f"Unsupported language: {language}")

        source_bytes = source_code.encode("utf-8")
        tree = self.parser.parser.parse(source_bytes)
        root = tree.root_node

        parsed = self.parser.parse(source_code)

        imports = [item["statement"] for item in parsed["imports"]]

        chunks = []
        definitions = []
        chunk_index = 0

        def collect(node, class_name=None):
            current_class = class_name

            if node.type == "class_definition":
                name_node = node.child_by_field_name("name")
                current_class = (
                    self.parser.get_node_text(name_node, source_bytes)
                    if name_node
                    else "unknown"
                )

            if node.type == "function_definition":
                definitions.append((node, current_class))

            for child in node.children:
                collect(child, current_class)

        collect(root)

        definition_ranges = []

        for node, class_name in definitions:
            content = self.parser.get_node_text(node, source_bytes)

            start_line = node.start_point.row + 1
            end_line = node.end_point.row + 1

            name_node = node.child_by_field_name("name")
            name = (
                self.parser.get_node_text(name_node, source_bytes)
                if name_node
                else "unknown"
            )

            qualified_name = f"{class_name}.{name}" if class_name else name

            metadata = {
                "repository_owner": repository_owner,
                "repository_name": repository_name,
                "branch": branch,
                "file_path": file_path,
                "language": language,
                "chunk_type": "method" if class_name else "function",
                "name": name,
                "qualified_name": qualified_name,
                "class_name": class_name,
                "imports": imports,
                "has_syntax_errors": parsed["has_errors"],
            }

            split_chunks = self._split_large_chunk(content, start_line, metadata)

            for chunk in split_chunks:
                chunk["chunk_index"] = chunk_index
                chunk_index += 1
                chunks.append(chunk)

            definition_ranges.append((start_line, end_line))

        # Preserve top-level module code outside definitions.
        root_children = root.named_children

        for node in root_children:
            if node.type in ("function_definition", "class_definition"):
                continue

            content = self.parser.get_node_text(node, source_bytes)

            metadata = {
                "repository_owner": repository_owner,
                "repository_name": repository_name,
                "branch": branch,
                "file_path": file_path,
                "language": language,
                "chunk_type": "module",
                "name": "module",
                "qualified_name": "module",
                "class_name": None,
                "imports": imports,
                "has_syntax_errors": parsed["has_errors"],
            }

            split_chunks = self._split_large_chunk(
                content, node.start_point.row + 1, metadata
            )

            for chunk in split_chunks:
                chunk["chunk_index"] = chunk_index
                chunk_index += 1
                chunks.append(chunk)

        return chunks


code_chunker = CodeChunker()
