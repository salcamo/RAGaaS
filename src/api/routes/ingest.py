"""Document ingestion API endpoints."""

import logging
import time
import uuid
from pathlib import Path
from typing import Any

from fastapi import APIRouter, File, Form, HTTPException, UploadFile, status

from src.api.models import DocumentUploadResponse, EmbeddingProvider
from src.config import get_settings
from src.embeddings.batch import BatchEmbedder
from src.embeddings.providers import EmbeddingService
from src.ingestion.pipeline import DocumentIngestionPipeline
from src.monitoring.langsmith import trace
from src.monitoring.metrics import IngestionMetrics, metrics_collector
from src.vector_store.weaviate_client import WeaviateClient

logger = logging.getLogger(__name__)
settings = get_settings()

router = APIRouter()

# Global instances (in production, these would be dependency-injected)
_upload_dir = Path(settings.upload_dir)
_upload_dir.mkdir(parents=True, exist_ok=True)


@router.post("/documents/upload", response_model=DocumentUploadResponse)
@trace(name="document_upload", tags=["ingestion", "api"])
async def upload_document(
    file: UploadFile = File(...),
    project_id: str | None = Form(None),
    user_id: str | None = Form(None),
    embedding_provider: str = Form(default=settings.default_embedding_model),
) -> DocumentUploadResponse:
    """
    Upload and process a document.

    This endpoint:
    1. Validates the uploaded file
    2. Saves it temporarily
    3. Processes it (load, chunk)
    4. Generates embeddings
    5. Stores in vector database

    Args:
        file: Document file to upload
        project_id: Optional project identifier
        user_id: Optional user identifier
        embedding_provider: Embedding provider to use

    Returns:
        Upload response with document ID and statistics
    """
    logger.info(f"Received upload request for file: {file.filename}")

    # Initialize metrics tracking
    start_time = time.time()
    ingestion_metrics = IngestionMetrics(
        filename=file.filename,
        document_id="",
        file_size_bytes=0,
        embedding_provider=embedding_provider,
    )

    try:
        # Validate file extension
        file_extension = Path(file.filename).suffix.lower().lstrip(".")
        if file_extension not in settings.allowed_extensions_list:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"File type '.{file_extension}' not allowed. "
                f"Allowed types: {', '.join(settings.allowed_extensions_list)}",
            )

        # Generate unique document ID
        document_id = str(uuid.uuid4())
        ingestion_metrics.document_id = document_id

        # Save uploaded file temporarily
        file_path = _upload_dir / f"{document_id}_{file.filename}"
        content = await file.read()
        ingestion_metrics.file_size_bytes = len(content)

        if len(content) > settings.max_upload_size_bytes:
            raise HTTPException(
                status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
                detail=f"File too large. Maximum size: {settings.max_upload_size_mb}MB",
            )

        with open(file_path, "wb") as f:
            f.write(content)

        logger.info(f"Saved file to: {file_path}")

        # Process document
        pipeline = DocumentIngestionPipeline()

        additional_metadata = {
            "document_id": document_id,
            "project_id": project_id,
            "user_id": user_id,
        }

        chunks = await pipeline.process_document(
            file_path=file_path,
            additional_metadata=additional_metadata,
        )

        if not chunks:
            file_path.unlink()  # Clean up
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="No content could be extracted from the document",
            )

        logger.info(f"Document processed into {len(chunks)} chunks")
        ingestion_metrics.chunk_count = len(chunks)

        # Generate embeddings
        embedding_start = time.time()
        embedding_service = EmbeddingService(provider=embedding_provider)
        batch_embedder = BatchEmbedder(
            embedding_service=embedding_service,
            batch_size=settings.weaviate_batch_size,
        )

        embedded_chunks = await batch_embedder.embed_chunks(chunks)
        ingestion_metrics.embedding_latency_ms = (time.time() - embedding_start) * 1000

        # Store in Weaviate
        weaviate_client = WeaviateClient()
        await weaviate_client.connect()

        await weaviate_client.ensure_collection(
            embedding_dimensions=embedding_service.get_dimensions()
        )

        await weaviate_client.add_documents(embedded_chunks)

        await weaviate_client.disconnect()

        # Clean up temporary file
        file_path.unlink()

        # Record metrics
        ingestion_metrics.total_latency_ms = (time.time() - start_time) * 1000
        ingestion_metrics.success = True
        metrics_collector.record_ingestion(ingestion_metrics)

        logger.info(f"Successfully processed document {document_id}")

        return DocumentUploadResponse(
            document_id=document_id,
            filename=file.filename,
            chunk_count=len(embedded_chunks),
            embedding_provider=EmbeddingProvider(embedding_provider),
            status="success",
            message=f"Document uploaded and processed successfully. Created {len(embedded_chunks)} chunks.",
        )

    except HTTPException:
        # Record metrics for HTTP errors
        ingestion_metrics.success = False
        ingestion_metrics.error = "Validation error"
        ingestion_metrics.total_latency_ms = (time.time() - start_time) * 1000
        metrics_collector.record_ingestion(ingestion_metrics)
        raise
    except Exception as e:
        logger.error(f"Error processing upload: {e}")
        # Record metrics for errors
        ingestion_metrics.success = False
        ingestion_metrics.error = str(e)
        ingestion_metrics.total_latency_ms = (time.time() - start_time) * 1000
        metrics_collector.record_ingestion(ingestion_metrics)
        # Clean up on error
        if file_path.exists():
            file_path.unlink()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Error processing document: {str(e)}",
        ) from e


@router.delete("/documents/{document_id}")
async def delete_document(document_id: str) -> dict[str, Any]:
    """
    Delete a document and its chunks.

    Args:
        document_id: Document ID to delete

    Returns:
        Deletion confirmation
    """
    try:
        weaviate_client = WeaviateClient()
        await weaviate_client.connect()

        deleted_count = await weaviate_client.delete_by_filter(filters={"document_id": document_id})

        await weaviate_client.disconnect()

        return {
            "status": "success",
            "document_id": document_id,
            "chunks_deleted": deleted_count,
            "message": f"Deleted {deleted_count} chunks",
        }

    except Exception as e:
        logger.error(f"Error deleting document: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Error deleting document: {str(e)}",
        ) from e


@router.get("/documents/stats")
async def get_document_stats() -> dict[str, Any]:
    """
    Get document statistics from vector store.

    Returns:
        Statistics about stored documents
    """
    try:
        weaviate_client = WeaviateClient()
        await weaviate_client.connect()

        stats = await weaviate_client.get_collection_stats()

        await weaviate_client.disconnect()

        return stats

    except Exception as e:
        logger.error(f"Error getting stats: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Error retrieving statistics: {str(e)}",
        ) from e
