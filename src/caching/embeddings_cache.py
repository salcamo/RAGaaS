"""Caching for expensive embedding operations."""

import hashlib
import json
import logging
from typing import Any

import redis.asyncio as redis

from src.config import get_settings

logger = logging.getLogger(__name__)
settings = get_settings()


class EmbeddingsCache:
    """Cache for embedding vectors to avoid recomputation."""

    def __init__(
        self,
        redis_url: str | None = None,
        ttl_seconds: int = 86400,  # 24 hours default
    ):
        """
        Initialize embeddings cache.

        Args:
            redis_url: Redis connection URL
            ttl_seconds: Cache TTL (default 24h)
        """
        self.redis_url = redis_url or settings.redis_url
        self.ttl_seconds = ttl_seconds
        self.redis_client: redis.Redis | None = None

        # Stats
        self.hits = 0
        self.misses = 0

    async def connect(self):
        """Connect to Redis."""
        if not self.redis_client:
            self.redis_client = await redis.from_url(
                self.redis_url, encoding="utf-8", decode_responses=False
            )
            logger.info("Connected to Redis for embedding cache")

    async def disconnect(self):
        """Disconnect from Redis."""
        if self.redis_client:
            await self.redis_client.close()

    def _get_cache_key(self, text: str, model: str) -> str:
        """
        Get cache key for text and model.

        Args:
            text: Text to embed
            model: Model name

        Returns:
            Cache key
        """
        text_hash = hashlib.sha256(text.encode()).hexdigest()
        return f"emb:{model}:{text_hash}"

    async def get(self, text: str, model: str) -> list[float] | None:
        """
        Get cached embedding.

        Args:
            text: Text that was embedded
            model: Model used for embedding

        Returns:
            Embedding vector or None
        """
        if not self.redis_client:
            await self.connect()

        try:
            cache_key = self._get_cache_key(text, model)
            cached = await self.redis_client.get(cache_key)

            if cached:
                self.hits += 1
                return json.loads(cached)
            else:
                self.misses += 1
                return None

        except Exception as e:
            logger.error(f"Error getting embedding from cache: {e}")
            return None

    async def set(self, text: str, model: str, embedding: list[float]) -> None:
        """
        Cache an embedding.

        Args:
            text: Text that was embedded
            model: Model used
            embedding: Embedding vector
        """
        if not self.redis_client:
            await self.connect()

        try:
            cache_key = self._get_cache_key(text, model)
            await self.redis_client.setex(
                cache_key, self.ttl_seconds, json.dumps(embedding)
            )

        except Exception as e:
            logger.error(f"Error caching embedding: {e}")

    async def get_batch(
        self, texts: list[str], model: str
    ) -> dict[int, list[float]]:
        """
        Get multiple cached embeddings.

        Args:
            texts: List of texts
            model: Model name

        Returns:
            Dictionary mapping indices to embeddings for cached items
        """
        if not self.redis_client:
            await self.connect()

        cached_embeddings = {}

        for i, text in enumerate(texts):
            embedding = await self.get(text, model)
            if embedding:
                cached_embeddings[i] = embedding

        return cached_embeddings

    async def set_batch(
        self, texts: list[str], model: str, embeddings: list[list[float]]
    ) -> None:
        """
        Cache multiple embeddings.

        Args:
            texts: List of texts
            model: Model name
            embeddings: List of embedding vectors
        """
        if not self.redis_client:
            await self.connect()

        for text, embedding in zip(texts, embeddings):
            await self.set(text, model, embedding)

    async def get_stats(self) -> dict[str, Any]:
        """Get cache statistics."""
        total = self.hits + self.misses
        hit_rate = self.hits / total if total > 0 else 0

        try:
            if not self.redis_client:
                await self.connect()

            # Count embedding keys
            count = 0
            async for _ in self.redis_client.scan_iter(match="emb:*"):
                count += 1

            return {
                "cache_size": count,
                "hits": self.hits,
                "misses": self.misses,
                "hit_rate": hit_rate,
                "cost_savings_estimated": f"${self.hits * 0.00001:.2f}",  # Rough estimate
            }

        except Exception as e:
            logger.error(f"Error getting embedding cache stats: {e}")
            return {
                "cache_size": 0,
                "hits": self.hits,
                "misses": self.misses,
                "hit_rate": hit_rate,
            }

