"""Sliding-window rate limiter supporting local memory and optional Redis multi-worker backend."""

from collections import defaultdict, deque
import logging
import math
from threading import Lock
import time
from uuid import uuid4

from fastapi import HTTPException, Request, status

from app.core.config import Settings

logger = logging.getLogger("campus360.rate_limit")


class SlidingWindowRateLimiter:
    """Thread-safe sliding window rate limiter with optional Redis ZSET backend."""

    def __init__(self) -> None:
        self._buckets: dict[str, deque[float]] = defaultdict(deque)
        self._lock = Lock()
        self._redis_clients: dict[str, object] = {}

    def _get_redis_client(self, redis_url: str):
        with self._lock:
            existing = self._redis_clients.get(redis_url)
            if existing is not None:
                return existing
            import redis

            client = redis.Redis.from_url(
                redis_url,
                socket_connect_timeout=1.5,
                socket_timeout=1.5,
                decode_responses=True,
            )
            self._redis_clients[redis_url] = client
            return client

    def _check_redis(
        self,
        *,
        redis_url: str,
        key: str,
        max_attempts: int,
        window_seconds: int,
        detail: str,
        fail_closed: bool,
    ) -> bool:
        """Attempt distributed Redis ZSET sliding window check. Returns False if caller should fallback."""
        now_sec = time.time()
        cutoff = now_sec - window_seconds
        redis_key = f"campus360:rl:{key}"
        member = f"{now_sec}:{uuid4().hex[:8]}"

        try:
            client = self._get_redis_client(redis_url)
            pipe = client.pipeline()
            pipe.zremrangebyscore(redis_key, "-inf", cutoff)
            pipe.zcard(redis_key)
            results = pipe.execute()
            current_count = int(results[1] or 0)
            if current_count >= max_attempts:
                oldest = client.zrange(redis_key, 0, 0, withscores=True)
                oldest_ts = float(oldest[0][1]) if oldest else now_sec
                retry_after = max(1, math.ceil((oldest_ts + window_seconds) - now_sec))
                raise HTTPException(
                    status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                    detail=detail,
                    headers={"Retry-After": str(retry_after)},
                )
            write_pipe = client.pipeline()
            write_pipe.zadd(redis_key, {member: now_sec})
            write_pipe.expire(redis_key, window_seconds + 5)
            write_pipe.execute()
            return True
        except HTTPException:
            raise
        except Exception as exc:
            logger.warning("Redis rate limiter unavailable (%s); fail_closed=%s", type(exc).__name__, fail_closed)
            if fail_closed:
                raise HTTPException(
                    status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                    detail="Rate limiting service temporarily unavailable. Please retry shortly.",
                ) from exc
            return False

    def check_and_record(
        self,
        key: str,
        max_attempts: int,
        window_seconds: int,
        *,
        detail: str = "Too many authentication attempts. Please try again later.",
        settings: Settings | None = None,
    ) -> None:
        """Record an attempt or raise HTTP 429 with Retry-After when exceeded."""
        if (
            settings is not None
            and settings.RATE_LIMIT_BACKEND == "redis"
            and settings.REDIS_URL
            and settings.REDIS_URL.strip()
        ):
            handled = self._check_redis(
                redis_url=settings.REDIS_URL.strip(),
                key=key,
                max_attempts=max_attempts,
                window_seconds=window_seconds,
                detail=detail,
                fail_closed=settings.RATE_LIMIT_FAIL_CLOSED_ON_REDIS_ERROR,
            )
            if handled:
                return

        now = time.monotonic()
        cutoff = now - window_seconds

        with self._lock:
            bucket = self._buckets[key]
            while bucket and bucket[0] <= cutoff:
                bucket.popleft()

            if len(bucket) >= max_attempts:
                oldest = bucket[0]
                retry_after = max(1, math.ceil((oldest + window_seconds) - now))
                raise HTTPException(
                    status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                    detail=detail,
                    headers={"Retry-After": str(retry_after)},
                )

            bucket.append(now)

    def reset(self) -> None:
        """Clear in-memory counters (used by pytest fixtures)."""
        with self._lock:
            self._buckets.clear()


