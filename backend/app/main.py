from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.v1.chat import router as chat_router
from app.api.v1.github import router as github_router
from app.api.v1.ingestion import router as ingestion_router
from app.api.v1.search import router as search_router
from app.core.config import settings
from app.core.supabase_client import check_supabase_connection

app = FastAPI(
    title=settings.APP_NAME,
    description="AI-powered Codebase Intelligence Platform",
    version="1.0.0",
)
app.include_router(github_router, prefix=settings.API_PREFIX)
app.include_router(ingestion_router, prefix=settings.API_PREFIX)
app.include_router(search_router, prefix=settings.API_PREFIX)
app.include_router(chat_router, prefix=settings.API_PREFIX)

# Allow frontend communication
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        settings.FRONTEND_URL,
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/")
async def root():
    return {
        "message": "Welcome to RepoMind AI",
        "status": "running",
        "version": "1.0.0",
    }


@app.get("/api/v1/health")
async def health_check():
    return {
        "status": "healthy",
        "application": "RepoMind AI",
        "backend": "FastAPI",
        "database_configured": bool(
            settings.SUPABASE_URL and settings.SUPABASE_ANON_KEY
        ),
    }


@app.get("/api/v1/info")
async def application_info():
    return {
        "project": "RepoMind AI",
        "description": ("AI-powered repository intelligence platform"),
        "features": [
            "Codebase understanding",
            "Semantic code search",
            "GraphRAG",
            "Dependency analysis",
        ],
    }


@app.get("/api/v1/health/supabase")
async def supabase_health():
    return await check_supabase_connection()
