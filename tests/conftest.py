"""Pytest configuration and fixtures."""

import asyncio
from pathlib import Path
from typing import AsyncGenerator

import pytest
from fastapi.testclient import TestClient


@pytest.fixture(scope="session")
def event_loop():
    """Create event loop for async tests."""
    loop = asyncio.get_event_loop_policy().new_event_loop()
    yield loop
    loop.close()


@pytest.fixture
def test_data_dir() -> Path:
    """Get test data directory."""
    return Path(__file__).parent / "sample_docs"


@pytest.fixture
def sample_pdf(test_data_dir: Path) -> Path:
    """Get sample PDF path."""
    return test_data_dir / "sample.pdf"


@pytest.fixture
def sample_text() -> str:
    """Get sample text for testing."""
    return """
    This is a sample document for testing the RAG system.
    It contains multiple paragraphs to test chunking.
    
    The system should be able to process this text,
    chunk it appropriately, generate embeddings,
    and store it in the vector database.
    
    This allows for testing the end-to-end pipeline.
    """


@pytest.fixture
async def app():
    """Get FastAPI app instance."""
    from src.main import app

    return app


@pytest.fixture
async def client(app) -> AsyncGenerator:
    """Get test client."""
    from fastapi.testclient import TestClient

    with TestClient(app) as test_client:
        yield test_client

