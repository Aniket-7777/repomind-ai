
# RepoMind AI

### AI-Powered Codebase Intelligence Platform

RepoMind AI helps developers understand, explore, and analyze large software repositories using AI, semantic code search, Retrieval-Augmented Generation (RAG), and knowledge graphs.

The platform connects code parsing, vector search, graph-based dependency analysis, and Gemini-powered answers to make complex codebases easier to understand.

---

## Key Features

- **GitHub Repository Integration** — Inspect and ingest GitHub repositories.
- **Code Parsing** — Parse Python source code using Tree-sitter.
- **Code Structure Extraction** — Identify classes, functions, methods, imports, and function calls.
- **Semantic Code Search** — Find relevant code using vector embeddings.
- **Hybrid Search** — Combine semantic similarity and keyword-based retrieval.
- **Dependency Analysis** — Identify relationships between functions and files.
- **Knowledge Graph** — Store and explore code relationships using Neo4j.
- **GraphRAG** — Combine graph-based retrieval with vector search.
- **AI Codebase Assistant** — Ask questions about repositories using Gemini.
- **Evidence-Backed Answers** — Return source files, function names, and line references.

---

## Technology Stack

| Layer | Technologies |
|---|---|
| Frontend | React, Vite, JavaScript |
| Backend | Python, FastAPI |
| Code Parsing | Tree-sitter |
| Embeddings | Sentence Transformers |
| Embedding Model | all-MiniLM-L6-v2 |
| Vector Database | Supabase, PostgreSQL, pgvector |
| Knowledge Graph | Neo4j |
| LLM | Google Gemini |
| API Documentation | FastAPI / Swagger UI |

---

## System Architecture

```text
              GitHub Repository
                      |
                      v
             Repository Ingestion
                      |
                      v
              Tree-sitter Parser
                      |
             +--------+--------+
             |                 |
             v                 v
       Code Chunking     Relationship Extraction
             |                 |
             v                 v
       Embeddings          Neo4j Graph
             |                 |
             v                 |
       Supabase pgvector       |
             |                 |
             +--------+--------+
                      |
                      v
              Hybrid Retrieval
                      |
                      v
                 GraphRAG
                      |
                      v
                Gemini LLM
                      |
                      v
           Evidence-Backed Answers
```

---

## Development Progress

**Project Start:** 30 November 2026  
**Latest Update:** 18 December 2026

| Day | Date | Development Milestone | Status |
|---|---|---|---|
| Day 1 | 30 Nov 2026 | Project foundation and FastAPI setup | Completed |
| Day 2 | 30 Nov 2026 | GitHub repository integration | Completed |
| Day 3 | 02 Dec 2026 | Tree-sitter code parsing | Completed |
| Day 4 | 02 Dec 2026 | Code relationship extraction | Completed |
| Day 5 | Not separately recorded | Embeddings, vector store, and code chunking | Completed |
| Day 6 | 08 Dec 2026 | Repository ingestion API | Completed |
| Day 7 | 16 Dec 2026 | RAG pipeline with Gemini | Completed |
| Day 8 | 18 Dec 2026 | Neo4j graph database integration | Completed |
| Day 9 | 18 Dec 2026 | Cross-file dependency analysis | Completed |
| Day 10 | 18 Dec 2026 | GraphRAG implementation and API integration | Completed |

### Current Project Status

- Backend ingestion pipeline implemented.
- Semantic and hybrid code search implemented.
- Gemini-based RAG implemented and tested.
- Neo4j code graph implemented.
- Cross-file function relationship resolution tested.
- Graph-based context retrieval integrated.
- Chat API tested end-to-end.

**Development milestone:** Day 10 completed.

---

## Backend Setup

### 1. Clone the repository

```bash
git clone https://github.com/Aniket-7777/repomind-ai.git
cd repomind-ai
```

### 2. Create and activate virtual environment

```powershell
cd backend
python -m venv venv
.\venv\Scripts\Activate.ps1
```

### 3. Install dependencies

```powershell
pip install -r requirements.txt
```

### 4. Configure environment variables

Create a `.env` file in the backend directory and configure the required credentials:

- Supabase URL and key
- Neo4j connection URI, username, and password
- Gemini API key
- GitHub token (if required)

Never commit your `.env` file or expose API keys.

### 5. Start the backend

```powershell
uvicorn app.main:app --reload
```

### 6. Open API documentation

http://127.0.0.1:8000/docs

---

## Main API Endpoints

| Endpoint | Purpose |
|---|---|
| `GET /api/v1/health` | Backend health check |
| `GET /api/v1/health/supabase` | Supabase connectivity |
| `POST /api/v1/github/inspect` | Inspect GitHub repository |
| `GET /api/v1/github/file` | Retrieve repository file |
| `POST /api/v1/ingestion/index` | Index repository |
| `POST /api/v1/search/semantic` | Semantic code search |
| `POST /api/v1/chat/ask` | Ask questions about repository code |

---

## Upcoming Development

- Improve semantic retrieval precision.
- Improve graph relationship ranking and filtering.
- Add deeper dependency traversal.
- Develop React frontend and dashboard.
- Implement dependency impact analysis.
- Improve authentication and repository access control.
- Add testing, performance optimization, and deployment.

---

## Repository

GitHub: https://github.com/Aniket-7777/repomind-ai

---

**RepoMind AI — Understand Your Codebase, Not Just Your Code.**
