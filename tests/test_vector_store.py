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
        mock_client.collections.exists = MagicMock(return_value=False)
        mock_client.collections.create = MagicMock()
        mock_client.collections.get = MagicMock()
        mock_client.close = MagicMock()
        return mock_client

    @pytest.fixture
    def weaviate_client(self, mock_weaviate_client):
        """Create Weaviate client with mocked connection."""
        with patch("src.vector_store.weaviate_client.weaviate.connect_to_local") as mock_connect:
            mock_connect.return_value = mock_weaviate_client
            client = WeaviateClient(url="http://localhost:8080")
            yield client
            client.close()

    def test_client_initialization(self, weaviate_client, mock_weaviate_client):
        """Test client initializes correctly."""
        assert weaviate_client.client is not None
        mock_weaviate_client.is_ready.assert_called()

    def test_collection_creation(self, weaviate_client, mock_weaviate_client):
        """Test collection is created if it doesn't exist."""
        mock_weaviate_client.collections.exists.return_value = False

        weaviate_client.ensure_collection_exists("TestCollection")

        mock_weaviate_client.collections.create.assert_called_once()

    def test_collection_exists_skip_creation(self, weaviate_client, mock_weaviate_client):
        """Test collection creation is skipped if exists."""
        mock_weaviate_client.collections.exists.return_value = True

        weaviate_client.ensure_collection_exists("TestCollection")

        mock_weaviate_client.collections.create.assert_not_called()

    async def test_add_documents(self, weaviate_client, mock_weaviate_client):
        """Test adding documents to collection."""
        mock_collection = MagicMock()
        mock_collection.data.insert_many = MagicMock(return_value=MagicMock(errors={}))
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

        result = await weaviate_client.add_documents(chunks, collection_name="Test")

        assert result["success_count"] == 2
        assert result["error_count"] == 0
        mock_collection.data.insert_many.assert_called_once()

    async def test_add_documents_with_errors(self, weaviate_client, mock_weaviate_client):
        """Test handling errors when adding documents."""
        mock_collection = MagicMock()
        mock_collection.data.insert_many = MagicMock(
            return_value=MagicMock(errors={0: "Error message"})
        )
        mock_weaviate_client.collections.get.return_value = mock_collection

        chunks = [
            {
                "content": "test content",
                "embedding": [0.1, 0.2, 0.3],
                "metadata": {},
            }
        ]

        result = await weaviate_client.add_documents(chunks)

        assert result["error_count"] == 1

    async def test_search_by_vector(self, weaviate_client, mock_weaviate_client):
        """Test vector similarity search."""
        mock_collection = MagicMock()
        mock_result = MagicMock()
        mock_result.objects = [
            MagicMock(
                properties={
                    "content": "result 1",
                    "metadata": {},
                    "chunk_id": "id1",
                    "project_id": "proj1",
                },
                metadata=MagicMock(distance=0.1),
            )
        ]
        mock_collection.query.near_vector = MagicMock(return_value=mock_result)
        mock_weaviate_client.collections.get.return_value = mock_collection

        query_vector = [0.1, 0.2, 0.3]
        results = await weaviate_client.search(
            query_vector=query_vector, limit=5, collection_name="Test"
        )

        assert len(results) == 1
        assert results[0]["content"] == "result 1"
        assert "distance" in results[0]
        mock_collection.query.near_vector.assert_called_once()

    async def test_delete_by_project_id(self, weaviate_client, mock_weaviate_client):
        """Test deleting documents by project ID."""
        mock_collection = MagicMock()
        mock_collection.data.delete_many = MagicMock(return_value=MagicMock(failed=0))
        mock_weaviate_client.collections.get.return_value = mock_collection

        count = await weaviate_client.delete_by_project_id("test_project")

        mock_collection.data.delete_many.assert_called_once()

    def test_close_connection(self, weaviate_client, mock_weaviate_client):
        """Test closing client connection."""
        weaviate_client.close()
        mock_weaviate_client.close.assert_called_once()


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
