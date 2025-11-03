"""Tests for monitoring functionality."""

import pytest
from datetime import datetime
from unittest.mock import MagicMock, patch

from src.monitoring.metrics import (
    IngestionMetrics,
    MetricsCollector,
    QueryMetrics,
    Timer,
)
from src.monitoring.langsmith import LangSmithMonitor


class TestQueryMetrics:
    """Test QueryMetrics dataclass."""

    def test_query_metrics_creation(self):
        """Test creating query metrics."""
        metrics = QueryMetrics(
            query="test query",
            latency_ms=100.5,
            documents_retrieved=5,
            tokens_used=150,
            cached=False,
        )

        assert metrics.query == "test query"
        assert metrics.latency_ms == 100.5
        assert metrics.documents_retrieved == 5
        assert metrics.cached is False
        assert isinstance(metrics.timestamp, datetime)

    def test_query_metrics_with_error(self):
        """Test query metrics with error."""
        metrics = QueryMetrics(
            query="failing query",
            error="Connection timeout",
        )

        assert metrics.error == "Connection timeout"
        assert metrics.query == "failing query"


class TestIngestionMetrics:
    """Test IngestionMetrics dataclass."""

    def test_ingestion_metrics_creation(self):
        """Test creating ingestion metrics."""
        metrics = IngestionMetrics(
            filename="test.pdf",
            document_id="doc123",
            file_size_bytes=1024,
            chunk_count=10,
            embedding_provider="openai",
            success=True,
        )

        assert metrics.filename == "test.pdf"
        assert metrics.document_id == "doc123"
        assert metrics.file_size_bytes == 1024
        assert metrics.chunk_count == 10
        assert metrics.success is True
        assert isinstance(metrics.timestamp, datetime)


class TestMetricsCollector:
    """Test MetricsCollector class."""

    @pytest.fixture
    def collector(self):
        """Create a fresh metrics collector."""
        return MetricsCollector(max_history=100)

    def test_record_query_metrics(self, collector):
        """Test recording query metrics."""
        metrics = QueryMetrics(
            query="test",
            latency_ms=50.0,
            documents_retrieved=3,
        )

        collector.record_query(metrics)

        assert len(collector.query_metrics) == 1
        assert collector.query_metrics[0].query == "test"

    def test_record_ingestion_metrics(self, collector):
        """Test recording ingestion metrics."""
        metrics = IngestionMetrics(
            filename="test.pdf",
            document_id="123",
            chunk_count=5,
        )

        collector.record_ingestion(metrics)

        assert len(collector.ingestion_metrics) == 1
        assert collector.ingestion_metrics[0].filename == "test.pdf"

    def test_max_history_limit(self, collector):
        """Test that max history is enforced."""
        collector.max_history = 10

        # Add more than max_history
        for i in range(15):
            metrics = QueryMetrics(query=f"query{i}", latency_ms=float(i))
            collector.record_query(metrics)

        assert len(collector.query_metrics) == 10
        # Should keep most recent
        assert collector.query_metrics[-1].query == "query14"

    def test_get_query_stats_empty(self, collector):
        """Test get_query_stats with no data."""
        stats = collector.get_query_stats()

        assert stats["total_queries"] == 0
        assert stats["avg_latency_ms"] == 0
        assert stats["cache_hit_rate"] == 0

    def test_get_query_stats(self, collector):
        """Test get_query_stats with data."""
        # Add some metrics
        for i in range(10):
            metrics = QueryMetrics(
                query=f"query{i}",
                latency_ms=float(i * 10),
                cached=(i % 2 == 0),  # 50% cache hit
                cost_usd=0.01,
            )
            collector.record_query(metrics)

        stats = collector.get_query_stats()

        assert stats["total_queries"] == 10
        assert stats["avg_latency_ms"] > 0
        assert stats["cache_hit_rate"] == 0.5
        assert "p50_latency_ms" in stats
        assert "p95_latency_ms" in stats
        assert "p99_latency_ms" in stats
        assert stats["total_cost_usd"] == 0.1

    def test_get_ingestion_stats_empty(self, collector):
        """Test get_ingestion_stats with no data."""
        stats = collector.get_ingestion_stats()

        assert stats["total_documents"] == 0
        assert stats["total_chunks"] == 0

    def test_get_ingestion_stats(self, collector):
        """Test get_ingestion_stats with data."""
        for i in range(5):
            metrics = IngestionMetrics(
                filename=f"doc{i}.pdf",
                document_id=f"id{i}",
                chunk_count=10,
                total_latency_ms=100.0,
                success=True,
            )
            collector.record_ingestion(metrics)

        stats = collector.get_ingestion_stats()

        assert stats["total_documents"] == 5
        assert stats["total_chunks"] == 50
        assert stats["avg_chunks_per_doc"] == 10.0
        assert stats["success_rate"] == 1.0

    def test_get_all_stats(self, collector):
        """Test get_all_stats returns both query and ingestion."""
        query_metrics = QueryMetrics(query="test", latency_ms=50.0)
        ingestion_metrics = IngestionMetrics(
            filename="test.pdf", document_id="123", chunk_count=5
        )

        collector.record_query(query_metrics)
        collector.record_ingestion(ingestion_metrics)

        all_stats = collector.get_all_stats()

        assert "query" in all_stats
        assert "ingestion" in all_stats
        assert "timestamp" in all_stats
        assert all_stats["query"]["total_queries"] == 1
        assert all_stats["ingestion"]["total_documents"] == 1


