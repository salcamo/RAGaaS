"""Health check endpoints."""

import logging
from typing import Any

from fastapi import APIRouter, HTTPException, status

logger = logging.getLogger(__name__)

router = APIRouter()


@router.get("/health", status_code=status.HTTP_200_OK)
async def health_check() -> dict[str, Any]:
    """
    Health check endpoint.
    
    Returns basic health status of the service.
    """
    return {
        "status": "healthy",
        "service": "ragaas",
    }


@router.get("/health/ready", status_code=status.HTTP_200_OK)
async def readiness_check() -> dict[str, Any]:
    """
    Readiness check endpoint.
    
    Checks if all dependencies (Weaviate, Redis) are accessible.
    """
    checks = {
        "api": "ready",
        "weaviate": "unknown",
        "redis": "unknown",
    }
    
    # TODO: Add actual connectivity checks for Weaviate and Redis
    # For now, just return the basic structure
    
    all_ready = all(status in ["ready", "healthy"] for status in checks.values())
    
    if not all_ready:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail={"status": "not ready", "checks": checks},
        )
    
    return {
        "status": "ready",
        "checks": checks,
    }


@router.get("/health/live", status_code=status.HTTP_200_OK)
async def liveness_check() -> dict[str, str]:
    """
    Liveness check endpoint.
    
    Simple check to verify the service is running.
    """
    return {"status": "alive"}

