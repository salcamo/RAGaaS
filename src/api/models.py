"""Pydantic models for API request/response."""

from datetime import datetime
from enum import Enum
from typing import Any, Optional

from pydantic import BaseModel, Field


class EmbeddingProvider(str, Enum):
    """Supported embedding providers."""

    OPENAI = "openai"
    COHERE = "cohere"
    SENTENCE_TRANSFORMERS = "sentence-transformers"


class LLMProvider(str, Enum):
    """Supported LLM providers."""

    OPENAI = "openai"
    ANTHROPIC = "anthropic"


class DocumentType(str, Enum):
    """Supported document types."""

    PDF = "pdf"
    DOCX = "docx"
    HTML = "html"
    TXT = "txt"
    MARKDOWN = "md"


class DocumentMetadata(BaseModel):
    """Document metadata."""

    filename: str
    document_type: DocumentType
    page_count: Optional[int] = None
    upload_timestamp: datetime
    user_id: Optional[str] = None
    project_id: Optional[str] = None
    custom_metadata: dict[str, Any] = Field(default_factory=dict)


class DocumentUploadResponse(BaseModel):
    """Response for document upload."""

    document_id: str
    filename: str
    chunk_count: int
    embedding_provider: EmbeddingProvider
    status: str
    message: str


class QueryRequest(BaseModel):
    """Request model for RAG queries."""

    query: str = Field(..., min_length=1, max_length=1000, description="The query to search for")
    top_k: int = Field(default=5, ge=1, le=20, description="Number of results to return")
    similarity_threshold: float = Field(
        default=0.7, ge=0.0, le=1.0, description="Minimum similarity threshold"
    )
    use_cache: bool = Field(default=True, description="Whether to use semantic caching")
    stream: bool = Field(default=False, description="Stream the response")
    project_id: Optional[str] = Field(default=None, description="Filter by project ID")


class SourceDocument(BaseModel):
    """Source document for RAG response."""

    content: str
    metadata: dict[str, Any]
    similarity_score: float


class QueryResponse(BaseModel):
    """Response model for RAG queries."""

    query: str
    answer: str
    sources: list[SourceDocument]
    cached: bool = Field(default=False, description="Whether response was served from cache")
    latency_ms: float
    token_count: Optional[int] = None
    cost_usd: Optional[float] = None


class ErrorResponse(BaseModel):
    """Error response model."""

    error: str
    detail: Optional[str] = None
    timestamp: datetime = Field(default_factory=datetime.utcnow)

