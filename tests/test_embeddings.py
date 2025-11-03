"""Tests for embedding services and batch processing."""

import pytest
from unittest.mock import AsyncMock, MagicMock, patch

from src.embeddings.batch import BatchEmbedder
from src.embeddings.providers import EmbeddingService, EmbeddingProvider


class TestEmbeddingService:
    """Test embedding service providers."""

    @pytest.fixture
    def mock_openai_provider(self):
        """Mock OpenAI provider."""
        provider = MagicMock()
        provider.provider_name = "openai"
        provider.model_name = "text-embedding-3-small"
        provider.dimensions = 1536
        provider.embed_documents = AsyncMock(return_value=[[0.1, 0.2, 0.3]])
        provider.embed_query = AsyncMock(return_value=[0.1, 0.2, 0.3])
        return provider

    @pytest.fixture
    def mock_cohere_provider(self):
        """Mock Cohere provider."""
        provider = MagicMock()
        provider.provider_name = "cohere"
        provider.model_name = "embed-english-v3.0"
        provider.dimensions = 1024
        provider.embed_documents = AsyncMock(return_value=[[0.1, 0.2, 0.3]])
        provider.embed_query = AsyncMock(return_value=[0.1, 0.2, 0.3])
        return provider

    def test_openai_provider_initialization(self, mock_openai_provider):
        """Test OpenAI provider initialization."""
        with patch(
            "src.embeddings.providers.OpenAIEmbeddingProvider", return_value=mock_openai_provider
        ):
            service = EmbeddingService(provider="openai")
            assert service.provider.provider_name == "openai"
            assert service.provider.model_name == "text-embedding-3-small"

    def test_cohere_provider_initialization(self, mock_cohere_provider):
        """Test Cohere provider initialization."""
        with patch(
            "src.embeddings.providers.CohereEmbeddingProvider", return_value=mock_cohere_provider
        ):
            service = EmbeddingService(provider="cohere")
            assert service.provider.provider_name == "cohere"

    def test_unsupported_provider(self):
        """Test error on unsupported provider."""
        with pytest.raises(ValueError, match="Unknown embedding provider"):
            EmbeddingService(provider="invalid")

    async def test_openai_embed_text(self, mock_openai_provider):
        """Test OpenAI text embedding."""
        with patch(
            "src.embeddings.providers.OpenAIEmbeddingProvider", return_value=mock_openai_provider
        ):
            service = EmbeddingService(provider="openai")
            embedding = await service.embed_query("test text")

            assert isinstance(embedding, list)
            assert len(embedding) == 3
            assert embedding == [0.1, 0.2, 0.3]

    async def test_openai_embed_batch(self, mock_openai_provider):
        """Test OpenAI batch embedding."""
        mock_openai_provider.embed_documents.return_value = [
            [0.1, 0.2, 0.3],
            [0.4, 0.5, 0.6],
        ]

        with patch(
            "src.embeddings.providers.OpenAIEmbeddingProvider", return_value=mock_openai_provider
        ):
            service = EmbeddingService(provider="openai")
            embeddings = await service.embed_documents(["text1", "text2"])

            assert len(embeddings) == 2
            assert embeddings[0] == [0.1, 0.2, 0.3]
            assert embeddings[1] == [0.4, 0.5, 0.6]

    async def test_cohere_embed_text(self, mock_cohere_provider):
        """Test Cohere text embedding."""
        with patch(
            "src.embeddings.providers.CohereEmbeddingProvider", return_value=mock_cohere_provider
        ):
            service = EmbeddingService(provider="cohere")
            embedding = await service.embed_query("test text")

            assert isinstance(embedding, list)
            assert len(embedding) == 3

    async def test_empty_text_embedding(self, mock_openai_provider):
        """Test embedding empty text."""
        with patch(
            "src.embeddings.providers.OpenAIEmbeddingProvider", return_value=mock_openai_provider
        ):
            service = EmbeddingService(provider="openai")
            embeddings = await service.embed_documents([])

            assert embeddings == []

    def test_get_dimensions(self, mock_openai_provider):
        """Test getting embedding dimensions."""
        with patch(
            "src.embeddings.providers.OpenAIEmbeddingProvider", return_value=mock_openai_provider
        ):
            service = EmbeddingService(provider="openai")
            dimensions = service.get_dimensions()

            assert dimensions == 1536


class TestBatchEmbedder:
    """Test batch embedding functionality."""

    @pytest.fixture
    def mock_embedding_service(self):
        """Mock embedding service."""
        service = MagicMock()
        service.provider = MagicMock()
        service.provider.model_name = "test-model"
        service.provider.provider_name = "openai"
        service.embed_documents = AsyncMock(return_value=[[0.1, 0.2, 0.3], [0.4, 0.5, 0.6]])
        return service

    @pytest.fixture
    def sample_chunks(self):
        """Sample text chunks."""
        return [
            {"content": "chunk 1", "metadata": {"source": "test"}},
            {"content": "chunk 2", "metadata": {"source": "test"}},
        ]

    async def test_embed_chunks_basic(self, mock_embedding_service, sample_chunks):
        """Test basic chunk embedding."""
        embedder = BatchEmbedder(embedding_service=mock_embedding_service)
        results = await embedder.embed_chunks(sample_chunks)

        assert len(results) == 2
        assert all("embedding" in chunk for chunk in results)
        assert all("content" in chunk for chunk in results)
        assert all("metadata" in chunk for chunk in results)

    async def test_embed_chunks_with_batching(self, mock_embedding_service, sample_chunks):
        """Test chunk embedding with batch size limit."""
        # Create more chunks than batch size
        many_chunks = sample_chunks * 50  # 100 chunks

        # Mock to return embeddings for each batch
        async def mock_embed_documents(texts):
            return [[0.1, 0.2, 0.3] for _ in texts]

        mock_embedding_service.embed_documents = AsyncMock(side_effect=mock_embed_documents)

        embedder = BatchEmbedder(embedding_service=mock_embedding_service, batch_size=10)
        results = await embedder.embed_chunks(many_chunks)

        assert len(results) == 100
        # Should have called embed_documents multiple times (100/10 = 10 times)
        assert mock_embedding_service.embed_documents.call_count == 10

    async def test_embed_empty_chunks(self, mock_embedding_service):
        """Test embedding empty chunk list."""
        embedder = BatchEmbedder(embedding_service=mock_embedding_service)
        results = await embedder.embed_chunks([])

        assert results == []
        mock_embedding_service.embed_documents.assert_not_called()

    async def test_embed_chunks_preserves_metadata(self, mock_embedding_service, sample_chunks):
        """Test that original metadata is preserved."""
        embedder = BatchEmbedder(embedding_service=mock_embedding_service)
        results = await embedder.embed_chunks(sample_chunks)

        for i, result in enumerate(results):
            assert result["metadata"] == sample_chunks[i]["metadata"]
            assert result["content"] == sample_chunks[i]["content"]
            assert "embedding_model" in result