auth_rate_limiter = SlidingWindowRateLimiter()
complaint_rate_limiter = SlidingWindowRateLimiter()


def enforce_auth_rate_limit(
    request: Request,
    *,
    scope: str,
    identifier: str,
    settings: Settings,
) -> None:
    """Enforce per-identifier and per-IP sliding window limits on auth endpoints."""
    client_ip = request.client.host if request.client else "unknown"
    normalized_id = identifier.strip().lower()[:64]

    auth_rate_limiter.check_and_record(
        key=f"{scope}:ip:{client_ip}",
        max_attempts=settings.RATE_LIMIT_REQUESTS_PER_MINUTE,
        window_seconds=60,
        settings=settings,
    )
    auth_rate_limiter.check_and_record(
        key=f"{scope}:acct:{client_ip}:{normalized_id}",
        max_attempts=settings.AUTH_RATE_LIMIT_MAX_ATTEMPTS,
        window_seconds=settings.AUTH_RATE_LIMIT_WINDOW_SECONDS,
        settings=settings,
    )


def enforce_complaint_rate_limit(
    request: Request,
    *,
    student_id: int,
    settings: Settings,
) -> None:
    """Enforce reasonable submission burst limits per authenticated student and IP."""
    client_ip = request.client.host if request.client else "unknown"

    complaint_rate_limiter.check_and_record(
        key=f"complaint:student:{student_id}",
        max_attempts=settings.COMPLAINT_RATE_LIMIT_MAX_ATTEMPTS,
        window_seconds=settings.COMPLAINT_RATE_LIMIT_WINDOW_SECONDS,
        detail="Complaint submission limit reached temporarily. Please wait a few minutes before submitting again.",
        settings=settings,
    )
    complaint_rate_limiter.check_and_record(
        key=f"complaint:ip:{client_ip}",
        max_attempts=settings.COMPLAINT_RATE_LIMIT_MAX_ATTEMPTS * 2,
        window_seconds=settings.COMPLAINT_RATE_LIMIT_WINDOW_SECONDS,
        detail="Complaint submission limit reached temporarily. Please wait a few minutes before submitting again.",
        settings=settings,
    )


def enforce_ai_suggest_rate_limit(
    request: Request,
    *,
    student_id: int,
    settings: Settings | None = None,
) -> None:
    """Protect CPU inference from excessive interactive category suggestion bursts."""
    client_ip = request.client.host if request.client else "unknown"
    complaint_rate_limiter.check_and_record(
        key=f"ai_suggest:student:{student_id}:{client_ip}",
        max_attempts=30,
        window_seconds=60,
        detail="Category suggestion rate limit reached temporarily. Please select a category manually or wait a moment.",
        settings=settings,
    )


def enforce_report_export_rate_limit(
    request: Request,
    *,
    manager_id: int,
    settings: Settings | None = None,
) -> None:
    """Prevent excessive heavy CSV/Excel/PDF report generation bursts."""
    client_ip = request.client.host if request.client else "unknown"
    complaint_rate_limiter.check_and_record(
        key=f"report_export:mgr:{manager_id}:{client_ip}",
        max_attempts=20,
        window_seconds=60,
        detail="Report export rate limit reached temporarily. Please wait a moment before generating another export.",
        settings=settings,
    )


def enforce_qr_decode_rate_limit(
    request: Request,
    *,
    student_id: int,
    settings: Settings | None = None,
) -> None:
    """Limit student server-side QR photo decoding bursts."""
    client_ip = request.client.host if request.client else "unknown"
    complaint_rate_limiter.check_and_record(
        key=f"qr_decode:student:{student_id}:{client_ip}",
        max_attempts=30,
        window_seconds=60,
        detail="QR decode rate limit reached temporarily. Please wait a moment or type the printed FAC- code.",
        settings=settings,
    )
