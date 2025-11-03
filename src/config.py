"""Application configuration using Pydantic Settings."""

from functools import lru_cache
from typing import Literal

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application settings loaded from environment variables."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    # API Configuration
    api_host: str = Field(default="0.0.0.0", description="API host")
    api_port: int = Field(default=8000, description="API port")
    api_reload: bool = Field(default=False, description="Enable auto-reload")
    environment: Literal["development", "staging", "production"] = Field(
        default="development", description="Environment"
    )

    # Security
    secret_key: str = Field(..., description="Secret key for JWT encoding")
    jwt_algorithm: str = Field(default="HS256", description="JWT algorithm")
    jwt_expiration_minutes: int = Field(
        default=10080, description="JWT expiration in minutes (default: 1 week)"
    )

    # LLM API Keys
    openai_api_key: str = Field(..., description="OpenAI API key")
    anthropic_api_key: str = Field(default="", description="Anthropic API key")
    cohere_api_key: str = Field(default="", description="Cohere API key")

    # LangSmith (Monitoring)
    langchain_tracing_v2: bool = Field(default=False, description="Enable LangSmith tracing")
    langchain_api_key: str = Field(default="", description="LangSmith API key")
    langchain_project: str = Field(default="ragaas", description="LangSmith project name")

    # Vector Database (Weaviate)
    weaviate_url: str = Field(default="http://localhost:8080", description="Weaviate URL")
    weaviate_api_key: str = Field(default="", description="Weaviate API key (if auth enabled)")
    weaviate_batch_size: int = Field(default=100, description="Batch size for Weaviate uploads")

    # Redis (Caching)
    redis_url: str = Field(default="redis://localhost:6379/0", description="Redis connection URL")
    cache_ttl_seconds: int = Field(default=3600, description="Cache TTL in seconds")
    semantic_cache_threshold: float = Field(
        default=0.95, description="Similarity threshold for semantic cache hits"
    )

    # Embedding Configuration
    default_embedding_model: Literal["openai", "cohere", "sentence-transformers"] = Field(
        default="openai", description="Default embedding provider"
    )
    openai_embedding_model: str = Field(
        default="text-embedding-3-small", description="OpenAI embedding model"
    )
    cohere_embedding_model: str = Field(
        default="embed-english-v3.0", description="Cohere embedding model"
    )

    # LLM Configuration
    default_llm_provider: Literal["openai", "anthropic"] = Field(
        default="openai", description="Default LLM provider"
    )
    openai_model: str = Field(default="gpt-4o", description="OpenAI model name")
    anthropic_model: str = Field(
        default="claude-3-5-sonnet-20241022", description="Anthropic model name"
    )
    llm_temperature: float = Field(default=0.7, description="LLM temperature")
    llm_max_tokens: int = Field(default=1000, description="Maximum tokens for LLM responses")

    # RAG Configuration
    chunk_size: int = Field(default=1000, description="Text chunk size in characters")
    chunk_overlap: int = Field(default=200, description="Overlap between chunks")
    top_k_results: int = Field(default=5, description="Number of results to retrieve")
    similarity_threshold: float = Field(
        default=0.7, description="Minimum similarity score for retrieval"
    )

    # Rate Limiting
    rate_limit_per_minute: int = Field(default=10, description="Requests per minute per user")
    rate_limit_burst: int = Field(default=20, description="Burst allowance for rate limiting")

    # File Upload
    upload_dir: str = Field(default="/app/uploads", description="Upload directory path")
    max_upload_size_mb: int = Field(default=50, description="Maximum upload size in MB")
    allowed_extensions: str = Field(
        default="pdf,docx,html,txt,md", description="Allowed file extensions (comma-separated)"
    )

    # Logging
    log_level: Literal["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"] = Field(
        default="INFO", description="Logging level"
    )

    @property
    def allowed_extensions_list(self) -> list[str]:
        """Return allowed extensions as a list."""
        return [ext.strip().lower() for ext in self.allowed_extensions.split(",")]

    @property
    def max_upload_size_bytes(self) -> int:
        """Return max upload size in bytes."""
        return self.max_upload_size_mb * 1024 * 1024

    @property
    def is_production(self) -> bool:
        """Check if running in production."""
        return self.environment == "production"


@lru_cache
def get_settings() -> Settings:
    """Get cached settings instance."""
    return Settings()
