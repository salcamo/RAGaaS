"""Query API endpoints for RAG."""

import logging
import time
from typing import Any

from fastapi import APIRouter, HTTPException, status
from fastapi.responses import StreamingResponse

from src.api.models import QueryRequest, QueryResponse
from src.config import get_settings
from src.embeddings.providers import EmbeddingService
from src.monitoring.langsmith import trace
from src.monitoring.metrics import QueryMetrics, metrics_collector
from src.retrieval.rag import RAGChain
from src.retrieval.retriever import SemanticRetriever
from src.vector_store.weaviate_client import WeaviateClient

logger = logging.getLogger(__name__)
settings = get_settings()

router = APIRouter()


async def _get_rag_chain() -> RAGChain:
    """
    Get initialized RAG chain.

    Returns:
        RAGChain instance
    """
    # Initialize components
    weaviate_client = WeaviateClient()
    await weaviate_client.connect()

    embedding_service = EmbeddingService()

    retriever = SemanticRetriever(
        weaviate_client=weaviate_client,
        embedding_service=embedding_service,
    )

    rag_chain = RAGChain(retriever=retriever)

    return rag_chain


@router.post("/query", response_model=QueryResponse)
@trace(name="query_documents", tags=["query", "rag", "api"])
async def query_documents(request: QueryRequest) -> QueryResponse:
    """
    Query documents using RAG.

    This endpoint:
    1. Embeds the query
    2. Retrieves relevant document chunks
    3. Generates an answer using LLM
    4. Returns answer with sources

    Args:
        request: Query request with parameters

    Returns:
        RAG response with answer and sources
    """
    logger.info(f"Received query: {request.query[:100]}...")

    # Initialize metrics
    start_time = time.time()
    query_metrics = QueryMetrics(query=request.query)

    try:
        # Get RAG chain
        rag_chain = await _get_rag_chain()

        # Build filters if project_id provided
        filters = None
        if request.project_id:
            filters = {"project_id": request.project_id}

        # Generate response
        result = await rag_chain.generate(
            query=request.query,
            top_k=request.top_k,
            similarity_threshold=request.similarity_threshold,
            filters=filters,
        )

        # Format response
        response = QueryResponse(
            query=request.query,
            answer=result["answer"],
            sources=result["sources"],
            cached=result.get("cached", False),
            latency_ms=result["latency_ms"],
            token_count=result.get("token_count"),
        )

        # Record metrics
        query_metrics.latency_ms = (time.time() - start_time) * 1000
        query_metrics.retrieval_latency_ms = result.get("retrieval_latency_ms", 0)
        query_metrics.generation_latency_ms = result.get("generation_latency_ms", 0)
        query_metrics.documents_retrieved = len(result["sources"])
        query_metrics.tokens_used = result.get("token_count", 0)
        query_metrics.cached = result.get("cached", False)
        query_metrics.cost_usd = result.get("cost_usd", 0.0)
        metrics_collector.record_query(query_metrics)

        logger.info(f"Query completed in {response.latency_ms:.2f}ms")

        return response

    except Exception as e:
        logger.error(f"Error processing query: {e}")
        # Record error metrics
        query_metrics.latency_ms = (time.time() - start_time) * 1000
        query_metrics.error = str(e)
        metrics_collector.record_query(query_metrics)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Error processing query: {str(e)}",
        ) from e


@router.post("/query/stream")
@trace(name="query_documents_stream", tags=["query", "rag", "stream", "api"])
async def query_documents_stream(request: QueryRequest):
    """
    Query documents with streaming response.

    Args:
        request: Query request with parameters

    Returns:
        Streaming text response
    """
    logger.info(f"Received streaming query: {request.query[:100]}...")

    try:
        # Get RAG chain
        rag_chain = await _get_rag_chain()

        # Build filters
        filters = None
        if request.project_id:
            filters = {"project_id": request.project_id}

        # Stream response
        async def generate():
            async for chunk in rag_chain.generate_stream(
                query=request.query,
                top_k=request.top_k,
                similarity_threshold=request.similarity_threshold,
                filters=filters,
            ):
                yield chunk

        return StreamingResponse(generate(), media_type="text/plain")

    except Exception as e:
        logger.error(f"Error streaming query: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Error processing query: {str(e)}",
        ) from e


@router.get("/search")
@trace(name="search_documents", tags=["search", "retrieval", "api"])
async def search_documents(
    query: str,
    top_k: int = 5,
    similarity_threshold: float = 0.7,
    project_id: str | None = None,
) -> dict[str, Any]:
    """
    Search for relevant documents without generation.

    Useful for debugging or building custom RAG chains.

    Args:
        query: Search query
        top_k: Number of results
        similarity_threshold: Minimum similarity score
        project_id: Optional project filter

    Returns:
        List of relevant documents
    """
    logger.info(f"Received search query: {query[:100]}...")

    start_time = time.time()

    try:
        # Initialize components
        weaviate_client = WeaviateClient()
        await weaviate_client.connect()

        embedding_service = EmbeddingService()

        retriever = SemanticRetriever(
            weaviate_client=weaviate_client,
            embedding_service=embedding_service,
        )

        # Build filters
        filters = None
        if project_id:
            filters = {"project_id": project_id}

        # Retrieve documents
        documents = await retriever.retrieve(
            query=query,
            top_k=top_k,
            similarity_threshold=similarity_threshold,
            filters=filters,
        )

        await weaviate_client.disconnect()

        # Log search metrics
        search_latency = (time.time() - start_time) * 1000
        logger.info(f"Search completed: {len(documents)} docs in {search_latency:.2f}ms")

        return {
            "query": query,
            "documents": documents,
            "count": len(documents),
            "latency_ms": search_latency,
        }

    except Exception as e:
        logger.error(f"Error searching: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Error searching documents: {str(e)}",
        ) from e
