"""Explicitly opt-in A2.6 gap filter and reference shadow, for offline research."""

import ctypes
from dataclasses import dataclass
from hashlib import sha256
from pathlib import Path
from time import perf_counter_ns

from . import verifier as reference
from .problem import ContractError, MAX_INPUT_BYTES, Problem, parse, parse_output, waste_area_interval

_SCALE = 1_000_000
_MAX_X = 6000 * _SCALE + 1
_MAX_Y = 1500 * _SCALE + 1
_MAX_GAP = 1501 * _SCALE + 4


class _Point(ctypes.Structure):
    _fields_ = [("x", ctypes.c_int64), ("y", ctypes.c_int64)]


def _floor_tick(value):
    return value.numerator * _SCALE // value.denominator


def _pack(solid: reference._Solid):
    count = len(solid.points)
    if count != 1 and not 3 <= count <= 256:
        return None
    points = (_Point * count)()
    for dst, (x, y) in zip(points, solid.points):
        qx, qy = _floor_tick(x), _floor_tick(y)
        if not (-1 <= qx <= _MAX_X and -1 <= qy <= _MAX_Y):
            return None
        dst.x, dst.y = qx, qy
    return points


@dataclass(slots=True)
class NativeProfile:
    """Use a fresh instance per call. Gap timing includes marshaling, FFI and fallback."""

    hash_and_parse_ns: int = 0
    fit_and_wall_ns: int = 0
    gap_ns: int = 0
    marshal_ns: int = 0
    ffi_ns: int = 0
    exact_gap_ns: int = 0
    score_ns: int = 0
    placements: int = 0
    packed_points: int = 0
    pairs_certified: int = 0
    pairs_exact: int = 0
    pairs_unsupported: int = 0
    ffi_failures: int = 0
    reference_only: bool = False


@dataclass(frozen=True, slots=True)
class ShadowResult:
    oracle: reference.VerifyResult
    hybrid: reference.VerifyResult

    @property
    def agrees(self) -> bool:
        return self.oracle == self.hybrid

    @property
    def false_accept(self) -> bool:
        return self.hybrid.verdict == "VALID" and self.oracle.verdict != "VALID"


