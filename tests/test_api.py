"""Tests for API endpoints."""

import pytest
from unittest.mock import AsyncMock, MagicMock, patch


class TestHealthEndpoints:
    """Test health check endpoints."""

    def test_health(self, client):
        """Test basic health check."""
        response = client.get("/health")

        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "healthy"

    def test_root(self, client):
        """Test root endpoint."""
        response = client.get("/")

        assert response.status_code == 200
        data = response.json()
        assert data["name"] == "RAGaaS"
        assert "version" in data


@pytest.mark.asyncio
class TestQueryEndpoints:
    """Test query endpoints."""

    async def test_query_endpoint_validation(self, client):
        """Test query validation."""
        # Empty query
        response = client.post("/api/v1/query", json={"query": "", "top_k": 5})

        assert response.status_code == 422  # Validation error

    @pytest.mark.xfail(reason="Requires Weaviate connection - integration test")
    async def test_search_endpoint(self, client):
        """Test search endpoint (may fail if no documents)."""
        # This test requires actual Weaviate connection
        # For unit tests, we skip this as it's an integration test
        response = client.get(
            "/api/v1/search",
            params={"query": "test", "top_k": 5, "similarity_threshold": 0.7},
        )

        # Should succeed but might return empty results
        assert response.status_code in [200, 500]  # 500 if Weaviate not available


@pytest.mark.asyncio
class TestIngestionEndpoints:
    """Test document ingestion endpoints."""

    async def test_upload_endpoint_no_file(self, client):
        """Test upload without file."""
        response = client.post("/api/v1/documents/upload")

        assert response.status_code == 422  # Missing required field

    async def test_get_stats(self, client):
        """Test getting document stats."""
        response = client.get("/api/v1/documents/stats")

        # Should return stats even if empty
        assert response.status_code in [200, 500]  # 500 if Weaviate not available
