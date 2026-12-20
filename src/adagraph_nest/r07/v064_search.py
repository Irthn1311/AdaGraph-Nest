"""Bounded quota-first frontier insertion from a controller-admitted snapshot."""

from collections import Counter
from dataclasses import dataclass
from hashlib import sha256
from itertools import islice
from math import isfinite
from random import Random
import re
from time import monotonic

from .finite import _Deadline, _check_time
from .graph_profiles import _SpatialIndex
from .problem import ContractError, MAX_OUTPUT_BYTES, Pose, Problem, serialize
from .search_geometry import SearchGeometry, TransformedShape
from .state import GeometryPolicy
from .v063_geometry import GAP, audit_layout, inside_repair_band, nudge_walls, project_clearance
from .v063_repair import _issue_counts, _trim_indices
from .v063_state import read_verified_wire, reconstruct_seed
from .v064_geometry import frontier, orientations

OPERATOR = "quota-frontier"
_MAX_RELEASES = 2  # Strict import trims and at most one voluntary relocation share this allowance.
_GAP_PROBES = 32
_CONTACT_PROBES = 48
_RELOCATION_TRIALS = 4  # Per sweep, before considering a restart in the opposite corner.
_RELOCATION_PROBES = 24


@dataclass(frozen=True, slots=True)
class _Placed:
    pose: Pose
    shape: TransformedShape


class _Sweep:
    def __init__(self, problem, geometry, core, index, options, stats, deadline, *,
                 from_right, from_top, can_relocate):
        self.problem = problem
        self.geometry = geometry
        self.core = core
        self.index = index
        self.options = options
        self.stats = stats
        self.deadline = deadline
        self.from_right = from_right
        self.from_top = from_top
        self.relocation_trials_left = _RELOCATION_TRIALS if can_relocate else 0
        self.relocated = None
        self.added = []
        self.core_boxes = tuple(tuple(map(float, item.shape.bbox)) for item in core)

    def _probes(self, kind, uid, *, contacts=False, skip=None, extra=None):
        boxes = [box for i, box in enumerate(self.core_boxes) if i != self.relocated and i != skip]
        boxes.extend(tuple(map(float, item.shape.bbox)) for item in self.added)
        if extra is not None:
            boxes.append(tuple(map(float, extra.shape.bbox)))
        for option, x, y in frontier(self.options[kind], tuple(sorted(boxes)), self.problem,
                                     from_right=self.from_right, from_top=self.from_top,
                                     deadline=self.deadline, contacts=contacts):
            yield _Placed(*option.place(x, y, uid))

    def _pair_clear(self, first, second, stats):
        _check_time(self.deadline)
        verdict = self.geometry.relation(first.shape, second.shape)
        if verdict != "COMPATIBLE":
            stats[f"pair_{verdict.lower()}"] += 1
        return verdict == "COMPATIBLE"

    def _screen(self, candidate, stats, *, skip=None, extra=None):
        """Return feasibility and, when unique, the retained source blocker."""
        _check_time(self.deadline)
        verdict = self.geometry.wall(candidate.shape)
        if verdict != "COMPATIBLE":
            stats[f"wall_{verdict.lower()}"] += 1
            return False, None
        if extra is not None and not self._pair_clear(candidate, extra, stats):
            return False, None
        if any(not self._pair_clear(candidate, other, stats) for other in self.added):
            return False, None
        blocker = None
        for i in self.index.neighbors(candidate.shape, None):
            if i == skip or i == self.relocated:
                continue
            if not self._pair_clear(self.core[i], candidate, stats):
                if blocker is not None:
                    return False, None
                blocker = i
        return blocker is None, blocker

    def _relocate(self, candidate, blocker, stats):
        self.relocation_trials_left -= 1
        stats["relocation_trials"] += 1
        old = self.core[blocker].pose
        rehome_stats = self.stats[old.type_index]
        probes = self._probes(old.type_index, old.uid, skip=blocker, extra=candidate)
        for moved in islice(probes, _RELOCATION_PROBES):
            rehome_stats["relocation_probes"] += 1
            clean, _ = self._screen(moved, rehome_stats, skip=blocker, extra=candidate)
            if clean:
                self.relocated = blocker
                self.added.extend((candidate, moved))
                return True
        return False

    def insert(self, kind):
        uid = f"v064:{len(self.added)}"
        stats = self.stats[kind]
        for candidate in islice(self._probes(kind, uid), _GAP_PROBES):
            stats["gap_probes"] += 1
            clean, _ = self._screen(candidate, stats)
            if clean:
                self.added.append(candidate)
                return True

        blocked = {}
        for candidate in islice(self._probes(kind, uid, contacts=True), _CONTACT_PROBES):
            stats["contact_probes"] += 1
            clean, blocker = self._screen(candidate, stats)
            if clean:
                self.added.append(candidate)
                return True
            if blocker is not None:
                stats["single_source_blocker_probes"] += 1
                if self.relocated is None and len(blocked) < self.relocation_trials_left:
                    blocked.setdefault(blocker, candidate)

        for blocker, candidate in blocked.items():
            if self._relocate(candidate, blocker, stats):
                return True
        return False

    def poses(self):
        return tuple(item.pose for i, item in enumerate(self.core) if i != self.relocated) + tuple(
            item.pose for item in self.added
        )


