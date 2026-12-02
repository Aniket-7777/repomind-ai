from fastapi import APIRouter, HTTPException, Query

from app.ingestion.code_parser import python_parser
from app.ingestion.filters import MAX_FILE_SIZE, is_allowed_file
from app.ingestion.github_client import GitHubClient
from app.ingestion.relationship_extractor import relationship_extractor
from app.schemas.github import RepositoryInspectRequest

router = APIRouter(prefix="/github", tags=["GitHub Integration"])

github = GitHubClient()

MAX_RETURNED_FILES = 500


@router.post("/inspect")
async def inspect_repository(request: RepositoryInspectRequest):

    # Step 1: Fetch repository metadata
    repository = await github.get_repository(request.owner, request.repo)

    # Step 2: Select requested/default branch
    branch = request.branch or repository["default_branch"]

    # Step 3: Fetch repository tree
    tree_data = await github.get_repository_tree(request.owner, request.repo, branch)

    # Step 4: Filter supported files
    files = []

    total_supported_files = 0

    for item in tree_data.get("tree", []):
        if item.get("type") != "blob":
            continue

        path = item.get("path", "")
        size = item.get("size", 0)

        if not is_allowed_file(path, size):
            continue

        total_supported_files += 1

        if len(files) >= MAX_RETURNED_FILES:
            continue

        files.append({"path": path, "size": size, "sha": item.get("sha")})

    return {
        "success": True,
        "repository": {
            "name": repository["name"],
            "full_name": repository["full_name"],
            "description": repository.get("description"),
            "url": repository["html_url"],
            "default_branch": repository["default_branch"],
            "selected_branch": branch,
            "language": repository.get("language"),
            "stars": repository["stargazers_count"],
            "visibility": repository["visibility"],
        },
        "indexing": {
            "total_supported_files": total_supported_files,
            "returned_files": len(files),
            "max_returned_files": MAX_RETURNED_FILES,
            "tree_truncated": tree_data.get("truncated", False),
            "result_limited": (total_supported_files > MAX_RETURNED_FILES),
        },
        "files": files,
    }


@router.get("/file")
async def get_repository_file(
    owner: str = Query(
        min_length=1,
        max_length=39,
        pattern=r"^[A-Za-z0-9](?:[A-Za-z0-9-]*[A-Za-z0-9])?$",
    ),
    repo: str = Query(min_length=1, max_length=100, pattern=r"^[A-Za-z0-9._-]+$"),
    path: str = Query(min_length=1, max_length=500),
    ref: str = Query(min_length=1, max_length=250),
):

    # Step 1: Validate the requested file
    if not is_allowed_file(path):
        raise HTTPException(status_code=400, detail="This file type is not supported")

    # Step 2: Retrieve file from GitHub
    file_data = await github.get_file(owner, repo, path, ref)

    if file_data.get("type") != "file":
        raise HTTPException(status_code=400, detail="Requested resource is not a file")

    # Step 3: Check file size
    file_size = file_data.get("size", 0)

    if file_size > MAX_FILE_SIZE:
        raise HTTPException(
            status_code=413, detail="File exceeds the maximum allowed size"
        )

    # Step 4: Decode file content
    content = github.decode_file_content(file_data)

    return {
        "success": True,
        "file": {
            "name": file_data["name"],
            "path": file_data["path"],
            "size": file_size,
            "content": content,
        },
    }


@router.get("/parse-file")
async def parse_github_file(
    owner: str = Query(
        min_length=1,
        max_length=39,
        pattern=r"^[A-Za-z0-9](?:[A-Za-z0-9-]*[A-Za-z0-9])?$",
    ),
    repo: str = Query(min_length=1, max_length=100, pattern=r"^[A-Za-z0-9._-]+$"),
    path: str = Query(min_length=1, max_length=500),
    ref: str = Query(min_length=1, max_length=250),
):
    # Validate file type
    if not is_allowed_file(path):
        raise HTTPException(status_code=400, detail="This file type is not supported")

    # Fetch file from GitHub
    file_data = await github.get_file(owner, repo, path, ref)

    if file_data.get("type") != "file":
        raise HTTPException(status_code=400, detail="Requested resource is not a file")

    file_size = file_data.get("size", 0)

    if file_size > MAX_FILE_SIZE:
        raise HTTPException(
            status_code=413, detail="File exceeds the maximum allowed size"
        )

    # Decode GitHub file content
    content = github.decode_file_content(file_data)

    # Parse Python source code
    parsed_data = python_parser.parse(content)

    return {
        "success": True,
        "repository": f"{owner}/{repo}",
        "branch": ref,
        "file": {
            "name": file_data["name"],
            "path": file_data["path"],
            "size": file_size,
        },
        "summary": {
            "classes": len(parsed_data["classes"]),
            "functions": len(parsed_data["functions"]),
            "imports": len(parsed_data["imports"]),
            "calls": len(parsed_data["calls"]),
            "has_errors": parsed_data["has_errors"],
        },
        "parsed_data": parsed_data,
    }


@router.get("/analyze-relationships")
async def analyze_github_relationships(
    owner: str = Query(min_length=1, max_length=39),
    repo: str = Query(min_length=1, max_length=100),
    path: str = Query(min_length=1, max_length=500),
    ref: str = Query(min_length=1, max_length=250),
):
    # This endpoint currently supports Python only
    if not path.lower().endswith(".py"):
        raise HTTPException(
            status_code=400,
            detail="Relationship analysis currently supports Python files only",
        )

    if not is_allowed_file(path):
        raise HTTPException(status_code=400, detail="This file type is not supported")

    # Retrieve source from GitHub
    file_data = await github.get_file(owner, repo, path, ref)

    if file_data.get("type") != "file":
        raise HTTPException(status_code=400, detail="Requested resource is not a file")

    if file_data.get("size", 0) > MAX_FILE_SIZE:
        raise HTTPException(
            status_code=413, detail="File exceeds the maximum allowed size"
        )

    content = github.decode_file_content(file_data)

    # Extract relationships
    result = relationship_extractor.extract(content)

    return {
        "success": True,
        "repository": f"{owner}/{repo}",
        "branch": ref,
        "file": {"name": file_data["name"], "path": file_data["path"]},
        "summary": {
            "function_calls": len(result["calls"]),
            "inheritance_relationships": len(result["class_relationships"]),
            "imports": len(result["imports"]),
        },
        "relationships": result,
    }
