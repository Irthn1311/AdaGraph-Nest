"""A deterministic anytime target agenda driven by the verified incumbent."""

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class ScheduledAction:
    engine: str
    target_k: int
    seed: int
    prefer_source: bool
    variant: str | None = None


class TargetSchedule:
    def __init__(self, engines: tuple[str, ...], *, start: int, upper: int, seed: int):
        if not engines or start < 1 or upper < 0:
            raise ValueError("invalid target schedule")
        self.engines = engines
        self.start = start
        self.upper = upper
        self.seed = seed
        self._index = 0
        self._observed = -1
        self._target = 0
        self._misses = 0
        self._retry = 0

    def next_action(self, verified_n: int) -> ScheduledAction | None:
        if verified_n >= self.upper:
            return None
        if verified_n != self._observed:
            self._observed = verified_n
            preferred = self.start if not verified_n else verified_n + max(1, verified_n // 2)
            self._target = min(self.upper, preferred)
            self._misses = self._retry = 0
        elif self._misses >= len(self.engines):
            if self._target > verified_n + 1:
                self._target = verified_n + 1
            else:
                self._retry += 1
            self._misses = 0
        # Alternate pose seeding with cold restarts when retries at b+1 stall.
        action = ScheduledAction(
            self.engines[self._index % len(self.engines)],
            self._target, self.seed + self._index, self._retry % 2 == 0,
        )
        self._index += 1
        self._misses += 1
        return action
