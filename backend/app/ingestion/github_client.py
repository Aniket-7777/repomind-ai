import base64
from urllib.parse import quote

import httpx
from fastapi import HTTPException

from app.core.config import settings


class GitHubClient:
    def __init__(self):

        self.base_url = settings.GITHUB_API_URL

        self.headers = {
            "Accept": "application/vnd.github+json",
            "X-GitHub-Api-Version": "2022-11-28",
            "User-Agent": "RepoMind-AI",
        }

        if settings.GITHUB_TOKEN:
            self.headers["Authorization"] = f"Bearer {settings.GITHUB_TOKEN}"

    async def request(self, endpoint, params=None):

        url = f"{self.base_url}{endpoint}"

        try:
            async with httpx.AsyncClient(timeout=30) as client:
                response = await client.get(url, headers=self.headers, params=params)

            if response.status_code == 404:
                raise HTTPException(
                    status_code=404, detail="GitHub repository or resource not found"
                )

            if response.status_code == 403:
                remaining = response.headers.get("X-RateLimit-Remaining")

                if remaining == "0":
                    raise HTTPException(
                        status_code=429, detail="GitHub API rate limit exceeded"
                    )

                raise HTTPException(status_code=403, detail="GitHub access forbidden")

            if response.status_code >= 500:
                raise HTTPException(
                    status_code=502, detail="GitHub service temporarily unavailable"
                )

            response.raise_for_status()

            return response.json()

        except HTTPException:
            raise

        except httpx.TimeoutException:
            raise HTTPException(status_code=504, detail="GitHub request timed out")

        except httpx.HTTPError:
            raise HTTPException(
                status_code=502, detail="Could not communicate with GitHub"
            )

    async def get_repository(self, owner: str, repo: str):

        return await self.request(f"/repos/{owner}/{repo}")

    async def get_repository_tree(self, owner: str, repo: str, branch: str):

        encoded_branch = quote(branch, safe="")

        return await self.request(
            f"/repos/{owner}/{repo}/git/trees/{encoded_branch}",
            params={"recursive": "1"},
        )

    async def get_file(self, owner: str, repo: str, path: str, branch: str):

        encoded_path = quote(path, safe="/")

        encoded_branch = quote(  # noqa: F841
            branch, safe=""
        )

        return await self.request(
            f"/repos/{owner}/{repo}/contents/{encoded_path}", params={"ref": branch}
        )

    @staticmethod
    def decode_file_content(file_data):

        if file_data.get("encoding") != "base64":
            raise HTTPException(
                status_code=415, detail="Unsupported GitHub file encoding"
            )

        content = file_data.get("content", "")

        try:
            decoded = base64.b64decode(content)

            return decoded.decode("utf-8")

        except (ValueError, UnicodeDecodeError):
            raise HTTPException(status_code=415, detail="File is not valid UTF-8 text")
