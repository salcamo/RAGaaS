"""Tests for embedding services and batch processing."""

import pytest
from unittest.mock import AsyncMock, MagicMock, patch

from src.embeddings.batch import BatchEmbedder
from src.embeddings.providers import EmbeddingService


class TestEmbeddingService:
    """Test embedding service providers."""

    @pytest.fixture
    def mock_openai_client(self):
        """Mock OpenAI client."""
        with patch("src.embeddings.providers.OpenAI") as mock:
            mock_instance = MagicMock()
            mock_instance.embeddings.create.return_value = MagicMock(
                data=[MagicMock(embedding=[0.1, 0.2, 0.3])]
            )
            mock.return_value = mock_instance
            yield mock_instance

    @pytest.fixture
    def mock_cohere_client(self):
        """Mock Cohere client."""
        with patch("src.embeddings.providers.cohere.ClientV2") as mock:
            mock_instance = MagicMock()
            mock_instance.embed.return_value = MagicMock(
                embeddings=MagicMock(float_=[[0.1, 0.2, 0.3]])
            )
            mock.return_value = mock_instance
            yield mock_instance

    def test_openai_provider_initialization(self, mock_openai_client):
        """Test OpenAI provider initialization."""
        service = EmbeddingService(provider="openai", api_key="test-key")
        assert service.provider == "openai"
        assert service.model == "text-embedding-3-small"

    def test_cohere_provider_initialization(self, mock_cohere_client):
        """Test Cohere provider initialization."""
        service = EmbeddingService(
            provider="cohere", api_key="test-key", model="embed-english-v3.0"
        )
        assert service.provider == "cohere"
        assert service.model == "embed-english-v3.0"

    def test_unsupported_provider(self):
        """Test error on unsupported provider."""
        with pytest.raises(ValueError, match="Unsupported embedding provider"):
            EmbeddingService(provider="invalid", api_key="test-key")

    async def test_openai_embed_text(self, mock_openai_client):
        """Test OpenAI text embedding."""
        service = EmbeddingService(provider="openai", api_key="test-key")
        embedding = await service.embed_text("test text")

        assert isinstance(embedding, list)
        assert len(embedding) == 3
        assert embedding == [0.1, 0.2, 0.3]

    async def test_openai_embed_batch(self, mock_openai_client):
        """Test OpenAI batch embedding."""
        service = EmbeddingService(provider="openai", api_key="test-key")
        mock_openai_client.embeddings.create.return_value = MagicMock(
            data=[
                MagicMock(embedding=[0.1, 0.2, 0.3]),
                MagicMock(embedding=[0.4, 0.5, 0.6]),
            ]
        )

        embeddings = await service.embed_batch(["text1", "text2"])

        assert len(embeddings) == 2
        assert embeddings[0] == [0.1, 0.2, 0.3]
        assert embeddings[1] == [0.4, 0.5, 0.6]

    async def test_cohere_embed_text(self, mock_cohere_client):
        """Test Cohere text embedding."""
        service = EmbeddingService(provider="cohere", api_key="test-key")
        embedding = await service.embed_text("test text")

        assert isinstance(embedding, list)
        assert len(embedding) == 3

    async def test_empty_text_embedding(self, mock_openai_client):
        """Test embedding empty text."""
        service = EmbeddingService(provider="openai", api_key="test-key")
        embedding = await service.embed_text("")

        assert isinstance(embedding, list)


class TestBatchEmbedder:
    """Test batch embedding functionality."""

    @pytest.fixture
    def mock_embedding_service(self):
        """Mock embedding service."""
        service = MagicMock()
        service.embed_batch = AsyncMock(return_value=[[0.1, 0.2, 0.3], [0.4, 0.5, 0.6]])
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
        with patch(
            "src.embeddings.batch.EmbeddingService",
            return_value=mock_embedding_service,
        ):
            embedder = BatchEmbedder(provider="openai", api_key="test-key")
            results = await embedder.embed_chunks(sample_chunks)

            assert len(results) == 2
            assert all("embedding" in chunk for chunk in results)
            assert all("content" in chunk for chunk in results)
            assert all("metadata" in chunk for chunk in results)

    async def test_embed_chunks_with_batching(self, mock_embedding_service, sample_chunks):
        """Test chunk embedding with batch size limit."""
        # Create more chunks than batch size
        many_chunks = sample_chunks * 50  # 100 chunks

        with patch(
            "src.embeddings.batch.EmbeddingService",
            return_value=mock_embedding_service,
        ):
            embedder = BatchEmbedder(provider="openai", api_key="test-key", batch_size=10)
            results = await embedder.embed_chunks(many_chunks)

            assert len(results) == 100
            # Should have called embed_batch multiple times (100/10 = 10 times)
            assert mock_embedding_service.embed_batch.call_count == 10

    async def test_embed_empty_chunks(self, mock_embedding_service):
        """Test embedding empty chunk list."""
        with patch(
            "src.embeddings.batch.EmbeddingService",
            return_value=mock_embedding_service,
        ):
            embedder = BatchEmbedder(provider="openai", api_key="test-key")
            results = await embedder.embed_chunks([])

            assert results == []
            mock_embedding_service.embed_batch.assert_not_called()

    async def test_embed_chunks_preserves_metadata(self, mock_embedding_service, sample_chunks):
        """Test that original metadata is preserved."""
        with patch(
            "src.embeddings.batch.EmbeddingService",
            return_value=mock_embedding_service,
        ):
            embedder = BatchEmbedder(provider="openai", api_key="test-key")
            results = await embedder.embed_chunks(sample_chunks)

            for i, result in enumerate(results):
                assert result["metadata"] == sample_chunks[i]["metadata"]
                assert result["content"] == sample_chunks[i]["content"]
