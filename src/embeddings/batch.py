"""Batch embedding utilities for efficient processing."""

import asyncio
import logging
from typing import Any

from src.embeddings.providers import EmbeddingService

logger = logging.getLogger(__name__)


class BatchEmbedder:
    """Handles batch embedding operations efficiently."""

    def __init__(
        self,
        embedding_service: EmbeddingService,
        batch_size: int = 100,
        max_concurrent: int = 5,
    ):
        """
        Initialize batch embedder.

        Args:
            embedding_service: Embedding service to use
            batch_size: Number of texts to embed per batch
            max_concurrent: Maximum concurrent batch requests
        """
        self.embedding_service = embedding_service
        self.batch_size = batch_size
        self.max_concurrent = max_concurrent
        self.semaphore = asyncio.Semaphore(max_concurrent)

    async def embed_batch(self, texts: list[str]) -> list[list[float]]:
        """
        Embed a batch of texts.

        Args:
            texts: List of texts to embed

        Returns:
            List of embeddings
        """
        async with self.semaphore:
            return await self.embedding_service.embed_documents(texts)

    async def embed_chunks(
        self, chunks: list[dict[str, Any]]
    ) -> list[dict[str, Any]]:
        """
        Embed chunks with metadata.

        Args:
            chunks: List of chunks with content and metadata

        Returns:
            Chunks with embeddings added
        """
        if not chunks:
            return []

        logger.info(f"Embedding {len(chunks)} chunks in batches of {self.batch_size}")

        # Extract texts
        texts = [chunk["content"] for chunk in chunks]

        # Split into batches
        batches = [
            texts[i : i + self.batch_size]
            for i in range(0, len(texts), self.batch_size)
        ]

        logger.info(f"Processing {len(batches)} batches with up to {self.max_concurrent} concurrent requests")

        # Embed batches concurrently
        try:
            tasks = [self.embed_batch(batch) for batch in batches]
            batch_results = await asyncio.gather(*tasks)

            # Flatten results
            all_embeddings = []
            for batch_embeddings in batch_results:
                all_embeddings.extend(batch_embeddings)

            # Add embeddings to chunks
            embedded_chunks = []
            for chunk, embedding in zip(chunks, all_embeddings):
                embedded_chunk = {
                    **chunk,
                    "embedding": embedding,
                    "embedding_model": self.embedding_service.provider.model_name,
                    "embedding_provider": self.embedding_service.provider.provider_name,
                }
                embedded_chunks.append(embedded_chunk)

            logger.info(f"Successfully embedded {len(embedded_chunks)} chunks")
            return embedded_chunks

        except Exception as e:
            logger.error(f"Error during batch embedding: {e}")
            raise


class EmbeddingCache:
    """
    Simple in-memory cache for embeddings.

    In production, this would be Redis-backed.
    """

    def __init__(self):
        """Initialize cache."""
        self.cache: dict[str, list[float]] = {}
        self.hits = 0
        self.misses = 0

    def get(self, text: str) -> list[float] | None:
        """Get cached embedding."""
        if text in self.cache:
            self.hits += 1
            return self.cache[text]
        self.misses += 1
        return None

    def set(self, text: str, embedding: list[float]) -> None:
        """Cache embedding."""
        self.cache[text] = embedding

    def clear(self) -> None:
        """Clear cache."""
        self.cache.clear()
        self.hits = 0
        self.misses = 0

    def get_stats(self) -> dict[str, Any]:
        """Get cache statistics."""
        total = self.hits + self.misses
        hit_rate = self.hits / total if total > 0 else 0

        return {
            "size": len(self.cache),
            "hits": self.hits,
            "misses": self.misses,
            "hit_rate": hit_rate,
        }

