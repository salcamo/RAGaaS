"""Custom metrics tracking for RAG system."""

import logging
import time
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any

logger = logging.getLogger(__name__)


@dataclass
class QueryMetrics:
    """Metrics for a single query."""

    query: str
    timestamp: datetime = field(default_factory=datetime.utcnow)
    latency_ms: float = 0.0
    retrieval_latency_ms: float = 0.0
    generation_latency_ms: float = 0.0
    documents_retrieved: int = 0
    tokens_used: int = 0
    cost_usd: float = 0.0
    cached: bool = False
    error: str | None = None


@dataclass
class IngestionMetrics:
    """Metrics for document ingestion."""

    filename: str
    document_id: str
    timestamp: datetime = field(default_factory=datetime.utcnow)
    file_size_bytes: int = 0
    chunk_count: int = 0
    embedding_latency_ms: float = 0.0
    total_latency_ms: float = 0.0
    embedding_provider: str = ""
    success: bool = True
    error: str | None = None


class MetricsCollector:
    """Collects and aggregates metrics."""

    def __init__(self, max_history: int = 1000):
        """
        Initialize metrics collector.

        Args:
            max_history: Maximum number of metrics to keep in memory
        """
        self.max_history = max_history
        self.query_metrics: list[QueryMetrics] = []
        self.ingestion_metrics: list[IngestionMetrics] = []

    def record_query(self, metrics: QueryMetrics) -> None:
        """
        Record query metrics.

        Args:
            metrics: Query metrics to record
        """
        self.query_metrics.append(metrics)

        # Keep only recent history
        if len(self.query_metrics) > self.max_history:
            self.query_metrics = self.query_metrics[-self.max_history :]

        logger.info(
            f"Query metrics: latency={metrics.latency_ms:.2f}ms, "
            f"docs={metrics.documents_retrieved}, cached={metrics.cached}"
        )

    def record_ingestion(self, metrics: IngestionMetrics) -> None:
        """
        Record ingestion metrics.

        Args:
            metrics: Ingestion metrics to record
        """
        self.ingestion_metrics.append(metrics)

        if len(self.ingestion_metrics) > self.max_history:
            self.ingestion_metrics = self.ingestion_metrics[-self.max_history :]

        logger.info(
            f"Ingestion metrics: file={metrics.filename}, "
            f"chunks={metrics.chunk_count}, latency={metrics.total_latency_ms:.2f}ms"
        )

    def get_query_stats(self) -> dict[str, Any]:
        """Get aggregated query statistics."""
        if not self.query_metrics:
            return {
                "total_queries": 0,
                "avg_latency_ms": 0,
                "cache_hit_rate": 0,
            }

        total = len(self.query_metrics)
        avg_latency = sum(m.latency_ms for m in self.query_metrics) / total
        cached_count = sum(1 for m in self.query_metrics if m.cached)
        cache_hit_rate = cached_count / total
        error_count = sum(1 for m in self.query_metrics if m.error)

        # Calculate percentiles
        latencies = sorted(m.latency_ms for m in self.query_metrics)
        p50 = latencies[int(len(latencies) * 0.5)]
        p95 = latencies[int(len(latencies) * 0.95)]
        p99 = latencies[int(len(latencies) * 0.99)]

        total_cost = sum(m.cost_usd for m in self.query_metrics)

        return {
            "total_queries": total,
            "avg_latency_ms": round(avg_latency, 2),
            "p50_latency_ms": round(p50, 2),
            "p95_latency_ms": round(p95, 2),
            "p99_latency_ms": round(p99, 2),
            "cache_hit_rate": round(cache_hit_rate, 2),
            "error_rate": round(error_count / total, 2),
            "total_cost_usd": round(total_cost, 4),
        }

    def get_ingestion_stats(self) -> dict[str, Any]:
        """Get aggregated ingestion statistics."""
        if not self.ingestion_metrics:
            return {
                "total_documents": 0,
                "total_chunks": 0,
                "avg_latency_ms": 0,
            }

        total = len(self.ingestion_metrics)
        total_chunks = sum(m.chunk_count for m in self.ingestion_metrics)
        avg_latency = sum(m.total_latency_ms for m in self.ingestion_metrics) / total
        success_count = sum(1 for m in self.ingestion_metrics if m.success)

        return {
            "total_documents": total,
            "total_chunks": total_chunks,
            "avg_chunks_per_doc": round(total_chunks / total, 1),
            "avg_latency_ms": round(avg_latency, 2),
            "success_rate": round(success_count / total, 2),
        }

    def get_all_stats(self) -> dict[str, Any]:
        """Get all statistics."""
        return {
            "query": self.get_query_stats(),
            "ingestion": self.get_ingestion_stats(),
            "timestamp": datetime.utcnow().isoformat(),
        }


# Global metrics collector
metrics_collector = MetricsCollector()


class Timer:
    """Context manager for timing operations."""

    def __init__(self, name: str = "operation"):
        """Initialize timer."""
        self.name = name
        self.start_time = None
        self.elapsed_ms = 0

    def __enter__(self):
        """Start timer."""
        self.start_time = time.time()
        return self

    def __exit__(self, *args):
        """Stop timer."""
        self.elapsed_ms = (time.time() - self.start_time) * 1000
        logger.debug(f"{self.name} took {self.elapsed_ms:.2f}ms")

