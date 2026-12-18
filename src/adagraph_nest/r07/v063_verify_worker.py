"""Opt-in verifier child for a coordinator-managed Job and action lease."""

import argparse
from dataclasses import asdict
from functools import partial
import json
from pathlib import Path
import re
import sys

from . import verifier as reference
from .framing import read_bounded_file
from .phase_profile import PhaseProfile
from .problem import MAX_INPUT_BYTES, MAX_OUTPUT_BYTES, ContractError, parse

_DIGEST = re.compile(r"[0-9a-fA-F]{64}")


def _load_filter(path, pin):
    from ctypes import ArgumentError

    from .v063_native_verifier import AdmissionPairFilter

    if path is None or pin is None:
        return None, "library path and SHA-256 pin are required for native execution"
    if not path.is_absolute() or not _DIGEST.fullmatch(pin):
        return None, "expected an absolute library path and a SHA-256 pin"
    try:
        backend = AdmissionPairFilter(path, expected_sha256=pin.lower())
    except ArgumentError:
        return None, "native library ABI call failed"
    return backend, backend.unavailable_reason


def _write_receipt(path: str, data) -> None:
    try:
        Path(path).write_text(json.dumps(data), encoding="utf-8")
    except OSError:
        pass  # Diagnostics are outside the VerifyResult contract.


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("problem", type=Path)
    parser.add_argument("candidate", type=Path)
    parser.add_argument("--limit", type=int, default=MAX_OUTPUT_BYTES)
    parser.add_argument("--phase-profile", action="store_true")
    parser.add_argument("--variant", choices=("reference", "hybrid", "hybrid-fit"), default="reference")
    parser.add_argument("--native-library", type=Path)
    parser.add_argument("--native-library-sha256")
    args = parser.parse_args(argv)
    if not 0 < args.limit <= MAX_OUTPUT_BYTES:
        return 2

    phases = PhaseProfile(args.phase_profile)
    geometry = reference.VerificationProfile() if args.phase_profile else None
    backend = native = fit_stats = fallback = None
    effective = None
    try:
        with phases.measure("problem_read_parse"):
            problem = parse(read_bounded_file(args.problem, MAX_INPUT_BYTES))
        with phases.measure("candidate_read"):
            raw = read_bounded_file(args.candidate, args.limit)
        if args.variant != "reference":
            from .v063_native_verifier import NativePairFailure, NativeProfile, verify_hybrid

            with phases.measure("native_library_load"):
                backend, fallback = _load_filter(args.native_library, args.native_library_sha256)
            if backend is not None and backend.available:
                native = NativeProfile() if args.phase_profile else None
                fit_walls = reference._fit_and_check_walls
                if args.variant == "hybrid-fit":
                    from .v063_fit_wall import FitWallProfile, fit_and_check_walls

                    fit_stats = FitWallProfile() if args.phase_profile else None
                    fit_walls = partial(fit_and_check_walls, stats=fit_stats)
                try:
                    with phases.measure("reference_verify"):
                        token = verify_hybrid(
                            problem, raw, backend, max_bytes=args.limit,
                            geometry=geometry, native=native, fit_and_check_walls=fit_walls,
                        )
                    effective = args.variant
                except NativePairFailure as exc:
                    fallback = str(exc)
                    geometry = reference.VerificationProfile() if args.phase_profile else None
        if effective is None:
            if fallback is not None:
                print(f"v063 verifier fallback: {fallback}", file=sys.stderr, flush=True)
            with phases.measure("reference_verify"):
                token = reference.verify_bytes(problem, raw, max_bytes=args.limit, profile=geometry)
            effective = "reference"
        with phases.measure("token_serialize_write"):
            print(json.dumps(asdict(token), default=str, separators=(",", ":")), flush=True)
        return 0
    except (OSError, ContractError) as exc:
        print(str(exc), file=sys.stderr)
        return 2
    finally:
        phases.write(Path("verifier-phases.json"))
        if geometry is not None:
            _write_receipt("verifier-geometry.json", asdict(geometry))
        if args.variant != "reference":
            receipt = {
                "requested_variant": args.variant,
                "effective_variant": effective,
                "library_sha256": backend.library_sha256 if backend is not None else None,
                "fallback_reason": fallback,
            }
            if args.phase_profile:
                receipt["fit_walls"] = asdict(fit_stats) if fit_stats is not None else None
                receipt["pairs"] = None if native is None else {
                    "packed_points": native.packed_points,
                    "certified": native.pairs_certified,
                    "exact": native.pairs_exact,
                    "unsupported": native.pairs_unsupported,
                    "marshal_ns": native.marshal_ns,
                    "ffi_ns": native.ffi_ns,
                    "exact_gap_ns": native.exact_gap_ns,
                }
            _write_receipt("verifier-native.json", receipt)


if __name__ == "__main__":
    raise SystemExit(main())
