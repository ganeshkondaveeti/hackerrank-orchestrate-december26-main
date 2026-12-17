"""Keep one process inside a free-tier window.

The window is rolling, measured on a monotonic clock: 60 seconds and
86_400 seconds. Gemini's own day resets at midnight Pacific, so this ceiling
can be stricter than the provider's. One process only; a second process does
not share the window.
"""

from __future__ import annotations

import asyncio
import time
from collections.abc import Awaitable, Callable

from agent.llm.limits import FreeLimit

MINUTE = 60.0
DAY = 86_400.0


class LimitExceeded(Exception):
    """The call would pass a free-tier cap. Nothing was reserved."""


class Pace:
    """Reserve a request against RPM, RPD, TPM and TPD before it is sent."""

    def __init__(
        self,
        limit: FreeLimit,
        *,
        clock: Callable[[], float] | None = None,
        sleep: Callable[[float], Awaitable[None]] | None = None,
    ) -> None:
        self.limit = limit
        self._clock = time.monotonic if clock is None else clock
        self._sleep = asyncio.sleep if sleep is None else sleep
        self._lock = asyncio.Lock()
        self._calls: list[tuple[float, int]] = []

    async def acquire(self, tokens: int) -> None:
        """Reserve ``tokens``. Sleeps for a minute-window delay. A full day raises."""
        if tokens < 1:
            raise ValueError("tokens must be positive")
        if self.limit.tpm and tokens > self.limit.tpm:
            raise LimitExceeded(
                f"request is about {tokens} tokens, above the free per-minute cap of {self.limit.tpm}"
            )
        if self.limit.tpd and tokens > self.limit.tpd:
            raise LimitExceeded(
                f"request is about {tokens} tokens, above the free per-day cap of {self.limit.tpd}"
            )
        while True:
            async with self._lock:
                now = self._clock()
                self._calls = [(t, n) for t, n in self._calls if now - t < DAY]
                delay = self._delay(now, tokens)
                if delay == 0:
                    self._calls.append((now, tokens))
                    return
                if delay < 0:
                    raise LimitExceeded(self._day_message())
            await self._sleep(delay)

    def _delay(self, now: float, tokens: int) -> float:
        """Seconds to wait. ``0`` means reserve now. Negative means the day is full."""
        wait = 0.0
        minute = [(t, n) for t, n in self._calls if now - t < MINUTE]
        if self.limit.rpm and len(minute) >= self.limit.rpm:
            wait = max(wait, MINUTE - (now - minute[0][0]))
        if self.limit.tpm:
            used = sum(n for _, n in minute)
            if used + tokens > self.limit.tpm:
                wait = max(wait, self._until_tokens_fit(minute, now, tokens, self.limit.tpm))
        if self.limit.rpd and len(self._calls) >= self.limit.rpd:
            return -1.0
        if self.limit.tpd and sum(n for _, n in self._calls) + tokens > self.limit.tpd:
            return -1.0
        return wait

    def _day_message(self) -> str:
        if self.limit.rpd and len(self._calls) >= self.limit.rpd:
            return f"free daily request cap of {self.limit.rpd} is full"
        return f"free daily token cap of {self.limit.tpd} is full"

    @staticmethod
    def _until_tokens_fit(
        minute: list[tuple[float, int]], now: float, tokens: int, cap: int,
    ) -> float:
        used = sum(n for _, n in minute)
        for t, n in minute:
            used -= n
            if used + tokens <= cap:
                return MINUTE - (now - t)
        return MINUTE