class NativeVerifier:
    """Use an explicitly supplied, locally trusted C-ABI v1 library.

    A missing or incompatible library leaves the entire exact reference path
    available. Call shadow() for an independently evaluated reference result.
    """

    def __init__(self, path: str | Path | None = None, *, expected_sha256: str | None = None):
        self.library_sha256: str | None = None
        self.unavailable_reason: str | None = None
        self._clear = None
        if path is None:
            self.unavailable_reason = "library not supplied"
            return
        if (reference.MODEL_ID, reference.VERIFIER_VERSION) != (
            "r07-fitted-solid-epsilon-v1", "agn.r07.verifier.v2",
        ):
            self.unavailable_reason = "unsupported reference model/version"
            return
        try:
            library_path = Path(path).resolve(strict=True)
            self.library_sha256 = sha256(library_path.read_bytes()).hexdigest()
            if expected_sha256 is not None and self.library_sha256 != expected_sha256:
                self.unavailable_reason = "library SHA-256 mismatch"
                return
            library = ctypes.CDLL(str(library_path))
            abi = library.agn_v062_verifier_abi
            abi.argtypes = []
            abi.restype = ctypes.c_uint32
            if abi() != 1:
                self.unavailable_reason = "unsupported library ABI"
                return
            clear = library.agn_v062_pair_clear
            clear.argtypes = [
                ctypes.POINTER(_Point), ctypes.c_uint32, ctypes.POINTER(_Point),
                ctypes.c_uint32, ctypes.c_int64,
            ]
            clear.restype = ctypes.c_int
            self._library = library
            self._clear = clear
        except (OSError, AttributeError, ValueError, RuntimeError) as exc:
            self.unavailable_reason = f"library unavailable: {exc}"

    @property
    def available(self) -> bool:
        return self._clear is not None

    def verify_raw(
        self, raw_input: bytes, raw: bytes, *,
        max_input_bytes: int = MAX_INPUT_BYTES, max_bytes: int = reference.DEFAULT_MAX_BYTES,
        profile: NativeProfile | None = None,
    ) -> reference.VerifyResult:
        """Parse raw input with R0.7, including its ContractError behavior."""
        return self.verify_bytes(
            parse(raw_input, max_bytes=max_input_bytes), raw, max_bytes=max_bytes, profile=profile,
        )

    def verify_bytes(
        self, problem: Problem, raw: bytes, *, max_bytes: int = reference.DEFAULT_MAX_BYTES,
        profile: NativeProfile | None = None,
    ) -> reference.VerifyResult:
        if not self.available:
            if profile is not None:
                profile.reference_only = True
            return reference.verify_bytes(problem, raw, max_bytes=max_bytes)

        started = perf_counter_ns()
        byte_digest = sha256(raw).hexdigest()

        def result(verdict, diagnostic, n=None, wa=None):
            return reference.VerifyResult(
                verdict, n, byte_digest, problem.problem_digest, reference.MODEL_ID,
                reference.VERIFIER_VERSION, wa, diagnostic,
            )

        try:
            placements = parse_output(problem, raw, max_bytes=max_bytes)
        except ContractError as exc:
            return result("INVALID", f"output contract: {exc}")
        finally:
            if profile is not None:
                now = perf_counter_ns()
                profile.hash_and_parse_ns = now - started
                started = now

        if profile is not None:
            profile.placements = len(placements)
        try:
            solids = reference._fit_and_check_walls(problem, placements, None)
        except reference._GeometryFailure as exc:
            return result(exc.verdict, str(exc))
        finally:
            if profile is not None:
                now = perf_counter_ns()
                profile.fit_and_wall_ns = now - started
                started = now

        try:
            self._check_gaps(solids, profile)
        except reference._GeometryFailure as exc:
            return result(exc.verdict, str(exc))
        finally:
            if profile is not None:
                now = perf_counter_ns()
                profile.gap_ns = now - started
                started = now

        n = len({placement.set_id for placement in placements})
        verified = result("VALID", "", n, waste_area_interval(problem, n))
        if profile is not None:
            profile.score_ns = perf_counter_ns() - started
        return verified

    def _check_gaps(self, solids: list[reference._Solid], profile: NativeProfile | None) -> None:
        packed = {}
        for first, second in reference._nearby_pairs(solids):
            a, b = solids[first], solids[second]
            if profile is not None:
                started = perf_counter_ns()
            for index, solid in ((first, a), (second, b)):
                if index not in packed:
                    points = packed[index] = _pack(solid)
                    if profile is not None and points is not None:
                        profile.packed_points += len(points)
            # Each quantized point moves by less than sqrt(2) ticks. The
            # distance between two interpolated primitives changes by <3 ticks.
            error = a.error + b.error
            extra_ticks = -(-error.numerator * _SCALE // error.denominator)
            gap = _SCALE - 1 + (a.radius + b.radius) * _SCALE + extra_ticks + 3
            pa, pb = packed[first], packed[second]
            if profile is not None:
                now = perf_counter_ns()
                profile.marshal_ns += now - started
                started = now

            if pa is not None and pb is not None and 0 < gap <= _MAX_GAP:
                try:
                    clear = self._clear(pa, len(pa), pb, len(pb), gap) == 1
                except OSError:
                    clear = False
                    if profile is not None:
                        profile.ffi_failures += 1
                if profile is not None:
                    profile.ffi_ns += perf_counter_ns() - started
                if clear:
                    if profile is not None:
                        profile.pairs_certified += 1
                    continue
            elif profile is not None:
                profile.pairs_unsupported += 1

            if profile is not None:
                started = perf_counter_ns()
            verdict = reference._gap_failure(a, b)
            if profile is not None:
                profile.pairs_exact += 1
                profile.exact_gap_ns += perf_counter_ns() - started
            if verdict == "INVALID":
                raise reference._GeometryFailure(verdict, f"placements {first}, {second}: solid gap below tolerance")
            if verdict == "UNKNOWN":
                raise reference._GeometryFailure(verdict, f"placements {first}, {second}: gap enclosure straddles tolerance")

    def shadow(
        self, problem: Problem, raw: bytes, *, max_bytes: int = reference.DEFAULT_MAX_BYTES,
        profile: NativeProfile | None = None,
    ) -> ShadowResult:
        oracle = reference.verify_bytes(problem, raw, max_bytes=max_bytes)
        hybrid = self.verify_bytes(problem, raw, max_bytes=max_bytes, profile=profile)
        return ShadowResult(oracle, hybrid)