class TestTimer:
    """Test Timer context manager."""

    def test_timer_basic(self):
        """Test basic timer functionality."""
        import time

        with Timer("test_operation") as timer:
            time.sleep(0.01)  # Sleep for 10ms

        assert timer.elapsed_ms > 10
        assert timer.elapsed_ms < 50  # Should be less than 50ms

    def test_timer_name(self):
        """Test timer stores name."""
        with Timer("custom_name") as timer:
            pass

        assert timer.name == "custom_name"


class TestLangSmithMonitor:
    """Test LangSmithMonitor class."""

    @pytest.fixture
    def mock_langsmith_client(self):
        """Mock LangSmith client."""
        with patch("src.monitoring.langsmith.Client") as mock:
            mock_instance = MagicMock()
            mock.return_value = mock_instance
            yield mock_instance

    def test_monitor_disabled_by_default(self):
        """Test monitor is disabled when tracing is off."""
        with patch("src.monitoring.langsmith.settings") as mock_settings:
            mock_settings.langchain_tracing_v2 = False

            monitor = LangSmithMonitor()

            assert monitor.enabled is False
            assert monitor.client is None

    def test_monitor_enabled(self, mock_langsmith_client):
        """Test monitor is enabled when tracing is on."""
        with patch("src.monitoring.langsmith.settings") as mock_settings:
            mock_settings.langchain_tracing_v2 = True
            mock_settings.langchain_api_key = "test-key"
            mock_settings.langchain_project = "test-project"

            monitor = LangSmithMonitor()

            assert monitor.enabled is True
            assert monitor.client is not None

    def test_trace_decorator_disabled(self):
        """Test trace decorator returns function unchanged when disabled."""
        monitor = LangSmithMonitor()
        monitor.enabled = False

        @monitor.trace(name="test_function")
        def test_func():
            return "result"

        result = test_func()
        assert result == "result"

    def test_log_feedback_disabled(self):
        """Test log_feedback does nothing when disabled."""
        monitor = LangSmithMonitor()
        monitor.enabled = False

        # Should not raise any errors
        monitor.log_feedback(run_id="test-run", score=0.9, comment="Good")

    def test_get_project_runs_disabled(self):
        """Test get_project_runs returns empty list when disabled."""
        monitor = LangSmithMonitor()
        monitor.enabled = False

        runs = monitor.get_project_runs(limit=10)

        assert runs == []

    def test_get_project_runs_enabled(self, mock_langsmith_client):
        """Test get_project_runs returns formatted runs."""
        with patch("src.monitoring.langsmith.settings") as mock_settings:
            mock_settings.langchain_tracing_v2 = True
            mock_settings.langchain_api_key = "test-key"
            mock_settings.langchain_project = "test-project"

            # Mock run data
            mock_run = MagicMock()
            mock_run.id = "run-123"
            mock_run.name = "test_run"
            mock_run.start_time = datetime.now()
            mock_run.end_time = datetime.now()
            mock_run.status = "success"
            mock_run.error = None
            mock_run.tags = ["test"]

            mock_langsmith_client.list_runs.return_value = [mock_run]

            monitor = LangSmithMonitor()
            runs = monitor.get_project_runs(limit=10)

            assert len(runs) == 1
            assert runs[0]["name"] == "test_run"
            assert runs[0]["status"] == "success"

