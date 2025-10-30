"""Semantic caching implementation using Redis."""

import hashlib
import json
import logging
from typing import Any

import redis.asyncio as redis

from src.config import get_settings
from src.embeddings.providers import EmbeddingService

logger = logging.getLogger(__name__)
settings = get_settings()


class SemanticCache:
    """Redis-based semantic cache for RAG queries."""

    def __init__(
        self,
        redis_url: str | None = None,
        ttl_seconds: int | None = None,
        similarity_threshold: float | None = None,
    ):
        """
        Initialize semantic cache.

        Args:
            redis_url: Redis connection URL (uses config default if None)
            ttl_seconds: Cache TTL in seconds (uses config default if None)
            similarity_threshold: Similarity threshold for cache hits
        """
        self.redis_url = redis_url or settings.redis_url
        self.ttl_seconds = ttl_seconds or settings.cache_ttl_seconds
        self.similarity_threshold = (
            similarity_threshold or settings.semantic_cache_threshold
        )

        self.redis_client: redis.Redis | None = None
        self.embedding_service: EmbeddingService | None = None

        # Stats
        self.hits = 0
        self.misses = 0

    async def connect(self):
        """Connect to Redis."""
        if not self.redis_client:
            self.redis_client = await redis.from_url(
                self.redis_url, encoding="utf-8", decode_responses=True
            )
            logger.info("Connected to Redis for caching")

    async def disconnect(self):
        """Disconnect from Redis."""
        if self.redis_client:
            await self.redis_client.close()
            logger.info("Disconnected from Redis")

    def _get_cache_key(self, query_hash: str) -> str:
        """Get cache key for a query hash."""
        return f"rag:cache:{query_hash}"

    def _hash_query(self, query: str, filters: dict[str, Any] | None = None) -> str:
        """
        Generate hash for a query.

        Args:
            query: Query text
            filters: Optional filters

        Returns:
            Hash string
        """
        # Include filters in hash
        hash_input = f"{query}:{json.dumps(filters, sort_keys=True) if filters else ''}"
        return hashlib.sha256(hash_input.encode()).hexdigest()

    async def get(
        self, query: str, filters: dict[str, Any] | None = None
    ) -> dict[str, Any] | None:
        """
        Get cached response if available.

        Uses semantic similarity to find similar queries.

        Args:
            query: Query text
            filters: Optional filters

        Returns:
            Cached response or None if not found
        """
        if not self.redis_client:
            await self.connect()

        try:
            # For now, use exact hash matching
            # TODO: Implement semantic similarity search using embeddings
            query_hash = self._hash_query(query, filters)
            cache_key = self._get_cache_key(query_hash)

            cached = await self.redis_client.get(cache_key)

            if cached:
                self.hits += 1
                logger.info(f"Cache HIT for query: {query[:50]}...")
                result = json.loads(cached)
                result["cached"] = True
                return result
            else:
                self.misses += 1
                logger.debug(f"Cache MISS for query: {query[:50]}...")
                return None

        except Exception as e:
            logger.error(f"Error getting from cache: {e}")
            return None

    async def set(
        self,
        query: str,
        response: dict[str, Any],
        filters: dict[str, Any] | None = None,
    ) -> None:
        """
        Cache a response.

        Args:
            query: Query text
            response: Response to cache
            filters: Optional filters used in query
        """
        if not self.redis_client:
            await self.connect()

        try:
            query_hash = self._hash_query(query, filters)
            cache_key = self._get_cache_key(query_hash)

            # Remove 'cached' flag before storing
            response_to_cache = {k: v for k, v in response.items() if k != "cached"}

            await self.redis_client.setex(
                cache_key, self.ttl_seconds, json.dumps(response_to_cache)
            )

            logger.debug(f"Cached response for query: {query[:50]}...")

        except Exception as e:
            logger.error(f"Error setting cache: {e}")

    async def clear(self) -> int:
        """
        Clear all cached queries.

        Returns:
            Number of keys deleted
        """
        if not self.redis_client:
            await self.connect()

        try:
            # Find all cache keys
            pattern = "rag:cache:*"
            keys = []

            async for key in self.redis_client.scan_iter(match=pattern):
                keys.append(key)

            if keys:
                deleted = await self.redis_client.delete(*keys)
                logger.info(f"Cleared {deleted} cached queries")
                return deleted
            else:
                return 0

        except Exception as e:
            logger.error(f"Error clearing cache: {e}")
            return 0

    async def get_stats(self) -> dict[str, Any]:
        """
        Get cache statistics.

        Returns:
            Dictionary with cache stats
        """
        if not self.redis_client:
            await self.connect()

        try:
            # Count cache keys
            pattern = "rag:cache:*"
            count = 0

            async for _ in self.redis_client.scan_iter(match=pattern):
                count += 1

            total_requests = self.hits + self.misses
            hit_rate = self.hits / total_requests if total_requests > 0 else 0

            # Get Redis info
            info = await self.redis_client.info("memory")

            return {
                "cache_size": count,
                "hits": self.hits,
                "misses": self.misses,
                "hit_rate": hit_rate,
                "ttl_seconds": self.ttl_seconds,
                "redis_memory_used": info.get("used_memory_human", "unknown"),
            }

        except Exception as e:
            logger.error(f"Error getting cache stats: {e}")
            return {
                "cache_size": 0,
                "hits": self.hits,
                "misses": self.misses,
                "hit_rate": 0,
            }

