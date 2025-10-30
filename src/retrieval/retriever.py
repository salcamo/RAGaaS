"""Semantic search and retrieval logic."""

import logging
from typing import Any

from src.embeddings.providers import EmbeddingService
from src.vector_store.weaviate_client import WeaviateClient

logger = logging.getLogger(__name__)


class SemanticRetriever:
    """Handles semantic search and retrieval."""

    def __init__(
        self,
        weaviate_client: WeaviateClient,
        embedding_service: EmbeddingService,
    ):
        """
        Initialize the retriever.

        Args:
            weaviate_client: Weaviate client instance
            embedding_service: Embedding service instance
        """
        self.weaviate_client = weaviate_client
        self.embedding_service = embedding_service

    async def retrieve(
        self,
        query: str,
        top_k: int = 5,
        similarity_threshold: float = 0.7,
        filters: dict[str, Any] | None = None,
    ) -> list[dict[str, Any]]:
        """
        Retrieve relevant documents for a query.

        Args:
            query: Query text
            top_k: Number of results to return
            similarity_threshold: Minimum similarity score
            filters: Optional filters (e.g., {"project_id": "abc"})

        Returns:
            List of relevant documents with metadata and scores
        """
        logger.info(f"Retrieving documents for query: '{query[:100]}...'")

        try:
            # Embed the query
            query_embedding = await self.embedding_service.embed_query(query)

            # Search Weaviate
            results = await self.weaviate_client.search(
                query_vector=query_embedding,
                limit=top_k,
                min_similarity=similarity_threshold,
                filters=filters,
            )

            logger.info(f"Retrieved {len(results)} documents")

            return results

        except Exception as e:
            logger.error(f"Error during retrieval: {e}")
            raise


class HybridRetriever:
    """
    Hybrid retrieval combining semantic and keyword search.

    TODO: Implement BM25 or Weaviate's hybrid search
    For now, falls back to semantic only.
    """

    def __init__(
        self,
        semantic_retriever: SemanticRetriever,
        alpha: float = 0.7,
    ):
        """
        Initialize hybrid retriever.

        Args:
            semantic_retriever: Semantic retriever instance
            alpha: Weight for semantic search (1-alpha for keyword)
        """
        self.semantic_retriever = semantic_retriever
        self.alpha = alpha

    async def retrieve(
        self,
        query: str,
        top_k: int = 5,
        similarity_threshold: float = 0.7,
        filters: dict[str, Any] | None = None,
    ) -> list[dict[str, Any]]:
        """
        Retrieve using hybrid search.

        TODO: Implement actual hybrid search
        For now, uses semantic only.
        """
        logger.warning("Hybrid search not yet implemented, using semantic only")

        return await self.semantic_retriever.retrieve(
            query=query,
            top_k=top_k,
            similarity_threshold=similarity_threshold,
            filters=filters,
        )

