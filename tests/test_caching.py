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
        redis_mock.scan_iter = AsyncMock()
        redis_mock.ping = AsyncMock(return_value=True)
        redis_mock.close = AsyncMock()
        return redis_mock

    @pytest.fixture
    async def cache(self, mock_redis):
        """Create cache instance with mocked Redis."""

        async def mock_from_url_async(*args, **kwargs):
            return mock_redis

        with patch("src.caching.embeddings_cache.redis.from_url", side_effect=mock_from_url_async):
            cache = EmbeddingsCache(redis_url="redis://localhost", ttl_seconds=3600)
            # Pre-connect to avoid auto-connect issues
            cache.redis_client = mock_redis
            yield cache
            await cache.disconnect()

    async def test_cache_miss(self, cache, mock_redis):
        """Test cache miss returns None."""
        mock_redis.get.return_value = None

        result = await cache.get("test_text", "test-model")

        assert result is None
        mock_redis.get.assert_called_once()

    async def test_cache_hit(self, cache, mock_redis):
        """Test cache hit returns stored value."""
        test_embedding = [0.1, 0.2, 0.3]
        mock_redis.get.return_value = json.dumps(test_embedding).encode()

        result = await cache.get("test_text", "test-model")

        assert result == test_embedding
        mock_redis.get.assert_called_once()

    async def test_cache_set(self, cache, mock_redis):
        """Test setting cache value."""
        test_embedding = [0.1, 0.2, 0.3]

        await cache.set("test_text", "test-model", test_embedding)

        mock_redis.setex.assert_called_once()
        call_args = mock_redis.setex.call_args
        assert call_args[0][1] == 3600  # TTL
        assert json.loads(call_args[0][2]) == test_embedding

    async def test_get_cache_key_format(self, cache):
        """Test key generation format."""
        key = cache._get_cache_key("test_text", "gpt-3.5")
        assert "test_text" in key or "emb:" in key
        assert "gpt-3.5" in key

    async def test_get_batch(self, cache, mock_redis):
        """Test getting batch of embeddings."""
        mock_redis.get.return_value = None

        result = await cache.get_batch(["text1", "text2"], "test-model")

        assert isinstance(result, dict)
        assert mock_redis.get.call_count == 2

    async def test_set_batch(self, cache, mock_redis):
        """Test setting batch of embeddings."""
        texts = ["text1", "text2"]
        embeddings = [[0.1, 0.2], [0.3, 0.4]]

        await cache.set_batch(texts, "test-model", embeddings)

        assert mock_redis.setex.call_count == 2

    async def test_get_stats(self, cache, mock_redis):
        """Test getting cache statistics."""
        cache.hits = 5
        cache.misses = 3

        # Mock scan_iter to return empty
        async def mock_scan_iter(match):
            return
            yield  # Makes it an async generator

        mock_redis.scan_iter.return_value = mock_scan_iter("emb:*")

        stats = await cache.get_stats()

        assert stats["hits"] == 5
        assert stats["misses"] == 3
        assert "hit_rate" in stats


class TestSemanticCache:
    """Test semantic cache functionality."""

    @pytest.fixture
    async def mock_redis(self):
        """Mock Redis client."""
        redis_mock = AsyncMock()
        redis_mock.get = AsyncMock(return_value=None)
        redis_mock.setex = AsyncMock()
        redis_mock.keys = AsyncMock(return_value=[])
        redis_mock.scan_iter = AsyncMock()
        redis_mock.delete = AsyncMock(return_value=0)
        redis_mock.info = AsyncMock(return_value={"used_memory_human": "1M"})
        redis_mock.ping = AsyncMock(return_value=True)
        redis_mock.close = AsyncMock()
        return redis_mock

    @pytest.fixture
    async def semantic_cache(self, mock_redis):
        """Create semantic cache instance."""

        async def mock_from_url_async(*args, **kwargs):
            return mock_redis

        with patch("src.caching.semantic_cache.redis.from_url", side_effect=mock_from_url_async):
            cache = SemanticCache(
                redis_url="redis://localhost",
                similarity_threshold=0.95,
            )
            # Pre-connect to avoid auto-connect issues
            cache.redis_client = mock_redis
            yield cache
            await cache.disconnect()

    async def test_semantic_cache_miss(self, semantic_cache, mock_redis):
        """Test semantic cache miss."""
        mock_redis.get.return_value = None

        result = await semantic_cache.get("test query")

        assert result is None

    async def test_semantic_cache_set(self, semantic_cache, mock_redis):
        """Test setting semantic cache."""
        test_response = {"answer": "test answer", "sources": []}

        await semantic_cache.set("test query", test_response)

        mock_redis.setex.assert_called_once()

    async def test_semantic_cache_hit(self, semantic_cache, mock_redis):
        """Test semantic cache hit."""
        test_response = {"answer": "test answer", "sources": []}
        mock_redis.get.return_value = json.dumps(test_response)

        result = await semantic_cache.get("test query")

        assert result is not None
        assert result["cached"] is True
        assert result["answer"] == "test answer"

    async def test_hash_query(self, semantic_cache):
        """Test query hashing."""
        hash1 = semantic_cache._hash_query("test query")
        hash2 = semantic_cache._hash_query("test query")
        hash3 = semantic_cache._hash_query("different query")

        assert hash1 == hash2  # Same query should hash same
        assert hash1 != hash3  # Different queries should hash differently

    async def test_hash_query_with_filters(self, semantic_cache):
        """Test query hashing with filters."""
        hash1 = semantic_cache._hash_query("test", {"project_id": "abc"})
        hash2 = semantic_cache._hash_query("test", {"project_id": "xyz"})

        assert hash1 != hash2  # Different filters should hash differently

    async def test_clear_cache(self, semantic_cache, mock_redis):
        """Test clearing cache."""

        # Mock scan_iter as async generator
        async def mock_scan_iter(match):
            yield "rag:cache:key1"
            yield "rag:cache:key2"

        mock_redis.scan_iter = mock_scan_iter
        mock_redis.delete = AsyncMock(return_value=2)

        deleted = await semantic_cache.clear()

        assert deleted == 2
        mock_redis.delete.assert_called_once()

    async def test_get_stats(self, semantic_cache, mock_redis):
        """Test getting cache statistics."""
        semantic_cache.hits = 10
        semantic_cache.misses = 5

        # Mock scan_iter as async generator
        async def mock_scan_iter(match):
            return
            yield  # Makes it an async generator

        mock_redis.scan_iter = mock_scan_iter
        mock_redis.info = AsyncMock(return_value={"used_memory_human": "1M"})

        stats = await semantic_cache.get_stats()

        assert stats["hits"] == 10
        assert stats["misses"] == 5
        assert stats["hit_rate"] == 10 / 15
        assert "cache_size" in stats
