"""Primary key generation (decision D-03: UUIDv7 when available, otherwise v4)."""

import secrets
import time
import uuid


def new_id() -> uuid.UUID:
    """Return a UUID version 7 (RFC 9562): 48-bit Unix time in milliseconds, then random bits.

    Time-ordered IDs keep new rows close together in B-tree indexes, which keeps inserts fast.
    74 random bits still make IDs impossible to guess. Python 3.12 has no `uuid.uuid7`
    (added in 3.14), so the RFC layout is built here; switch to `uuid.uuid7` on 3.14+.
    """
    timestamp_ms = time.time_ns() // 1_000_000
    random_bits = secrets.randbits(74)
    value = (
        (timestamp_ms & 0xFFFF_FFFF_FFFF) << 80  # unix_ts_ms: 48 bits
        | 0x7 << 76  # version 7
        | (random_bits >> 62) << 64  # rand_a: 12 bits
        | 0b10 << 62  # RFC 9562 variant
        | random_bits & ((1 << 62) - 1)  # rand_b: 62 bits
    )
    return uuid.UUID(int=value)
