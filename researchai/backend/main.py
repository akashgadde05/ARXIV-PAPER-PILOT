import time
import uuid
import logging
from contextlib import asynccontextmanager
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from database import init_db
from config import settings
from routers import (
    projects, literature, autonomous, papers, gaps, problems, draft, tutor, publish,
    history, llm_status
)

# Configure structured logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] [%(name)s] %(message)s"
)
logger = logging.getLogger("researchai.api")

def parse_cors_origins(configured_origins: str) -> list[str]:
    origins = [origin.strip() for origin in configured_origins.split(",") if origin.strip()]
    if not origins or "*" in origins:
        raise ValueError("CORS_ALLOWED_ORIGINS must contain explicit frontend origins.")
    return origins

@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info("Initializing ResearchAI database tables...")
    init_db()
    logger.info("Database initialized successfully.")
    yield

app = FastAPI(
    title="ResearchAI — Autonomous Research Scientist (ARS)",
    description="Agentic framework for literature discovery, evidence synthesis, experiment execution, and reproducible research.",
    version="2.0.0",
    lifespan=lifespan
)

# CORS configuration
app.add_middleware(
    CORSMiddleware,
    allow_origins=parse_cors_origins(settings.CORS_ALLOWED_ORIGINS),
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Request tracing and latency middleware
@app.middleware("http")
async def trace_and_log_requests(request: Request, call_next):
    request_id = request.headers.get("X-Request-Id", str(uuid.uuid4()))
    t0 = time.perf_counter()
    logger.info(f"[{request_id}] START {request.method} {request.url.path}")
    
    try:
        response = await call_next(request)
        duration_ms = (time.perf_counter() - t0) * 1000.0
        response.headers["X-Request-Id"] = request_id
        response.headers["X-Response-Time-Ms"] = f"{duration_ms:.2f}"
        logger.info(f"[{request_id}] FINISH {request.method} {request.url.path} -> {response.status_code} in {duration_ms:.2f}ms")
        return response
    except Exception as exc:
        duration_ms = (time.perf_counter() - t0) * 1000.0
        logger.error(f"[{request_id}] ERROR {request.method} {request.url.path} after {duration_ms:.2f}ms: {exc}")
        raise

app.include_router(projects.router,   prefix="/projects",   tags=["Projects"])
app.include_router(literature.router, prefix="/literature", tags=["Literature"])
app.include_router(autonomous.router, prefix="/autonomous", tags=["Autonomous"])

# Legacy / Pipeline Routers (Preserved & Enhanced)
app.include_router(papers.router,   prefix="/papers",   tags=["Papers"])
app.include_router(gaps.router,     prefix="/gaps",     tags=["Gaps"])
app.include_router(problems.router, prefix="/problems", tags=["Problems"])
app.include_router(draft.router,    prefix="/draft",    tags=["Draft"])
app.include_router(tutor.router,    prefix="/tutor",    tags=["Tutor"])
app.include_router(publish.router,  prefix="/publish",  tags=["Publish"])
app.include_router(history.router,  prefix="/history",  tags=["History"])
app.include_router(llm_status.router, prefix="/llm", tags=["LLM"])

@app.get("/")
def root():
    return {
        "status": "ok",
        "service": "ResearchAI — Autonomous Research Scientist",
        "version": "2.0.0",
        "agentic": True
    }
