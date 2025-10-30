"""API middleware for authentication, rate limiting, and CORS."""

import logging
import time
from collections import defaultdict
from datetime import datetime, timedelta
from typing import Any

from fastapi import HTTPException, Request, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from jose import JWTError, jwt

from src.config import get_settings

logger = logging.getLogger(__name__)
settings = get_settings()

# Security scheme
security = HTTPBearer()


# In-memory rate limiting (in production, use Redis)
class RateLimiter:
    """Simple in-memory rate limiter."""

    def __init__(
        self,
        requests_per_minute: int = 10,
        burst: int = 20,
    ):
        """
        Initialize rate limiter.

        Args:
            requests_per_minute: Rate limit per minute
            burst: Burst allowance
        """
        self.requests_per_minute = requests_per_minute
        self.burst = burst
        self.requests: dict[str, list[float]] = defaultdict(list)

    def is_allowed(self, identifier: str) -> tuple[bool, dict[str, Any]]:
        """
        Check if request is allowed.

        Args:
            identifier: Unique identifier (user ID, IP, etc.)

        Returns:
            Tuple of (is_allowed, rate_limit_info)
        """
        now = time.time()
        minute_ago = now - 60

        # Clean old requests
        self.requests[identifier] = [
            req_time
            for req_time in self.requests[identifier]
            if req_time > minute_ago
        ]

        # Check limits
        current_count = len(self.requests[identifier])

        if current_count >= self.burst:
            # Hit burst limit
            return False, {
                "allowed": False,
                "limit": self.requests_per_minute,
                "remaining": 0,
                "reset": int(minute_ago + 60),
            }

        # Allow request
        self.requests[identifier].append(now)

        return True, {
            "allowed": True,
            "limit": self.requests_per_minute,
            "remaining": self.requests_per_minute - current_count - 1,
            "reset": int(minute_ago + 60),
        }


# Global rate limiter instance
rate_limiter = RateLimiter(
    requests_per_minute=settings.rate_limit_per_minute,
    burst=settings.rate_limit_burst,
)


# JWT token utilities
def create_access_token(data: dict[str, Any]) -> str:
    """
    Create JWT access token.

    Args:
        data: Data to encode in token

    Returns:
        Encoded JWT token
    """
    to_encode = data.copy()

    expire = datetime.utcnow() + timedelta(minutes=settings.jwt_expiration_minutes)
    to_encode.update({"exp": expire})

    encoded_jwt = jwt.encode(
        to_encode,
        settings.secret_key,
        algorithm=settings.jwt_algorithm,
    )

    return encoded_jwt


def verify_token(token: str) -> dict[str, Any]:
    """
    Verify and decode JWT token.

    Args:
        token: JWT token to verify

    Returns:
        Decoded token data

    Raises:
        HTTPException: If token is invalid
    """
    try:
        payload = jwt.decode(
            token,
            settings.secret_key,
            algorithms=[settings.jwt_algorithm],
        )
        return payload

    except JWTError as e:
        logger.error(f"JWT verification failed: {e}")
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid authentication credentials",
            headers={"WWW-Authenticate": "Bearer"},
        )


async def get_current_user(
    credentials: HTTPAuthorizationCredentials = None,
) -> dict[str, Any]:
    """
    Get current user from token.

    Args:
        credentials: HTTP authorization credentials

    Returns:
        User data from token

    Raises:
        HTTPException: If authentication fails
    """
    if not credentials:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Not authenticated",
            headers={"WWW-Authenticate": "Bearer"},
        )

    return verify_token(credentials.credentials)


async def rate_limit_middleware(request: Request):
    """
    Rate limiting middleware.

    Args:
        request: FastAPI request

    Raises:
        HTTPException: If rate limit exceeded
    """
    # Get identifier (IP address for now, would use user_id in production)
    identifier = request.client.host

    # Check rate limit
    allowed, info = rate_limiter.is_allowed(identifier)

    # Add headers
    request.state.rate_limit_info = info

    if not allowed:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Rate limit exceeded",
            headers={
                "X-RateLimit-Limit": str(info["limit"]),
                "X-RateLimit-Remaining": str(info["remaining"]),
                "X-RateLimit-Reset": str(info["reset"]),
                "Retry-After": "60",
            },
        )

