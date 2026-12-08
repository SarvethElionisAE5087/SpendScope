"""In-memory rate limiting for the authentication endpoints (T-105, docs/SECURITY.md §8).

Limits:

- Login: 5 failed attempts per minute for each client IP and email. Each lockout in a row
  lasts twice as long as the last (1, 2, 4 ... minutes, at most 60). A successful login
  clears the count. Only failures count, so normal sign-ins on several devices are never
  blocked.
- Registration: 3 attempts per minute for each client IP.

Counts are kept in this process's memory, which SECURITY.md allows for the MVP. They are
per process: with several worker processes each keeps its own counts, and a restart clears
them. Move the state to PostgreSQL or a shared store before running more than one process.
Emails used in keys stay in memory only; they are never logged.
"""

import logging
import math
import threading
import time
from collections import deque
from collections.abc import Callable
from dataclasses import dataclass, field

from app.core.errors import RateLimitedError

logger = logging.getLogger(__name__)

Clock = Callable[[], float]

# Stop tracking keys beyond this many, so a flood of distinct keys cannot exhaust memory.
DEFAULT_MAX_KEYS = 100_000


def _retry_after(seconds: float) -> int:
    return max(1, math.ceil(seconds))


class SlidingWindowLimiter:
    """Allow at most `limit` requests per `window_seconds` for each key."""

    def __init__(
        self,
        name: str,
        *,
        limit: int,
        window_seconds: float,
        clock: Clock = time.monotonic,
        max_keys: int = DEFAULT_MAX_KEYS,
    ) -> None:
        self.name = name
        self._limit = limit
        self._window = window_seconds
        self._clock = clock
        self._max_keys = max_keys
        self._hits: dict[str, deque[float]] = {}
        self._lock = threading.Lock()

    def hit(self, key: str) -> None:
        """Count one request. Raise RateLimitedError, without counting it, if over the limit."""
        now = self._clock()
        with self._lock:
            hits = self._hits.setdefault(key, deque())
            while hits and hits[0] <= now - self._window:
                hits.popleft()
            if len(hits) >= self._limit:
                retry_after = _retry_after(hits[0] + self._window - now)
                logger.warning(
                    "Rate limit reached", extra={"limiter": self.name, "retry_after_s": retry_after}
                )
                raise RateLimitedError(retry_after)
            hits.append(now)
            if len(self._hits) > self._max_keys:
                self._evict(now)

    def _evict(self, now: float) -> None:
        for key in [
            k for k, hits in self._hits.items() if not hits or hits[-1] <= now - self._window
        ]:
            del self._hits[key]
        while len(self._hits) > self._max_keys:
            del self._hits[next(iter(self._hits))]  # oldest key first

    @property
    def tracked_keys(self) -> int:
        return len(self._hits)

    def reset(self) -> None:
        with self._lock:
            self._hits.clear()


@dataclass
class _FailureState:
    failures: deque[float] = field(default_factory=deque)
    lockouts: int = 0
    locked_until: float = 0.0
    last_failure: float = 0.0


class FailureLockout:
    """Lock a key after `limit` failures within `window_seconds`.

    Each lockout in a row lasts twice as long as the one before (exponential backoff), up to
    `max_lockout_seconds`. A success clears the key; so does a quiet period of
    `forget_after_seconds` without failures.
    """

    def __init__(
        self,
        name: str,
        *,
        limit: int,
        window_seconds: float,
        base_lockout_seconds: float,
        max_lockout_seconds: float,
        forget_after_seconds: float = 24 * 60 * 60,
        clock: Clock = time.monotonic,
        max_keys: int = DEFAULT_MAX_KEYS,
    ) -> None:
        self.name = name
        self._limit = limit
        self._window = window_seconds
        self._base_lockout = base_lockout_seconds
        self._max_lockout = max_lockout_seconds
        self._forget_after = forget_after_seconds
        self._clock = clock
        self._max_keys = max_keys
        self._states: dict[str, _FailureState] = {}
        self._lock = threading.Lock()

    def check(self, key: str) -> None:
        """Raise RateLimitedError while the key is locked out. Call before checking a password."""
        now = self._clock()
        with self._lock:
            state = self._states.get(key)
            if state is not None and state.locked_until > now:
                retry_after = _retry_after(state.locked_until - now)
                logger.warning(
                    "Rate limit reached", extra={"limiter": self.name, "retry_after_s": retry_after}
                )
                raise RateLimitedError(retry_after)

    def record_failure(self, key: str) -> None:
        now = self._clock()
        with self._lock:
            state = self._states.get(key)
            if state is None or now - state.last_failure > self._forget_after:
                state = self._states[key] = _FailureState()
            state.last_failure = now
            while state.failures and state.failures[0] <= now - self._window:
                state.failures.popleft()
            state.failures.append(now)
            if len(state.failures) >= self._limit:
                state.lockouts += 1
                duration = min(self._base_lockout * 2 ** (state.lockouts - 1), self._max_lockout)
                state.locked_until = now + duration
                state.failures.clear()
            if len(self._states) > self._max_keys:
                self._evict(now)

    def record_success(self, key: str) -> None:
        with self._lock:
            self._states.pop(key, None)

    def _evict(self, now: float) -> None:
        stale = [
            key
            for key, state in self._states.items()
            if state.locked_until <= now and now - state.last_failure > self._window
        ]
        for key in stale:
            del self._states[key]
        while len(self._states) > self._max_keys:
            del self._states[next(iter(self._states))]

    @property
    def tracked_keys(self) -> int:
        return len(self._states)

    def reset(self) -> None:
        with self._lock:
            self._states.clear()


@dataclass
class AuthRateLimits:
    """The limiters used by /api/v1/auth (docs/SECURITY.md §8)."""

    registration: SlidingWindowLimiter = field(
        default_factory=lambda: SlidingWindowLimiter("registration", limit=3, window_seconds=60)
    )
    login_failures: FailureLockout = field(
        default_factory=lambda: FailureLockout(
            "login",
            limit=5,
            window_seconds=60,
            base_lockout_seconds=60,
            max_lockout_seconds=60 * 60,
        )
    )
    # Wrong current passwords per account (T-110). Stops someone holding a stolen access
    # token from guessing the password and taking the account over for good.
    change_password_failures: FailureLockout = field(
        default_factory=lambda: FailureLockout(
            "change_password",
            limit=5,
            window_seconds=60,
            base_lockout_seconds=60,
            max_lockout_seconds=60 * 60,
        )
    )

    # Wrong passwords when deleting the account (T-402), for the same reason.
    account_deletion_failures: FailureLockout = field(
        default_factory=lambda: FailureLockout(
            "account_deletion",
            limit=5,
            window_seconds=60,
            base_lockout_seconds=60,
            max_lockout_seconds=60 * 60,
        )
    )

    # Every signed-in request, per account (docs/SECURITY.md §8: "general 120 req/min per
    # user"). Limits a stolen token or a runaway client; normal use stays far below it.
    per_user: SlidingWindowLimiter = field(
        default_factory=lambda: SlidingWindowLimiter("per_user", limit=120, window_seconds=60)
    )

    def reset(self) -> None:
        self.per_user.reset()
        self.registration.reset()
        self.login_failures.reset()
        self.change_password_failures.reset()
        self.account_deletion_failures.reset()


auth_rate_limits = AuthRateLimits()
