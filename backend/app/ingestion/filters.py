from pathlib import PurePosixPath

SUPPORTED_EXTENSIONS = {
    ".py",
    ".js",
    ".jsx",
    ".ts",
    ".tsx",
    ".java",
    ".cpp",
    ".c",
    ".h",
    ".hpp",
    ".cs",
    ".go",
    ".rs",
    ".php",
    ".rb",
    ".swift",
    ".kt",
    ".md",
    ".json",
    ".yaml",
    ".yml",
    ".toml",
}


IGNORED_DIRECTORIES = {
    ".git",
    ".venv",
    "venv",
    "node_modules",
    "__pycache__",
    "dist",
    "build",
    ".idea",
    ".vscode",
    ".next",
    "coverage",
    "vendor",
    "target",
    ".github",
}


IGNORED_FILES = {
    "package-lock.json",
    "pnpm-lock.yaml",
    "yarn.lock",
    "poetry.lock",
    "uv.lock",
    "cargo.lock",
    "composer.lock",
}


MAX_FILE_SIZE = 1_000_000


def is_allowed_file(file_path: str, file_size: int = 0) -> bool:

    path = PurePosixPath(file_path)

    filename = path.name.lower()

    # Ignore unnecessary directories
    if any(part.lower() in IGNORED_DIRECTORIES for part in path.parts):
        return False

    # Never index environment files or secrets
    if filename.startswith(".env"):
        return False

    if any(keyword in filename for keyword in ["secret", "credential", "private_key"]):
        return False

    if filename in IGNORED_FILES:
        return False

    # Ignore hidden files
    if filename.startswith("."):
        return False

    # Ignore unsupported extensions
    if path.suffix.lower() not in SUPPORTED_EXTENSIONS:
        return False

    # Ignore unusually large files
    return not file_size > MAX_FILE_SIZE
