"""Tests for caching functionality."""

import pytest
from unittest.mock import AsyncMock, MagicMock, patch
import json

from src.caching.embeddings_cache import EmbeddingsCache
from src.caching.semantic_cache import SemanticCache


class TestEmbeddingsCache:
    """Test embedding cache functionality."""

    @pytest.fixture
    async def mock_redis(self):
        """Mock Redis client."""
        redis_mock = AsyncMock()
        redis_mock.get = AsyncMock(return_value=None)
        redis_mock.setex = AsyncMock()
        redis_mock.ping = AsyncMock(return_value=True)
        redis_mock.close = AsyncMock()
        return redis_mock

    @pytest.fixture
    async def cache(self, mock_redis):
        """Create cache instance with mocked Redis."""
        with patch("src.caching.embeddings_cache.redis.from_url") as mock_from_url:
            mock_from_url.return_value = mock_redis
            cache = EmbeddingsCache(redis_url="redis://localhost", ttl_seconds=3600)
            yield cache
            await cache.close()

    async def test_cache_miss(self, cache, mock_redis):
        """Test cache miss returns None."""
        mock_redis.get.return_value = None

        result = await cache.get("test_key")
        assert result is None
        mock_redis.get.assert_called_once()

    async def test_cache_hit(self, cache, mock_redis):
        """Test cache hit returns stored value."""
        test_embedding = [0.1, 0.2, 0.3]
        mock_redis.get.return_value = json.dumps(test_embedding).encode()

        result = await cache.get("test_key")
        assert result == test_embedding
        mock_redis.get.assert_called_once()

    async def test_cache_set(self, cache, mock_redis):
        """Test setting cache value."""
        test_embedding = [0.1, 0.2, 0.3]

        await cache.set("test_key", test_embedding)

        mock_redis.setex.assert_called_once()
        call_args = mock_redis.setex.call_args
        assert call_args[0][0] == "test_key"
        assert call_args[0][1] == 3600  # TTL
        assert json.loads(call_args[0][2]) == test_embedding

    async def test_get_key_format(self, cache):
        """Test key generation format."""
        key = cache._get_key("test_text", "gpt-3.5")
        assert "test_text" in key
        assert "gpt-3.5" in key

    async def test_cache_get_or_compute_miss(self, cache, mock_redis):
        """Test get_or_compute with cache miss."""
        mock_redis.get.return_value = None
        test_embedding = [0.1, 0.2, 0.3]
        compute_fn = AsyncMock(return_value=test_embedding)

        result = await cache.get_or_compute("test_key", compute_fn)

        assert result == test_embedding
        compute_fn.assert_called_once()
        mock_redis.setex.assert_called_once()

    async def test_cache_get_or_compute_hit(self, cache, mock_redis):
        """Test get_or_compute with cache hit."""
        test_embedding = [0.1, 0.2, 0.3]
        mock_redis.get.return_value = json.dumps(test_embedding).encode()
        compute_fn = AsyncMock()

        result = await cache.get_or_compute("test_key", compute_fn)

        assert result == test_embedding
        compute_fn.assert_not_called()  # Should not compute if cached


class TestSemanticCache:
    """Test semantic cache functionality."""

    @pytest.fixture
    async def mock_redis(self):
        """Mock Redis client."""
        redis_mock = AsyncMock()
        redis_mock.get = AsyncMock(return_value=None)
        redis_mock.setex = AsyncMock()
        redis_mock.keys = AsyncMock(return_value=[])
        redis_mock.mget = AsyncMock(return_value=[])
        redis_mock.ping = AsyncMock(return_value=True)
        redis_mock.close = AsyncMock()
        return redis_mock

    @pytest.fixture
    async def mock_embedding_service(self):
        """Mock embedding service."""
        service = MagicMock()
        service.embed_text = AsyncMock(return_value=[0.5, 0.5, 0.5])
        return service

    @pytest.fixture
    async def semantic_cache(self, mock_redis, mock_embedding_service):
        """Create semantic cache instance."""
        with patch("src.caching.semantic_cache.redis.from_url") as mock_from_url:
            mock_from_url.return_value = mock_redis
            with patch(
                "src.caching.semantic_cache.EmbeddingService",
                return_value=mock_embedding_service,
            ):
                cache = SemanticCache(
                    redis_url="redis://localhost",
                    embedding_api_key="test-key",
                    similarity_threshold=0.95,
                )
                yield cache
                await cache.close()

    async def test_semantic_cache_miss(self, semantic_cache, mock_redis):
        """Test semantic cache miss."""
        mock_redis.keys.return_value = []

        result = await semantic_cache.get("test query")
        assert result is None

    async def test_semantic_cache_set(self, semantic_cache, mock_redis):
        """Test setting semantic cache."""
        test_response = {"answer": "test answer"}

        await semantic_cache.set("test query", test_response)

        mock_redis.setex.assert_called()

    async def test_semantic_similarity_calculation(self, semantic_cache):
        """Test cosine similarity calculation."""
        vec1 = [1.0, 0.0, 0.0]
        vec2 = [1.0, 0.0, 0.0]
        vec3 = [0.0, 1.0, 0.0]

        # Identical vectors should have similarity 1.0
        similarity_same = semantic_cache._cosine_similarity(vec1, vec2)
        assert abs(similarity_same - 1.0) < 0.01

        # Orthogonal vectors should have similarity 0.0
        similarity_orthogonal = semantic_cache._cosine_similarity(vec1, vec3)
        assert abs(similarity_orthogonal - 0.0) < 0.01

    async def test_semantic_cache_threshold(
        self, semantic_cache, mock_redis, mock_embedding_service
    ):
        """Test similarity threshold filtering."""
        # Mock a cached query with different embedding
        cached_data = json.dumps(
            {
                "embedding": [1.0, 0.0, 0.0],  # Very different from query
                "response": {"answer": "cached answer"},
            }
        ).encode()

        mock_redis.keys.return_value = [b"cache:query1"]
        mock_redis.mget.return_value = [cached_data]
        mock_embedding_service.embed_text.return_value = [
            0.0,
            1.0,
            0.0,
        ]  # Orthogonal

        result = await semantic_cache.get("test query")

        # Should not return cached result due to low similarity
        assert result is None