def _piece_order(problem, core, options, needed):
    left = min((item.shape.bbox[0] for item in core), default=problem.L)
    bottom = min((item.shape.bbox[1] for item in core), default=problem.W)
    right = max((item.shape.bbox[2] for item in core), default=0)
    top = max((item.shape.bbox[3] for item in core), default=0)
    open_x = float(max(left, problem.L - right) - GAP) if core else problem.L
    open_y = float(max(bottom, problem.W - top) - GAP) if core else problem.W
    ranks = []
    features = []
    for kind, (required, angles) in enumerate(zip(needed, options, strict=True)):
        spans = [option.size for option in angles]
        supported = sum(w <= open_x or h <= open_y for w, h in spans)
        smallest = min((w * h for w, h in spans), default=0.0)
        features.append(dict(type_index=kind, requested=required, sheet_fit_orientations=len(spans),
                             strip_fit_orientations=supported, min_box_area_mm2=smallest))
        ranks.append((supported / required, len(spans) / required, -smallest, kind))
    return [kind for *_, kind in sorted(ranks)], features, (left, bottom, right, top)


def run_escape(problem: Problem, *, raw: bytes, source_sha256: str, target_k: int, deadline: float,
               seed: int, diagnostic: dict | None = None) -> bytes | None:
    """Return unverified wire bytes for exactly k+1 kits, or None.

    The caller supplies a source it has already verified for this problem. The
    digest binds those exact bytes. Use an isolated worker with a hard cutoff,
    then admit only an independent verification of the returned bytes.
    """
    if type(target_k) is not int or target_k < 1 or type(seed) is not int or not isfinite(deadline):
        raise ValueError("escape requires a positive integer target, integer seed and finite deadline")
    if not isinstance(source_sha256, str) or not re.fullmatch(r"[0-9a-f]{64}", source_sha256):
        raise ValueError("source_sha256 must be a lowercase SHA-256 digest")
    report = {} if diagnostic is None else diagnostic
    durations = {}
    report.update(operator=OPERATOR, target_k=target_k, seed=seed, problem_digest=problem.problem_digest,
                  expected_source_sha256=source_sha256, phases_seconds=durations)
    phase = "wire"
    began = monotonic()
    best_missing = None

    def advance(next_phase):
        nonlocal phase, began
        now = monotonic()
        durations[phase] = now - began
        phase, began = next_phase, now
        _check_time(deadline)

    def finish(status, reason):
        durations[phase] = monotonic() - began
        report.update(status=status, phase=phase, reason=reason)
        if best_missing is not None:
            report["missing_types"] = [dict(type_index=i, missing=count)
                                       for i, count in enumerate(best_missing) if count]

    try:
        _check_time(deadline)
        wire = read_verified_wire(problem, raw)
        report.update(source_n=wire.n, source_sha256=wire.sha256, source_poses=len(wire.placements))
        if wire.sha256 != source_sha256:
            finish("import_failed", "source_digest_mismatch")
            return None
        if target_k != wire.n + 1:
            finish("import_failed", "target_is_not_next_kit")
            return None
        advance("fit")
        geometry = SearchGeometry(problem, GeometryPolicy("sheet", (0, 0, problem.L, problem.W)))
        source = reconstruct_seed(problem, wire, geometry, deadline=deadline)

        advance("seed_audit")
        nudged = nudge_walls(problem, geometry, source, source.poses, deadline=deadline)
        layout = audit_layout(problem, geometry, nudged, seed=source, deadline=deadline)
        report.update(seed_nudged=sum(first != second for first, second in zip(source.poses, nudged)),
                      seed_audited_pairs=layout.pair_checks, seed_issues=_issue_counts(layout.issues))
        if any(not inside_repair_band(issue) for issue in layout.issues):
            finish("import_failed", "source_clearance_outside_repair_band")
            return None
        if not layout.strict_clean:
            advance("seed_projection")
            adjusted = project_clearance(problem, geometry, layout, seed=source, deadline=deadline)
            if len(adjusted.issues) < len(layout.issues) and all(map(inside_repair_band, adjusted.issues)):
                layout = adjusted
        report["seed_residual_issues"] = _issue_counts(layout.issues)
        trimmed = _trim_indices(layout.issues, _MAX_RELEASES)
        if trimmed is None:
            finish("import_failed", "strict_seed_release_limit")
            return None
        report["seed_trimmed"] = len(trimmed)

        advance("quota_features")
        core = tuple(_Placed(pose, shape) for i, (pose, shape) in enumerate(zip(layout.poses, layout.shapes))
                     if i not in trimmed)
        present = Counter(item.pose.type_index for item in core)
        needed = [target_k * piece.quantity - present[i] for i, piece in enumerate(problem.pieces)]
        best_missing = needed.copy()
        options = orientations(problem, geometry, source.poses, deadline)
        order, features, (left, bottom, right, top) = _piece_order(problem, core, options, needed)
        counts = [Counter() for _ in options]
        sweeps = []
        report.update(type_order=order, piece_opportunity=features, type_search=counts, sweeps=sweeps)
        _check_time(deadline)
        if any(not choice for choice in options):
            finish("search_miss", "sampled_orientations_lack_sheet_fit")
            return None

        advance("frontier")
        index = _SpatialIndex(tuple(item.shape for item in core), GAP)
        rng = Random(seed)
        from_right = left > problem.L - right if left != problem.L - right else bool(rng.getrandbits(1))
        from_top = bottom > problem.W - top if bottom != problem.W - top else bool(rng.getrandbits(1))
        total_needed = sum(needed)
        closest = total_needed
        for right_first, top_first in ((from_right, from_top), (not from_right, not from_top)):
            _check_time(deadline)
            sweep = _Sweep(problem, geometry, core, index, options, counts, deadline,
                           from_right=right_first, from_top=top_first, can_relocate=len(trimmed) < _MAX_RELEASES)
            entry = dict(from_right=right_first, from_top=top_first, inserted=0, relocated_type_index=None)
            sweeps.append(entry)
            missing = needed.copy()
            for kind in order:
                entry["active_type_index"] = kind
                for _ in range(needed[kind]):
                    if not sweep.insert(kind):
                        break
                    missing[kind] -= 1
                    entry["inserted"] += 1
                    if sweep.relocated is not None:
                        entry["relocated_type_index"] = core[sweep.relocated].pose.type_index
                    unfilled = total_needed - entry["inserted"]
                    if unfilled < closest:
                        closest = unfilled
                        best_missing = missing.copy()
                if missing[kind]:
                    entry["stalled_type_index"] = kind
                    break
            if not any(missing):
                break
        else:
            _check_time(deadline)
            finish("search_miss", "sampled_frontier_exhausted")
            return None

        advance("serialize")
        candidate = serialize(problem, sweep.poses())
        if len(candidate) > MAX_OUTPUT_BYTES:
            finish("output_failed", "candidate_exceeds_output_limit")
            return None
        digest = sha256(candidate).hexdigest()
        _check_time(deadline)
        report.update(candidate_sha256=digest, candidate_bytes=len(candidate))
        finish("proposal", "awaiting_independent_verifier")
        return candidate
    except _Deadline:
        finish("deadline", "search_deadline")
    except (ContractError, OverflowError):
        if phase in ("wire", "fit", "seed_audit", "seed_projection"):
            finish("import_failed", "source_geometry" if phase != "wire" else "source_wire")
        elif phase == "serialize":
            finish("output_failed", "candidate_serialization")
        else:
            raise
    return None
