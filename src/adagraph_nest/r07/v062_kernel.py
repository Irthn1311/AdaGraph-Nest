"""Opt-in D6 ILS with batched binary64 AABB filtering.

The native filter discards only zero-contribution proxy pairs. GEOS, strict
proposal geometry, serialization and caller-side verification stay on the
existing code paths.
"""

import ctypes
from pathlib import Path

from .continuous import _GAP, _Layout, _check_time, _pair_penalty, run_d6
from .d6_ils import D6Profile


_SCAN_BLOCK = 512
_GAP_SQUARED = _GAP**2
_Box = ctypes.c_double * 4
_Size = ctypes.c_size_t
_NoSkip = _Size(-1).value


def reference_hits(boxes, query, start, stop, skip):
    """Return precisely the pairs that reach the original proxy narrow phase."""
    a, b, c, d = query
    hits = []
    for j in range(start, stop):
        if j == skip:
            continue
        e, f, g, h = boxes[j]
        dx = max(0.0, a - g, e - c)
        dy = max(0.0, b - h, f - d)
        if dx * dx + dy * dy < _GAP_SQUARED:
            hits.append(j)
    return hits


class Broadphase:
    """Reusable packed layout. Native calls are bounded, ordered and single-threaded."""

    def __init__(self, capacity: int, library: Path | None = None):
        self._count = 0
        self._scan = None
        self.engine = "python"
        if library is not None:
            try:
                dll = ctypes.CDLL(str(library.resolve(strict=True)))
                dll.agn_aabb_abi.restype = ctypes.c_int
                if dll.agn_aabb_abi() == 1:
                    scan = dll.agn_aabb_scan
                    scan.argtypes = [
                        ctypes.POINTER(_Box), ctypes.POINTER(ctypes.c_double),
                        _Size, _Size, _Size, ctypes.c_double, ctypes.POINTER(_Size),
                    ]
                    scan.restype = _Size
                    self._scan = scan
                    self.engine = "native"
            except (OSError, AttributeError):
                pass
        if self._scan is None:
            self._boxes = [None] * capacity
        else:
            self._boxes = (_Box * capacity)()
            self._hits = (_Size * _SCAN_BLOCK)()

    def append(self, box):
        self.update(self._count, box)
        self._count += 1

    def update(self, index, box):
        self._boxes[index] = box if self._scan is None else _Box(*box)

    def hits(self, box, *, skip: int, deadline: float):
        _check_time(deadline)
        results = []
        query = box if self._scan is None else _Box(*box)
        for start in range(0, self._count, _SCAN_BLOCK):
            _check_time(deadline)
            stop = min(start + _SCAN_BLOCK, self._count)
            if self._scan is None:
                results.extend(reference_hits(self._boxes, query, start, stop, skip))
            else:
                count = self._scan(self._boxes, query, start, stop, skip if skip >= 0 else _NoSkip,
                                   _GAP_SQUARED, self._hits)
                results.extend(self._hits[:count])
        _check_time(deadline)
        return results


class _BatchLayout(_Layout):
    def __init__(self, problem, poses, vertices, deadline, profile):
        self._profile = profile
        self._index = Broadphase(len(poses), profile.library)
        self._indexed = 0
        profile.count(f"{self._index.engine}_layouts")
        super().__init__(problem, poses, vertices, deadline)

    def incident(self, i, shape, deadline):
        while self._indexed < len(self.shapes):
            _check_time(deadline)
            self._index.append(self.shapes[self._indexed].bounds)
            self._indexed += 1
        indices = self._profile.measure("batch_lookup", self._lookup, i, shape, deadline)
        pairs = self._profile.measure("batch_narrow", self._narrow, shape, indices, deadline)
        self._profile.count("proxy_pairs_scanned", len(self.shapes) - (i < len(self.shapes)))
        self._profile.count("proxy_pairs_candidates", len(indices))
        self._profile.count("proxy_pairs_positive", len(pairs))
        return pairs

    def _lookup(self, i, shape, deadline):
        return self._index.hits(shape.bounds, skip=i, deadline=deadline)

    def _narrow(self, shape, indices, deadline):
        pairs = {}
        for j in indices:
            _check_time(deadline)
            if penalty := _pair_penalty(shape, self.shapes[j]):
                pairs[j] = penalty
        return pairs

    def move(self, i, pose, shape, wall, pairs, deadline):
        super().move(i, pose, shape, wall, pairs, deadline)
        if i < self._indexed:
            self._index.update(i, shape.bounds)
        self._profile.count("accepted_moves")

    def near(self, deadline):
        near = super().near(deadline)
        if near:
            self._profile.count("strict_checks_started")
        return near


class BatchProfile(D6Profile):
    """A fresh per-action profile also selects the opt-in layout factory."""

    def __init__(self, library: Path | None = None):
        super().__init__()
        self.library = library

    def layout(self, problem, poses, vertices, deadline):
        return self.measure("layout_build", _BatchLayout, problem, poses, vertices, deadline, self)


def run_d6_batch(problem, *, target_k, deadline, seed, source=(), library=None, profile=None,
                 variant="ils"):
    """Return a strict D6 pose proposal for the existing independent verifier."""
    if variant not in ("ils", "opportunity", "guided", "restart", "combined"):
        raise ValueError("batch layout requires an ILS variant")
    if profile is not None and library is not None:
        raise ValueError("specify the library on the profile or on the action")
    return run_d6(problem, target_k=target_k, deadline=deadline, seed=seed, source=source,
                  variant=variant, profile=profile if profile is not None else BatchProfile(library))
