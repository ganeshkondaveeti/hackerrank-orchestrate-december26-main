"""Free-tier window: minute spacing, a full day, and concurrent reservations."""

from __future__ import annotations

import asyncio

import pytest

from agent.llm.limits import FreeLimit
from agent.llm.pace import LimitExceeded, Pace


class _Clock:
    def __init__(self) -> None:
        self.now = 0.0

    def __call__(self) -> float:
        return self.now

    async def sleep(self, seconds: float) -> None:
        self.now += seconds


def _pace(**kwargs: int) -> tuple[Pace, _Clock]:
    clock = _Clock()
    limit = FreeLimit(rpm=0, rpd=0, tpm=0, tpd=0, max_output=0, max_images=None)
    limit = FreeLimit(**{**limit.__dict__, **kwargs})
    return Pace(limit, clock=clock, sleep=clock.sleep), clock


async def test_a_request_over_the_minute_token_cap_is_not_reserved() -> None:
    pace, _clock = _pace(tpm=100)
    with pytest.raises(LimitExceeded, match="100"):
        await pace.acquire(101)
    assert pace._calls == []


async def test_the_minute_window_opens_exactly_at_sixty_seconds() -> None:
    pace, clock = _pace(rpm=1)
    await pace.acquire(1)
    clock.now = 60.0
    await pace.acquire(1)
    assert [t for t, _n in pace._calls] == [0.0, 60.0]


async def test_a_full_day_raises_and_does_not_reserve() -> None:
    pace, _clock = _pace(rpd=1)
    await pace.acquire(1)
    with pytest.raises(LimitExceeded, match="daily request cap"):
        await pace.acquire(1)
    assert len(pace._calls) == 1


async def test_concurrent_reservations_stay_inside_the_minute_cap() -> None:
    for _ in range(5):
        pace, _clock = _pace(rpm=2, tpm=10_000)
        await asyncio.gather(*[pace.acquire(10) for _ in range(8)])
        stamps = [t for t, _n in pace._calls]
        for index, stamp in enumerate(stamps):
            in_window = [t for t in stamps if 0 <= stamp - t < 60]
            assert len(in_window) <= 2
