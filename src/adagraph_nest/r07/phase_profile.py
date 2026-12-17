"""Opt-in, process-local wall and CPU accounting for pipeline phases."""

from contextlib import contextmanager
import json
from pathlib import Path
from time import perf_counter_ns, process_time_ns


class PhaseProfile:
    def __init__(self, enabled: bool):
        self.enabled = enabled
        self.metrics: dict[str, dict[str, int]] = {}

    @contextmanager
    def measure(self, phase: str):
        if not self.enabled:
            yield
            return
        wall, cpu = perf_counter_ns(), process_time_ns()
        try:
            yield
        finally:
            row = self.metrics.setdefault(phase, {"calls": 0, "wall_ns": 0, "process_cpu_ns": 0})
            row["calls"] += 1
            row["wall_ns"] += perf_counter_ns() - wall
            row["process_cpu_ns"] += process_time_ns() - cpu

    def write(self, path: Path) -> None:
        if self.enabled:
            try:
                path.write_text(json.dumps(self.metrics, indent=2), encoding="utf-8")
            except OSError:
                # Losing diagnostics does not invalidate a verified incumbent.
                pass
