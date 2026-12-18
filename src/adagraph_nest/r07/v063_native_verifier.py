"""Admission-side orchestration for the opt-in R0.7 native pair filter."""

from ctypes import ArgumentError
from hashlib import sha256
from time import perf_counter_ns

from . import verifier as reference
from .problem import ContractError, parse_output, waste_area_interval
from .v062_native_verifier import NativeProfile, NativeVerifier


class NativePairFailure(RuntimeError):
    """A recoverable FFI fault requiring a fresh evaluation by the oracle."""


class AdmissionPairFilter(NativeVerifier):
    """Use the A2 ABI and sweep, but retire a faulty library for this token."""

    def __init__(self, path, *, expected_sha256: str):
        super().__init__(path, expected_sha256=expected_sha256)
        clear = self._clear
        if clear is None:
            return

        def checked_clear(*args):
            try:
                answer = clear(*args)
            except (ArgumentError, OSError) as exc:
                raise NativePairFailure("native pair call failed") from exc
            if answer not in (0, 1):
                raise NativePairFailure("unexpected native pair status")
            return answer

        self._clear = checked_clear


def verify_hybrid(
    problem, candidate, backend: AdmissionPairFilter, *, max_bytes: int,
    geometry: reference.VerificationProfile | None = None,
    native: NativeProfile | None = None,
    fit_and_check_walls=reference._fit_and_check_walls,
) -> reference.VerifyResult:
    # Keep the oracle independent. Helpers, exit precedence and score are the
    # same; only the proof that an otherwise exact check may be skipped differs.
    if not backend.available:
        raise NativePairFailure("native pair filter unavailable")
    if geometry is not None:
        started = perf_counter_ns()
    candidate_digest = sha256(candidate).hexdigest()

    def result(verdict, diagnostic, n=None, wa=None):
        return reference.VerifyResult(
            verdict, n, candidate_digest, problem.problem_digest,
            reference.MODEL_ID, reference.VERIFIER_VERSION, wa, diagnostic,
        )

    try:
        placements = parse_output(problem, candidate, max_bytes=max_bytes)
    except ContractError as exc:
        return result("INVALID", f"output contract: {exc}")
    finally:
        if geometry is not None:
            now = perf_counter_ns()
            geometry.hash_and_parse_ns += now - started
            started = now

    if geometry is not None:
        geometry.placements_decoded += len(placements)
    try:
        solids = fit_and_check_walls(problem, placements, geometry)
    except reference._GeometryFailure as exc:
        return result(exc.verdict, str(exc))
    finally:
        if geometry is not None:
            now = perf_counter_ns()
            geometry.fit_and_wall_ns += now - started
            started = now

    try:
        backend._check_gaps(solids, native)
    except reference._GeometryFailure as exc:
        return result(exc.verdict, str(exc))
    finally:
        if geometry is not None:
            now = perf_counter_ns()
            geometry.sweep_and_gap_ns += now - started
            started = now
            if native is not None:
                geometry.narrowphase_ns += native.ffi_ns + native.exact_gap_ns
                geometry.gap_checks += native.pairs_certified + native.pairs_exact

    n = len({placement.set_id for placement in placements})
    wa = waste_area_interval(problem, n)
    if geometry is not None:
        geometry.score_ns += perf_counter_ns() - started
    return result("VALID", "", n, wa)
