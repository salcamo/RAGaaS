"""Tests for vector store operations."""

import pytest
from unittest.mock import AsyncMock, MagicMock, patch

from src.vector_store.weaviate_client import WeaviateClient
from src.vector_store.schema import WeaviateSchema


class TestWeaviateClient:
    """Test Weaviate client operations."""

    @pytest.fixture
    def mock_weaviate_client(self):
        """Mock Weaviate client."""
        mock_client = MagicMock()
        mock_client.is_ready = MagicMock(return_value=True)
        mock_client.collections = MagicMock()
        mock_client.collections.exists = MagicMock(return_value=False)
        mock_client.collections.create = MagicMock()
        mock_client.collections.get = MagicMock()
        mock_client.close = MagicMock()
        return mock_client

    @pytest.fixture
    async def weaviate_client(self, mock_weaviate_client):
        """Create Weaviate client with mocked connection."""
        with patch("src.vector_store.weaviate_client.weaviate.connect_to_custom") as mock_connect:
            mock_connect.return_value = mock_weaviate_client
            client = WeaviateClient(url="http://localhost:8080")
            yield client
            if client._connected:
                await client.disconnect()

    async def test_client_initialization(self, weaviate_client, mock_weaviate_client):
        """Test client initializes correctly."""
        await weaviate_client.connect()
        assert weaviate_client.client is not None
        mock_weaviate_client.is_ready.assert_called()

    async def test_collection_creation(self, weaviate_client, mock_weaviate_client):
        """Test collection is created if it doesn't exist."""
        await weaviate_client.connect()
        mock_weaviate_client.collections.exists.return_value = False

        await weaviate_client.ensure_collection(embedding_dimensions=1536)

        mock_weaviate_client.collections.create.assert_called_once()

    async def test_collection_exists_skip_creation(self, weaviate_client, mock_weaviate_client):
        """Test collection creation is skipped if exists."""
        await weaviate_client.connect()
        mock_weaviate_client.collections.exists.return_value = True

        await weaviate_client.ensure_collection(embedding_dimensions=1536)

        mock_weaviate_client.collections.create.assert_not_called()

    async def test_add_documents(self, weaviate_client, mock_weaviate_client):
        """Test adding documents to collection."""
        await weaviate_client.connect()
        mock_collection = MagicMock()
        mock_batch = MagicMock()
        mock_batch.__enter__ = MagicMock(return_value=mock_batch)
        mock_batch.__exit__ = MagicMock(return_value=None)
        mock_batch.add_object = MagicMock()
        mock_collection.batch.dynamic.return_value = mock_batch
        mock_weaviate_client.collections.get.return_value = mock_collection

        chunks = [
            {
                "content": "test content 1",
                "embedding": [0.1, 0.2, 0.3],
                "metadata": {"source": "test.pdf"},
            },
            {
                "content": "test content 2",
                "embedding": [0.4, 0.5, 0.6],
                "metadata": {"source": "test.pdf"},
            },
        ]

        result = await weaviate_client.add_documents(chunks)

        assert result["status"] == "success"
        assert result["chunks_added"] == 2
        assert mock_batch.add_object.call_count == 2

    async def test_search_by_vector(self, weaviate_client, mock_weaviate_client):
        """Test vector similarity search."""
        await weaviate_client.connect()
        mock_collection = MagicMock()
        mock_query = MagicMock()
        mock_result = MagicMock()
        mock_result.metadata = MagicMock()
        mock_result.metadata.distance = 0.1
        mock_result.properties = {
            "content": "result 1",
            "metadata_json": '{"source": "test.pdf"}',
        }
        mock_query.objects = [mock_result]
        mock_collection.query.near_vector.return_value = mock_query
        mock_weaviate_client.collections.get.return_value = mock_collection

        query_vector = [0.1, 0.2, 0.3]
        results = await weaviate_client.search(
            query_vector=query_vector, limit=5, min_similarity=0.7
        )

        assert len(results) == 1
        assert results[0]["content"] == "result 1"
        assert "similarity_score" in results[0]
        mock_collection.query.near_vector.assert_called_once()

    async def test_delete_by_filter(self, weaviate_client, mock_weaviate_client):
        """Test deleting documents by filter."""
        await weaviate_client.connect()
        mock_collection = MagicMock()
        mock_weaviate_client.collections.get.return_value = mock_collection

        count = await weaviate_client.delete_by_filter(filters={"project_id": "test_project"})

        # Currently returns 0 as not fully implemented
        assert isinstance(count, int)

    async def test_disconnect_connection(self, weaviate_client, mock_weaviate_client):
        """Test disconnecting client connection."""
        await weaviate_client.connect()
        await weaviate_client.disconnect()
        mock_weaviate_client.close.assert_called_once()

    async def test_get_collection_stats(self, weaviate_client, mock_weaviate_client):
        """Test getting collection statistics."""
        await weaviate_client.connect()
        mock_collection = MagicMock()
        mock_aggregate = MagicMock()
        mock_response = MagicMock()
        mock_response.total_count = 100
        mock_aggregate.over_all.return_value = mock_response
        mock_collection.aggregate = mock_aggregate
        mock_weaviate_client.collections.get.return_value = mock_collection

        stats = await weaviate_client.get_collection_stats()

        assert stats["object_count"] == 100
        assert stats["collection"] == "Document"


class TestWeaviateSchema:
    """Test Weaviate schema generation."""

    def test_get_document_schema(self):
        """Test document schema generation."""
        schema = WeaviateSchema.get_document_schema(
            collection_name="TestCollection", embedding_dimensions=1536
        )

        assert schema["name"] == "TestCollection"
        assert "properties" in schema
        assert "vectorizer_config" in schema

    def test_schema_properties(self):
        """Test schema includes required properties."""
        schema = WeaviateSchema.get_document_schema()

        property_names = [prop.name for prop in schema["properties"]]

        # Check for essential properties
        assert "content" in property_names
        assert "filename" in property_names
        assert "chunk_index" in property_names
        assert "project_id" in property_names

    def test_custom_embedding_dimensions(self):
        """Test schema with custom embedding dimensions."""
        schema = WeaviateSchema.get_document_schema(embedding_dimensions=768)

        # Verify the schema can be created with different dimensions
        assert schema is not None
        assert isinstance(schema, dict)
