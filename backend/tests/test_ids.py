import time
import uuid

from app.utils.ids import new_id


def test_ids_are_rfc_9562_version_7() -> None:
    value = new_id()

    assert value.version == 7
    assert value.variant == uuid.RFC_4122


def test_ids_start_with_the_creation_time_in_milliseconds() -> None:
    before = time.time_ns() // 1_000_000
    value = new_id()
    after = time.time_ns() // 1_000_000

    assert before <= value.int >> 80 <= after


def test_ids_created_later_sort_later() -> None:
    first = new_id()
    time.sleep(0.002)
    second = new_id()

    assert first < second


def test_ids_are_unique() -> None:
    assert len({new_id() for _ in range(10_000)}) == 10_000
