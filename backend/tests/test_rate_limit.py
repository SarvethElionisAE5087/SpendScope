"""The rate limiters themselves (T-105), with a fake clock so time can be controlled."""

import pytest

from app.core.errors import RateLimitedError
from app.core.rate_limit import FailureLockout, SlidingWindowLimiter


class FakeClock:
    def __init__(self) -> None:
        self.now = 1_000.0

    def __call__(self) -> float:
        return self.now

    def advance(self, seconds: float) -> None:
        self.now += seconds


@pytest.fixture
def clock() -> FakeClock:
    return FakeClock()


def make_window(clock: FakeClock, max_keys: int = 100) -> SlidingWindowLimiter:
    return SlidingWindowLimiter("test", limit=3, window_seconds=60, clock=clock, max_keys=max_keys)


def make_lockout(clock: FakeClock, max_keys: int = 100) -> FailureLockout:
    return FailureLockout(
        "test",
        limit=5,
        window_seconds=60,
        base_lockout_seconds=60,
        max_lockout_seconds=3600,
        forget_after_seconds=86_400,
        clock=clock,
        max_keys=max_keys,
    )


def fail(lockout: FailureLockout, key: str, times: int) -> None:
    for _ in range(times):
        lockout.record_failure(key)


def retry_after(action: object) -> int:
    with pytest.raises(RateLimitedError) as error:
        action()  # type: ignore[operator]
    return error.value.retry_after_seconds


# --- Sliding window (registration) --------------------------------------------------------


def test_window_allows_the_limit_then_refuses(clock: FakeClock) -> None:
    limiter = make_window(clock)
    for _ in range(3):
        limiter.hit("ip-1")

    assert retry_after(lambda: limiter.hit("ip-1")) == 60


def test_window_frees_up_as_old_requests_age_out(clock: FakeClock) -> None:
    limiter = make_window(clock)
    limiter.hit("ip-1")
    clock.advance(30)
    limiter.hit("ip-1")
    limiter.hit("ip-1")

    assert retry_after(lambda: limiter.hit("ip-1")) == 30  # the first request expires at 60 s
    clock.advance(30)
    limiter.hit("ip-1")


def test_refused_requests_are_not_counted(clock: FakeClock) -> None:
    limiter = make_window(clock)
    for _ in range(3):
        limiter.hit("ip-1")
    for _ in range(10):
        with pytest.raises(RateLimitedError):
            limiter.hit("ip-1")

    clock.advance(60)
    for _ in range(3):
        limiter.hit("ip-1")


def test_window_keys_are_independent(clock: FakeClock) -> None:
    limiter = make_window(clock)
    for _ in range(3):
        limiter.hit("ip-1")

    limiter.hit("ip-2")


def test_window_memory_is_bounded(clock: FakeClock) -> None:
    limiter = make_window(clock, max_keys=5)
    for number in range(50):
        limiter.hit(f"ip-{number}")

    assert limiter.tracked_keys <= 5


# --- Failure lockout with exponential backoff (login) -------------------------------------


def test_four_failures_do_not_lock(clock: FakeClock) -> None:
    lockout = make_lockout(clock)
    fail(lockout, "key", 4)

    lockout.check("key")


def test_five_failures_in_a_minute_lock_for_a_minute(clock: FakeClock) -> None:
    lockout = make_lockout(clock)
    fail(lockout, "key", 5)

    assert retry_after(lambda: lockout.check("key")) == 60
    clock.advance(60)
    lockout.check("key")


def test_each_lockout_in_a_row_doubles_up_to_the_cap(clock: FakeClock) -> None:
    lockout = make_lockout(clock)
    durations = []
    for _ in range(9):
        fail(lockout, "key", 5)
        durations.append(retry_after(lambda: lockout.check("key")))
        clock.advance(durations[-1])

    assert durations == [60, 120, 240, 480, 960, 1920, 3600, 3600, 3600]


def test_failures_spread_out_over_time_do_not_lock(clock: FakeClock) -> None:
    lockout = make_lockout(clock)
    for _ in range(20):
        lockout.record_failure("key")
        clock.advance(15)  # never 5 failures within 60 seconds

    lockout.check("key")


def test_success_clears_the_failures_and_the_backoff(clock: FakeClock) -> None:
    lockout = make_lockout(clock)
    fail(lockout, "key", 5)
    clock.advance(60)
    lockout.record_success("key")

    fail(lockout, "key", 5)
    assert retry_after(lambda: lockout.check("key")) == 60  # back to the first step


def test_the_backoff_is_forgotten_after_a_quiet_day(clock: FakeClock) -> None:
    lockout = make_lockout(clock)
    fail(lockout, "key", 5)
    clock.advance(60)
    fail(lockout, "key", 5)
    assert retry_after(lambda: lockout.check("key")) == 120

    clock.advance(86_400 + 120)
    fail(lockout, "key", 5)
    assert retry_after(lambda: lockout.check("key")) == 60


def test_lockout_keys_are_independent(clock: FakeClock) -> None:
    lockout = make_lockout(clock)
    fail(lockout, "ip-1|asha@example.test", 5)

    lockout.check("ip-1|ravi@example.test")
    lockout.check("ip-2|asha@example.test")


def test_lockout_memory_is_bounded(clock: FakeClock) -> None:
    lockout = make_lockout(clock, max_keys=5)
    for number in range(50):
        lockout.record_failure(f"key-{number}")

    assert lockout.tracked_keys <= 5


def test_rate_limited_errors_carry_retry_after() -> None:
    error = RateLimitedError(42)

    assert error.status_code == 429
    assert error.code == "rate_limited"
    assert error.headers == {"Retry-After": "42"}
