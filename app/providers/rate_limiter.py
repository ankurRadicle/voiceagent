"""Rate limiting functionality for API providers."""

import time
import asyncio
from typing import Dict, Optional
from datetime import datetime, timedelta
from collections import deque
import logging

logger = logging.getLogger(__name__)


class RateLimitExceeded(Exception):
    """Raised when rate limit is exceeded."""
    pass


class RateLimiter:
    """Token bucket rate limiter with sliding window."""

    def __init__(self,
                 calls_per_minute: int = 60,
                 calls_per_hour: int = 1000,
                 calls_per_day: int = 10000,
                 burst_size: int = 10):
        """
        Initialize rate limiter.

        Args:
            calls_per_minute: Maximum calls per minute
            calls_per_hour: Maximum calls per hour
            calls_per_day: Maximum calls per day
            burst_size: Maximum burst size
        """
        self.calls_per_minute = calls_per_minute
        self.calls_per_hour = calls_per_hour
        self.calls_per_day = calls_per_day
        self.burst_size = burst_size

        # Sliding window tracking
        self.minute_calls: deque = deque()
        self.hour_calls: deque = deque()
        self.day_calls: deque = deque()

        # Token bucket for burst handling
        self.tokens = burst_size
        self.last_refill = time.time()

        self._lock = asyncio.Lock()

    async def acquire(self, provider_name: str = "unknown") -> bool:
        """
        Acquire permission to make an API call.

        Args:
            provider_name: Name of the provider for logging

        Returns:
            True if call is allowed

        Raises:
            RateLimitExceeded: If rate limit is exceeded
        """
        async with self._lock:
            now = time.time()
            current_time = datetime.now()

            # Clean old entries
            self._cleanup_old_entries(current_time)

            # Refill tokens
            self._refill_tokens(now)

            # Check limits
            if len(self.minute_calls) >= self.calls_per_minute:
                logger.warning(f"Rate limit exceeded for {provider_name}: minute limit")
                raise RateLimitExceeded(f"Minute rate limit exceeded ({self.calls_per_minute} calls/minute)")

            if len(self.hour_calls) >= self.calls_per_hour:
                logger.warning(f"Rate limit exceeded for {provider_name}: hour limit")
                raise RateLimitExceeded(f"Hour rate limit exceeded ({self.calls_per_hour} calls/hour)")

            if len(self.day_calls) >= self.calls_per_day:
                logger.warning(f"Rate limit exceeded for {provider_name}: day limit")
                raise RateLimitExceeded(f"Day rate limit exceeded ({self.calls_per_day} calls/day)")

            if self.tokens < 1:
                logger.warning(f"Rate limit exceeded for {provider_name}: burst limit")
                raise RateLimitExceeded("Burst rate limit exceeded")

            # Consume token and record call
            self.tokens -= 1
            self.minute_calls.append(current_time)
            self.hour_calls.append(current_time)
            self.day_calls.append(current_time)

            logger.debug(f"API call approved for {provider_name}. Remaining tokens: {self.tokens}")
            return True

    def _cleanup_old_entries(self, current_time: datetime):
        """Remove old entries from sliding windows."""
        minute_ago = current_time - timedelta(minutes=1)
        hour_ago = current_time - timedelta(hours=1)
        day_ago = current_time - timedelta(days=1)

        # Clean minute window
        while self.minute_calls and self.minute_calls[0] < minute_ago:
            self.minute_calls.popleft()

        # Clean hour window
        while self.hour_calls and self.hour_calls[0] < hour_ago:
            self.hour_calls.popleft()

        # Clean day window
        while self.day_calls and self.day_calls[0] < day_ago:
            self.day_calls.popleft()

    def _refill_tokens(self, now: float):
        """Refill tokens based on time elapsed."""
        time_passed = now - self.last_refill
        tokens_to_add = int(time_passed * (self.calls_per_minute / 60.0))

        if tokens_to_add > 0:
            self.tokens = min(self.burst_size, self.tokens + tokens_to_add)
            self.last_refill = now

    def get_status(self) -> Dict[str, int]:
        """Get current rate limiter status."""
        return {
            "tokens": self.tokens,
            "minute_calls": len(self.minute_calls),
            "hour_calls": len(self.hour_calls),
            "day_calls": len(self.day_calls),
            "limits": {
                "minute": self.calls_per_minute,
                "hour": self.calls_per_hour,
                "day": self.calls_per_day,
                "burst": self.burst_size
            }
        }


class GlobalRateLimiter:
    """Global rate limiter managing multiple providers."""

    def __init__(self):
        self._limiters: Dict[str, RateLimiter] = {}

    def get_limiter(self, provider_name: str, **kwargs) -> RateLimiter:
        """Get or create rate limiter for provider."""
        if provider_name not in self._limiters:
            self._limiters[provider_name] = RateLimiter(**kwargs)
        return self._limiters[provider_name]

    async def acquire(self, provider_name: str, **kwargs) -> bool:
        """Acquire permission for API call."""
        limiter = self.get_limiter(provider_name, **kwargs)
        return await limiter.acquire(provider_name)

    def get_all_status(self) -> Dict[str, Dict[str, int]]:
        """Get status for all rate limiters."""
        return {name: limiter.get_status() for name, limiter in self._limiters.items()}


# Global rate limiter instance
global_rate_limiter = GlobalRateLimiter()