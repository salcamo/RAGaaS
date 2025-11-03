"""Weaviate client for vector storage operations."""

import json
import logging
from typing import Any

import weaviate
from weaviate.classes.init import Auth
from weaviate.classes.query import MetadataQuery

from src.config import get_settings
from src.vector_store.schema import WeaviateSchema

logger = logging.getLogger(__name__)
settings = get_settings()


class WeaviateClient:
    """Manages Weaviate operations."""

    def __init__(
        self,
        url: str | None = None,
        api_key: str | None = None,
        collection_name: str = "Document",
    ):
        """
        Initialize Weaviate client.

        Args:
            url: Weaviate URL (uses config default if None)
            api_key: Weaviate API key (uses config default if None)
            collection_name: Name of the collection to use
        """
        self.url = url or settings.weaviate_url
        self.api_key = api_key or settings.weaviate_api_key
        self.collection_name = collection_name
        self.client = None
        self._connected = False

    async def connect(self) -> None:
        """Connect to Weaviate."""
        try:
            # Parse URL to extract host (remove protocol and port)
            host = self.url.replace("http://", "").replace("https://", "").split(":")[0]

            # Connect with or without auth
            if self.api_key:
                self.client = weaviate.connect_to_custom(
                    http_host=host,
                    http_port=8080,
                    http_secure=False,
                    grpc_host=host,
                    grpc_port=50051,
                    grpc_secure=False,
                    auth_credentials=Auth.api_key(self.api_key),
                )
            else:
                self.client = weaviate.connect_to_custom(
                    http_host=host,
                    http_port=8080,
                    http_secure=False,
                    grpc_host=host,
                    grpc_port=50051,
                    grpc_secure=False,
                )

            self._connected = self.client.is_ready()

            if self._connected:
                logger.info(f"Connected to Weaviate at {self.url}")
            else:
                logger.error("Failed to connect to Weaviate")
                raise ConnectionError("Weaviate is not ready")

        except Exception as e:
            logger.error(f"Error connecting to Weaviate: {e}")
            raise

    async def disconnect(self) -> None:
        """Disconnect from Weaviate."""
        if self.client:
            self.client.close()
            self._connected = False
            logger.info("Disconnected from Weaviate")

    async def ensure_collection(self, embedding_dimensions: int = 1536) -> None:
        """
        Ensure collection exists, create if not.

        Args:
            embedding_dimensions: Dimensions of embedding vectors
        """
        if not self._connected:
            await self.connect()

        try:
            # Check if collection exists
            if self.client.collections.exists(self.collection_name):
                logger.info(f"Collection '{self.collection_name}' already exists")
                return

            # Create collection
            schema = WeaviateSchema.get_document_schema(
                collection_name=self.collection_name,
                embedding_dimensions=embedding_dimensions,
            )

            self.client.collections.create(
                name=schema["name"],
                description=schema.get("description"),
                properties=schema["properties"],
                vectorizer_config=schema["vectorizer_config"],
                vector_index_config=schema["vector_index_config"],
            )

            logger.info(f"Created collection '{self.collection_name}'")

        except Exception as e:
            logger.error(f"Error ensuring collection: {e}")
            raise

    async def add_documents(
        self, chunks: list[dict[str, Any]], batch_size: int | None = None
    ) -> dict[str, Any]:
        """
        Add document chunks to Weaviate.

        Args:
            chunks: List of chunks with content, metadata, and embeddings
            batch_size: Batch size for uploads (uses config default if None)

        Returns:
            Dictionary with upload statistics
        """
        if not self._connected:
            await self.connect()

        batch_size = batch_size or settings.weaviate_batch_size

        try:
            collection = self.client.collections.get(self.collection_name)

            logger.info(f"Adding {len(chunks)} chunks to Weaviate in batches of {batch_size}")

            # Prepare objects for batch insert
            with collection.batch.dynamic() as batch:
                for chunk in chunks:
                    # Prepare properties
                    properties = {
                        "content": chunk["content"],
                        "filename": chunk["metadata"].get("filename", ""),
                        "document_type": chunk["metadata"].get("document_type", ""),
                        "chunk_index": chunk["metadata"].get("chunk_index", 0),
                        "chunk_count": chunk["metadata"].get("chunk_count", 0),
                        "page_number": chunk["metadata"].get("page_number"),
                        "project_id": chunk["metadata"].get("project_id"),
                        "user_id": chunk["metadata"].get("user_id"),
                        "embedding_model": chunk.get("embedding_model", ""),
                        "metadata_json": json.dumps(chunk["metadata"]),
                    }

                    # Add with vector
                    batch.add_object(
                        properties=properties,
                        vector=chunk["embedding"],
                    )

            logger.info(f"Successfully added {len(chunks)} chunks to Weaviate")

            return {
                "status": "success",
                "chunks_added": len(chunks),
                "collection": self.collection_name,
            }

        except Exception as e:
            logger.error(f"Error adding documents to Weaviate: {e}")
            raise

    async def search(
        self,
        query_vector: list[float],
        limit: int = 5,
        min_similarity: float = 0.7,
        filters: dict[str, Any] | None = None,
    ) -> list[dict[str, Any]]:
        """
        Search for similar documents.

        Args:
            query_vector: Query embedding vector
            limit: Maximum number of results
            min_similarity: Minimum similarity score (0-1)
            filters: Optional filters (e.g., {"project_id": "abc"})

        Returns:
            List of matching documents with scores
        """
        if not self._connected:
            await self.connect()

        try:
            collection = self.client.collections.get(self.collection_name)

            # Build query
            query = collection.query.near_vector(
                near_vector=query_vector,
                limit=limit,
                return_metadata=MetadataQuery(distance=True),
            )

            # Apply filters if provided
            if filters:
                # TODO: Implement Weaviate v4 filters
                pass

            results = query.objects

            # Convert results to our format
            documents = []
            for result in results:
                # Convert distance to similarity score (1 - distance for cosine)
                similarity = 1 - result.metadata.distance

                # Only include if meets threshold
                if similarity >= min_similarity:
                    # Parse metadata JSON
                    metadata = json.loads(result.properties.get("metadata_json", "{}"))

                    documents.append(
                        {
                            "content": result.properties.get("content", ""),
                            "metadata": metadata,
                            "similarity_score": similarity,
                        }
                    )

            logger.info(f"Found {len(documents)} documents above threshold {min_similarity}")

            return documents

        except Exception as e:
            logger.error(f"Error searching Weaviate: {e}")
            raise

    async def delete_by_filter(self, filters: dict[str, Any]) -> int:
        """
        Delete documents matching filters.

        Args:
            filters: Filters to match (e.g., {"project_id": "abc"})

        Returns:
            Number of documents deleted
        """
        if not self._connected:
            await self.connect()

        try:
            # collection = self.client.collections.get(self.collection_name)

            # TODO: Implement deletion with Weaviate v4 filters
            logger.warning("Deletion by filter not yet fully implemented")

            return 0

        except Exception as e:
            logger.error(f"Error deleting from Weaviate: {e}")
            raise

    async def get_collection_stats(self) -> dict[str, Any]:
        """Get statistics about the collection."""
        if not self._connected:
            await self.connect()

        try:
            collection = self.client.collections.get(self.collection_name)

            # Get object count
            response = collection.aggregate.over_all(total_count=True)

            return {
                "collection": self.collection_name,
                "object_count": response.total_count,
            }

        except Exception as e:
            logger.error(f"Error getting collection stats: {e}")
            return {"collection": self.collection_name, "object_count": 0}
