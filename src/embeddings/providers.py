"""Multi-model embedding providers."""

import logging
from abc import ABC, abstractmethod
from enum import Enum
from typing import Any

from langchain_cohere import CohereEmbeddings
from langchain_openai import OpenAIEmbeddings

from src.config import get_settings

logger = logging.getLogger(__name__)
settings = get_settings()


class EmbeddingProvider(str, Enum):
    """Supported embedding providers."""

    OPENAI = "openai"
    COHERE = "cohere"
    SENTENCE_TRANSFORMERS = "sentence-transformers"


class BaseEmbeddingProvider(ABC):
    """Base class for embedding providers."""

    def __init__(self):
        """Initialize the provider."""
        self.provider_name = None
        self.model_name = None
        self.dimensions = None

    @abstractmethod
    async def embed_documents(self, texts: list[str]) -> list[list[float]]:
        """Embed a list of documents."""
        pass

    @abstractmethod
    async def embed_query(self, text: str) -> list[float]:
        """Embed a single query."""
        pass

    def get_info(self) -> dict[str, Any]:
        """Get provider information."""
        return {
            "provider": self.provider_name,
            "model": self.model_name,
            "dimensions": self.dimensions,
        }


class OpenAIEmbeddingProvider(BaseEmbeddingProvider):
    """OpenAI embedding provider."""

    # Dimensions for OpenAI models
    MODEL_DIMENSIONS = {
        "text-embedding-3-small": 1536,
        "text-embedding-3-large": 3072,
        "text-embedding-ada-002": 1536,
    }

    def __init__(self, model: str | None = None):
        """
        Initialize OpenAI embeddings.

        Args:
            model: Model name (uses config default if None)
        """
        super().__init__()
        self.provider_name = "openai"
        self.model_name = model or settings.openai_embedding_model
        self.dimensions = self.MODEL_DIMENSIONS.get(self.model_name, 1536)

        self.embeddings = OpenAIEmbeddings(
            model=self.model_name,
            openai_api_key=settings.openai_api_key,
        )

        logger.info(f"Initialized OpenAI embeddings with model: {self.model_name}")

    async def embed_documents(self, texts: list[str]) -> list[list[float]]:
        """Embed documents."""
        try:
            return await self.embeddings.aembed_documents(texts)
        except Exception as e:
            logger.error(f"Error embedding documents with OpenAI: {e}")
            raise

    async def embed_query(self, text: str) -> list[float]:
        """Embed query."""
        try:
            return await self.embeddings.aembed_query(text)
        except Exception as e:
            logger.error(f"Error embedding query with OpenAI: {e}")
            raise


class CohereEmbeddingProvider(BaseEmbeddingProvider):
    """Cohere embedding provider."""

    # Dimensions for Cohere models
    MODEL_DIMENSIONS = {
        "embed-english-v3.0": 1024,
        "embed-multilingual-v3.0": 1024,
        "embed-english-light-v3.0": 384,
        "embed-multilingual-light-v3.0": 384,
    }

    def __init__(self, model: str | None = None):
        """
        Initialize Cohere embeddings.

        Args:
            model: Model name (uses config default if None)
        """
        super().__init__()
        self.provider_name = "cohere"
        self.model_name = model or settings.cohere_embedding_model
        self.dimensions = self.MODEL_DIMENSIONS.get(self.model_name, 1024)

        if not settings.cohere_api_key:
            raise ValueError("COHERE_API_KEY not set in environment")

        self.embeddings = CohereEmbeddings(
            model=self.model_name,
            cohere_api_key=settings.cohere_api_key,
        )

        logger.info(f"Initialized Cohere embeddings with model: {self.model_name}")

    async def embed_documents(self, texts: list[str]) -> list[list[float]]:
        """Embed documents."""
        try:
            return await self.embeddings.aembed_documents(texts)
        except Exception as e:
            logger.error(f"Error embedding documents with Cohere: {e}")
            raise

    async def embed_query(self, text: str) -> list[float]:
        """Embed query."""
        try:
            return await self.embeddings.aembed_query(text)
        except Exception as e:
            logger.error(f"Error embedding query with Cohere: {e}")
            raise


class SentenceTransformersEmbeddingProvider(BaseEmbeddingProvider):
    """
    Sentence Transformers embedding provider (local/open-source).

    Note: This is a placeholder. In production, you'd use:
    - langchain_community.embeddings.HuggingFaceEmbeddings
    - Or sentence-transformers directly
    """

    def __init__(self, model: str = "all-MiniLM-L6-v2"):
        """Initialize sentence transformers embeddings."""
        super().__init__()
        self.provider_name = "sentence-transformers"
        self.model_name = model
        self.dimensions = 384  # Default for all-MiniLM-L6-v2

        logger.warning(
            "Sentence Transformers provider not fully implemented. "
            "Use OpenAI or Cohere for now."
        )

    async def embed_documents(self, texts: list[str]) -> list[list[float]]:
        """Embed documents (placeholder)."""
        raise NotImplementedError(
            "Sentence Transformers embedding not yet implemented. "
            "Use OpenAI or Cohere."
        )

    async def embed_query(self, text: str) -> list[float]:
        """Embed query (placeholder)."""
        raise NotImplementedError(
            "Sentence Transformers embedding not yet implemented. "
            "Use OpenAI or Cohere."
        )


class EmbeddingService:
    """Service to manage embedding providers."""

    def __init__(self, provider: str | None = None):
        """
        Initialize embedding service.

        Args:
            provider: Provider name (uses config default if None)
        """
        provider = provider or settings.default_embedding_model
        self.provider = self._get_provider(provider)

    def _get_provider(self, provider: str) -> BaseEmbeddingProvider:
        """Get the appropriate embedding provider."""
        if provider == EmbeddingProvider.OPENAI:
            return OpenAIEmbeddingProvider()
        elif provider == EmbeddingProvider.COHERE:
            return CohereEmbeddingProvider()
        elif provider == EmbeddingProvider.SENTENCE_TRANSFORMERS:
            return SentenceTransformersEmbeddingProvider()
        else:
            raise ValueError(f"Unknown embedding provider: {provider}")

    async def embed_documents(self, texts: list[str]) -> list[list[float]]:
        """Embed a list of documents."""
        if not texts:
            return []

        logger.info(f"Embedding {len(texts)} documents with {self.provider.provider_name}")
        return await self.provider.embed_documents(texts)

    async def embed_query(self, text: str) -> list[float]:
        """Embed a single query."""
        logger.debug(f"Embedding query with {self.provider.provider_name}")
        return await self.provider.embed_query(text)

    def get_dimensions(self) -> int:
        """Get embedding dimensions."""
        return self.provider.dimensions

    def get_provider_info(self) -> dict[str, Any]:
        """Get provider information."""
        return self.provider.get_info()

