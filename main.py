"""
main.py
FastAPI application for the NL2SQL Clinic chatbot.

Endpoints:
  POST /chat    — ask a question in plain English, get SQL + results + chart
  GET  /health  — health check with DB connectivity and memory item count

Start server:
    uvicorn main:app --port 8000 --reload
"""

import logging
import re
import time
from typing import Any, Optional

from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

load_dotenv()

# ─── Logging ─────────────────────────────────────────────────────────────────

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)-8s | %(name)s | %(message)s",
)
logger = logging.getLogger("nl2sql")

# ─── App ─────────────────────────────────────────────────────────────────────

app = FastAPI(
    title="NL2SQL Clinic API",
    description=(
        "Natural Language to SQL powered by Groq (llama-3.3-70b-versatile) + SQLite.\n\n"
        "Ask any question about the clinic in plain English — no SQL required."
    ),
    version="1.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

# ─── Rate limiting ────────────────────────────────────────────────────────────

_RATE_WINDOW = 60
_RATE_MAX    = 20
_rate_store: dict[str, list[float]] = {}

def _check_rate_limit(ip: str) -> bool:
    now  = time.time()
    hits = [t for t in _rate_store.get(ip, []) if now - t < _RATE_WINDOW]
    if len(hits) >= _RATE_MAX:
        return False
    hits.append(now)
    _rate_store[ip] = hits
    return True

# ─── Query cache ─────────────────────────────────────────────────────────────

_cache: dict[str, tuple[float, Any]] = {}
_CACHE_TTL = 300  # 5 minutes

def _get_cache(question: str):
    entry = _cache.get(question.lower().strip())
    if entry and (time.time() - entry[0]) < _CACHE_TTL:
        logger.info("Cache hit: %s", question)
        return entry[1]
    return None

def _set_cache(question: str, response: Any):
    if not response.error:
        _cache[question.lower().strip()] = (time.time(), response)

# ─── Models ──────────────────────────────────────────────────────────────────

class ChatRequest(BaseModel):
    question: str = Field(
        ..., min_length=3, max_length=500,
        description="Plain-English question about the clinic database",
        json_schema_extra={"example": "Show me the top 5 patients by total spending"},
    )

class ChatResponse(BaseModel):
    message:    str
    sql_query:  Optional[str]  = None
    columns:    Optional[list] = None
    rows:       Optional[list] = None
    row_count:  Optional[int]  = None
    chart:      Optional[dict] = None
    chart_type: Optional[str]  = None
    error:      Optional[str]  = None
    latency_ms: Optional[int]  = None

class HealthResponse(BaseModel):
    status:             str
    database:           str
    agent_memory_items: int

# ─── Engine singleton ─────────────────────────────────────────────────────────

_engine = None

def get_engine():
    global _engine
    if _engine is None:
        from vanna_setup import NL2SQLEngine
        logger.info("Initialising NL2SQL engine…")
        _engine = NL2SQLEngine()
        logger.info("Engine ready ✓  (memory items: %d)", _engine.memory_count())
    return _engine

# ─── Endpoints ───────────────────────────────────────────────────────────────

@app.post("/chat", response_model=ChatResponse, tags=["NL2SQL"])
async def chat(body: ChatRequest, request: Request):
    """
    Ask a plain-English question about the clinic.
    Returns: generated SQL, result rows, a human summary, and an optional chart.
    """
    ip = request.client.host if request.client else "unknown"

    if not _check_rate_limit(ip):
        raise HTTPException(
            status_code=429,
            detail="Rate limit exceeded — max 20 requests per minute.",
        )

    question = body.question.strip()
    logger.info("Question from %s: %s", ip, question)

    # Serve from cache if available
    cached = _get_cache(question)
    if cached:
        return cached

    start = int(time.time() * 1000)

    try:
        engine = get_engine()
    except EnvironmentError as e:
        raise HTTPException(status_code=503, detail=str(e))

    try:
        result = await engine.ask(question)
    except Exception as e:
        logger.error("Engine error: %s", e, exc_info=True)
        return ChatResponse(
            message    = "An unexpected error occurred. Please try again.",
            error      = str(e),
            latency_ms = int(time.time() * 1000) - start,
        )

    response = ChatResponse(
        message    = result["message"],
        sql_query  = result["sql_query"],
        columns    = result["columns"],
        rows       = result["rows"],
        row_count  = result["row_count"],
        chart      = result["chart"],
        chart_type = result["chart_type"],
        error      = result.get("error"),
        latency_ms = int(time.time() * 1000) - start,
    )

    _set_cache(question, response)

    logger.info(
        "Responded in %d ms | rows=%s | sql=%s",
        response.latency_ms,
        response.row_count,
        (response.sql_query or "")[:70],
    )
    return response


@app.get("/health", response_model=HealthResponse, tags=["System"])
async def health():
    """Health check — returns DB status and memory item count."""
    import sqlite3, os

    db_path   = os.getenv("DB_PATH", "clinic.db")
    db_status = "disconnected"

    if os.path.exists(db_path):
        try:
            conn = sqlite3.connect(db_path)
            conn.execute("SELECT 1")
            conn.close()
            db_status = "connected"
        except Exception:
            db_status = "error"

    memory_items = _engine.memory_count() if _engine else 0

    return HealthResponse(
        status             = "ok",
        database           = db_status,
        agent_memory_items = memory_items,
    )


@app.get("/", tags=["System"])
async def root():
    return {
        "name":        "NL2SQL Clinic API",
        "version":     "1.0.0",
        "docs":        "/docs",
        "health":      "/health",
        "description": "Ask questions about clinic data in plain English",
    }
