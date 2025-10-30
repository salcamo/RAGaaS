"""LangSmith integration for LLM observability."""

import logging
import os
from functools import wraps
from typing import Any, Callable

from langsmith import Client

from src.config import get_settings

logger = logging.getLogger(__name__)
settings = get_settings()


class LangSmithMonitor:
    """Manages LangSmith tracing and monitoring."""

    def __init__(self):
        """Initialize LangSmith monitor."""
        self.enabled = settings.langchain_tracing_v2

        if self.enabled:
            # Set environment variables for LangChain
            os.environ["LANGCHAIN_TRACING_V2"] = "true"
            os.environ["LANGCHAIN_API_KEY"] = settings.langchain_api_key
            os.environ["LANGCHAIN_PROJECT"] = settings.langchain_project

            try:
                self.client = Client()
                logger.info(
                    f"LangSmith tracing enabled for project: {settings.langchain_project}"
                )
            except Exception as e:
                logger.error(f"Failed to initialize LangSmith client: {e}")
                self.enabled = False
                self.client = None
        else:
            self.client = None
            logger.info("LangSmith tracing disabled")

    def trace(
        self,
        name: str,
        tags: list[str] | None = None,
        metadata: dict[str, Any] | None = None,
    ):
        """
        Decorator for tracing functions with LangSmith.

        Args:
            name: Name for the trace
            tags: Optional tags for filtering
            metadata: Optional metadata

        Returns:
            Decorated function
        """

        def decorator(func: Callable) -> Callable:
            if not self.enabled:
                # If tracing disabled, return function unchanged
                return func

            @wraps(func)
            async def async_wrapper(*args, **kwargs):
                # LangChain's @traceable handles async automatically
                return await func(*args, **kwargs)

            @wraps(func)
            def sync_wrapper(*args, **kwargs):
                return func(*args, **kwargs)

            # Return appropriate wrapper
            if hasattr(func, "__code__") and func.__code__.co_flags & 0x0100:
                return async_wrapper
            else:
                return sync_wrapper

        return decorator

    def log_feedback(
        self, run_id: str, score: float, comment: str | None = None
    ) -> None:
        """
        Log feedback for a run.

        Args:
            run_id: LangSmith run ID
            score: Feedback score (0-1)
            comment: Optional feedback comment
        """
        if not self.enabled or not self.client:
            return

        try:
            self.client.create_feedback(
                run_id=run_id, key="user_feedback", score=score, comment=comment
            )
            logger.info(f"Logged feedback for run {run_id}: {score}")

        except Exception as e:
            logger.error(f"Error logging feedback: {e}")

    def get_project_runs(
        self, limit: int = 100, filter_query: str | None = None
    ) -> list[dict[str, Any]]:
        """
        Get recent runs from the project.

        Args:
            limit: Maximum number of runs to return
            filter_query: Optional filter query

        Returns:
            List of run data
        """
        if not self.enabled or not self.client:
            return []

        try:
            runs = self.client.list_runs(
                project_name=settings.langchain_project,
                limit=limit,
            )

            return [
                {
                    "id": str(run.id),
                    "name": run.name,
                    "start_time": run.start_time.isoformat() if run.start_time else None,
                    "end_time": run.end_time.isoformat() if run.end_time else None,
                    "status": run.status,
                    "error": run.error,
                    "tags": run.tags,
                }
                for run in runs
            ]

        except Exception as e:
            logger.error(f"Error getting project runs: {e}")
            return []


# Global monitor instance
langsmith_monitor = LangSmithMonitor()


def trace(
    name: str, tags: list[str] | None = None, metadata: dict[str, Any] | None = None
):
    """
    Convenience decorator for tracing.

    Args:
        name: Trace name
        tags: Optional tags
        metadata: Optional metadata

    Returns:
        Decorated function
    """
    return langsmith_monitor.trace(name=name, tags=tags, metadata=metadata)

