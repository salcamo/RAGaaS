"""Weaviate schema definitions."""

import logging
from typing import Any

from weaviate.classes.config import Configure, DataType, Property, VectorDistances

logger = logging.getLogger(__name__)


class WeaviateSchema:
    """Manages Weaviate collection schemas."""

    @staticmethod
    def get_document_schema(
        collection_name: str = "Document",
        embedding_dimensions: int = 1536,
    ) -> dict[str, Any]:
        """
        Get schema for document collection.

        Args:
            collection_name: Name of the collection
            embedding_dimensions: Dimensions of the embedding vectors

        Returns:
            Schema dictionary for Weaviate v4
        """
        schema = {
            "name": collection_name,
            "description": "RAG document chunks with embeddings",
            "properties": [
                Property(
                    name="content",
                    data_type=DataType.TEXT,
                    description="The document chunk content",
                ),
                Property(
                    name="filename",
                    data_type=DataType.TEXT,
                    description="Original filename",
                    skip_vectorization=True,
                ),
                Property(
                    name="document_type",
                    data_type=DataType.TEXT,
                    description="Document type (pdf, docx, html, etc)",
                    skip_vectorization=True,
                ),
                Property(
                    name="chunk_index",
                    data_type=DataType.INT,
                    description="Index of chunk in document",
                    skip_vectorization=True,
                ),
                Property(
                    name="chunk_count",
                    data_type=DataType.INT,
                    description="Total number of chunks in document",
                    skip_vectorization=True,
                ),
                Property(
                    name="page_number",
                    data_type=DataType.INT,
                    description="Page number (for PDFs)",
                    skip_vectorization=True,
                ),
                Property(
                    name="project_id",
                    data_type=DataType.TEXT,
                    description="Project identifier for multi-tenancy",
                    skip_vectorization=True,
                ),
                Property(
                    name="user_id",
                    data_type=DataType.TEXT,
                    description="User identifier",
                    skip_vectorization=True,
                ),
                Property(
                    name="embedding_model",
                    data_type=DataType.TEXT,
                    description="Model used for embeddings",
                    skip_vectorization=True,
                ),
                Property(
                    name="metadata_json",
                    data_type=DataType.TEXT,
                    description="Additional metadata as JSON string",
                    skip_vectorization=True,
                ),
            ],
            "vectorizer_config": Configure.Vectorizer.none(),  # We provide our own vectors
            "vector_index_config": Configure.VectorIndex.hnsw(
                distance_metric=VectorDistances.COSINE,
                ef_construction=128,
                max_connections=64,
            ),
        }

        logger.info(
            f"Generated schema for collection '{collection_name}' "
            f"with {embedding_dimensions} dimensions"
        )

        return schema

    @staticmethod
    def validate_schema(schema: dict[str, Any]) -> bool:
        """
        Validate a schema definition.

        Args:
            schema: Schema dictionary to validate

        Returns:
            True if valid, False otherwise
        """
        required_keys = ["name", "properties"]

        for key in required_keys:
            if key not in schema:
                logger.error(f"Schema missing required key: {key}")
                return False

        if not isinstance(schema["properties"], list):
            logger.error("Schema properties must be a list")
            return False

        if not schema["properties"]:
            logger.error("Schema must have at least one property")
            return False

        return True

