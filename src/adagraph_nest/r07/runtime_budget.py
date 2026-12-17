"""Measured reserve candidate for the serial anytime solver."""

from collections import deque
from dataclasses import dataclass, field

from .supervisor import Budget


def invocation_budget(start: float, seconds: float, *, anytime: bool, measured: bool) -> Budget:
    if anytime and measured:
        return Budget(
            deadline=start + seconds, dispatch_until=start + seconds,
            verify_seconds=min(6.0, seconds * 0.20),
            reap_seconds=min(0.75, 0.025 * seconds),
            emit_fixed_seconds=min(0.15, 0.02 * seconds),
            emit_seconds_per_byte=1.0e-8, safety_seconds=min(0.85, 0.025 * seconds),
        )
    return Budget(
        deadline=start + seconds, dispatch_until=start + (0.90 if anytime else 0.40) * seconds,
        verify_seconds=min(6.0, seconds * 0.20) if anytime else 0.26 * seconds,
        reap_seconds=0.025 * seconds, emit_fixed_seconds=0.02 * seconds,
        emit_seconds_per_byte=1.0e-8, safety_seconds=0.025 * seconds,
    )


@dataclass
class VerificationTail:
    """Keep the full cap while cold, after timeouts and on larger targets."""

    maximum: float
    samples: deque[tuple[int, float]] = field(default_factory=lambda: deque(maxlen=8))

    def record(self, target: int, elapsed: float | None, outcome: str) -> None:
        if outcome in {"verify_timeout", "verification_cutoff", "verify_reserve", "verify_error"}:
            self.samples.clear()
        elif outcome in {"committed", "not_improved"} and elapsed is not None:
            self.samples.append((target, elapsed))

    def reserve(self, target: int) -> float:
        if len(self.samples) < 3 or target > max(verified_target for verified_target, _ in self.samples):
            return self.maximum
        observed_tail = max(seconds for _, seconds in self.samples)
        return min(self.maximum, max(2.25, 1.5 * observed_tail + 0.25))
