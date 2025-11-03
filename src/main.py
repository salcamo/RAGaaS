"""Main FastAPI application."""

import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from prometheus_fastapi_instrumentator import Instrumentator

from src.config import get_settings

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
)
logger = logging.getLogger(__name__)

settings = get_settings()


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application lifespan events."""
    # Startup
    logger.info(f"Starting RAGaaS in {settings.environment} mode")
    logger.info(f"LangSmith tracing: {settings.langchain_tracing_v2}")

    # Import routes here to ensure all dependencies are initialized
    from src.api.routes import health, ingest, monitoring, query

    app.include_router(health.router, tags=["health"])
    app.include_router(ingest.router, prefix="/api/v1", tags=["ingestion"])
    app.include_router(query.router, prefix="/api/v1", tags=["query"])
    app.include_router(monitoring.router, prefix="/api/v1", tags=["monitoring"])

    yield

    # Shutdown
    logger.info("Shutting down RAGaaS")


# Create FastAPI app
app = FastAPI(
    title="RAGaaS - Retrieval-Augmented Generation as a Service",
    description="Production-ready RAG system with monitoring, caching, and multi-cloud deployment",
    version="0.1.0",
    lifespan=lifespan,
)

# CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"] if not settings.is_production else [],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Prometheus metrics
if settings.environment in ["production", "staging"]:
    Instrumentator().instrument(app).expose(app)


@app.get("/")
async def root():
    """Root endpoint."""
    return {
        "name": "RAGaaS",
        "version": "0.1.0",
        "status": "running",
        "environment": settings.environment,
    }
