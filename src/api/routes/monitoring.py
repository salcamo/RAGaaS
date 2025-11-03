"""Monitoring and metrics API endpoints."""

import logging

from fastapi import APIRouter, HTTPException

from src.monitoring.langsmith import langsmith_monitor
from src.monitoring.metrics import metrics_collector

logger = logging.getLogger(__name__)
router = APIRouter()


@router.get("/metrics")
async def get_metrics():
    """
    Get aggregated metrics.

    Returns:
        Dictionary containing query and ingestion statistics
    """
    try:
        stats = metrics_collector.get_all_stats()
        return {
            "status": "success",
            "data": stats,
        }
    except Exception as e:
        logger.error(f"Error fetching metrics: {e}")
        raise HTTPException(status_code=500, detail="Failed to fetch metrics") from e


@router.get("/metrics/queries")
async def get_query_metrics():
    """
    Get query-specific metrics.

    Returns:
        Query statistics including latency, cache hit rate, etc.
    """
    try:
        stats = metrics_collector.get_query_stats()
        return {
            "status": "success",
            "data": stats,
        }
    except Exception as e:
        logger.error(f"Error fetching query metrics: {e}")
        raise HTTPException(status_code=500, detail="Failed to fetch query metrics") from e


@router.get("/metrics/ingestion")
async def get_ingestion_metrics():
    """
    Get ingestion-specific metrics.

    Returns:
        Ingestion statistics including document count, chunk count, etc.
    """
    try:
        stats = metrics_collector.get_ingestion_stats()
        return {
            "status": "success",
            "data": stats,
        }
    except Exception as e:
        logger.error(f"Error fetching ingestion metrics: {e}")
        raise HTTPException(status_code=500, detail="Failed to fetch ingestion metrics") from e


@router.get("/metrics/langsmith/runs")
async def get_langsmith_runs(limit: int = 100):
    """
    Get recent LangSmith runs.

    Args:
        limit: Maximum number of runs to return (default: 100)

    Returns:
        List of recent LangSmith runs with their metadata
    """
    if not langsmith_monitor.enabled:
        raise HTTPException(status_code=503, detail="LangSmith monitoring is not enabled")

    try:
        runs = langsmith_monitor.get_project_runs(limit=limit)
        return {
            "status": "success",
            "count": len(runs),
            "data": runs,
        }
    except Exception as e:
        logger.error(f"Error fetching LangSmith runs: {e}")
        raise HTTPException(status_code=500, detail="Failed to fetch LangSmith runs") from e


@router.get("/health/metrics")
async def metrics_health():
    """
    Check metrics collection health.

    Returns:
        Health status of metrics collection
    """
    query_count = len(metrics_collector.query_metrics)
    ingestion_count = len(metrics_collector.ingestion_metrics)

    return {
        "status": "healthy",
        "metrics_collection": "active",
        "query_metrics_collected": query_count,
        "ingestion_metrics_collected": ingestion_count,
        "langsmith_enabled": langsmith_monitor.enabled,
        "langsmith_project": (
            langsmith_monitor.client.info()["project"] if langsmith_monitor.enabled else None
        ),
    }
