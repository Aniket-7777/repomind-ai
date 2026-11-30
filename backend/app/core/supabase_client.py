import httpx

from app.core.config import settings


async def check_supabase_connection():

    if not settings.SUPABASE_URL:
        return {"connected": False, "message": "Supabase URL missing"}

    if not settings.SUPABASE_ANON_KEY:
        return {"connected": False, "message": "Supabase key missing"}

    url = settings.SUPABASE_URL.rstrip("/") + "/auth/v1/settings"

    headers = {"apikey": settings.SUPABASE_ANON_KEY}

    try:
        async with httpx.AsyncClient(timeout=10) as client:
            response = await client.get(url, headers=headers)

            response.raise_for_status()

            return {"connected": True, "message": "Supabase API reachable"}

    except httpx.HTTPStatusError as exc:
        return {
            "connected": False,
            "message": (f"Supabase returned HTTP {exc.response.status_code}"),
        }

    except Exception as exc:  # noqa: BLE001
        return {"connected": False, "message": str(exc)}
