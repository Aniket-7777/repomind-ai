from functools import lru_cache

import httpx
from supabase import Client, create_client

from app.core.config import settings


@lru_cache(maxsize=1)
def get_supabase_admin_client() -> Client:
    """
    Return a reusable Supabase client for trusted backend operations.

    The service-role key bypasses Row Level Security, so this client
    must never be exposed to the frontend.
    """
    if not settings.SUPABASE_URL:
        raise RuntimeError("SUPABASE_URL is not configured.")

    if not settings.SUPABASE_SERVICE_ROLE_KEY:
        raise RuntimeError("SUPABASE_SERVICE_ROLE_KEY is not configured.")

    return create_client(
        settings.SUPABASE_URL,
        settings.SUPABASE_SERVICE_ROLE_KEY,
    )


async def check_supabase_connection():
    """Check whether the Supabase Auth API is reachable."""
    if not settings.SUPABASE_URL:
        return {
            "connected": False,
            "message": "Supabase URL missing",
        }

    if not settings.SUPABASE_ANON_KEY:
        return {
            "connected": False,
            "message": "Supabase key missing",
        }

    url = settings.SUPABASE_URL.rstrip("/") + "/auth/v1/settings"
    headers = {"apikey": settings.SUPABASE_ANON_KEY}

    try:
        async with httpx.AsyncClient(timeout=10) as client:
            response = await client.get(url, headers=headers)
            response.raise_for_status()

            return {
                "connected": True,
                "message": "Supabase API reachable",
            }

    except httpx.HTTPStatusError as exc:
        return {
            "connected": False,
            "message": (f"Supabase returned HTTP {exc.response.status_code}"),
        }

    except Exception as exc:  # noqa: BLE001
        return {
            "connected": False,
            "message": str(exc),
        }
