"""Run the independent reference verifier inside a bounded Windows job."""

import argparse
from dataclasses import asdict
from fractions import Fraction
import json
from pathlib import Path
import sys
from time import monotonic

from .framing import read_bounded_file
from .phase_profile import PhaseProfile
from .problem import MAX_INPUT_BYTES, MAX_OUTPUT_BYTES, ContractError, Problem, parse
from .runner import run_invocation
from .verifier import MODEL_ID, VERIFIER_VERSION, VerificationProfile, VerifyResult, verify_bytes

_MAX_TOKEN_BYTES = 4096


def _read_token(path: Path) -> VerifyResult:
    try:
        token = VerifyResult(**json.loads(read_bounded_file(path, _MAX_TOKEN_BYTES)))
        if (
            token.model_id != MODEL_ID or token.verifier_version != VERIFIER_VERSION
            or token.verdict not in ("VALID", "INVALID", "UNKNOWN") or type(token.diagnostic) is not str
        ):
            raise ContractError("wrong isolated verifier model or verdict")
        if token.verdict != "VALID":
            if token.n is not None or token.wa_interval is not None:
                raise ContractError("score supplied without a valid verdict")
            return token
        if type(token.n) is not int or token.n < 0 or type(token.wa_interval) is not list or len(token.wa_interval) != 2:
            raise ContractError("invalid isolated verifier score")
        lo, hi = (Fraction(bound) for bound in token.wa_interval)
        if lo > hi:
            raise ContractError("reversed waste area interval")
        return VerifyResult(
            token.verdict, token.n, token.byte_sha256, token.problem_digest, token.model_id,
            token.verifier_version, (lo, hi), token.diagnostic,
        )
    except (TypeError, ValueError, ZeroDivisionError, RecursionError) as exc:
        raise ContractError("malformed isolated verifier response") from exc


class IsolatedVerifier:
    def __init__(self, problem_path: Path, sandbox: Path, memory_bytes: int, *, profile_phases: bool = False,
                 affinity_mask: int | None = None):
        self.problem_path = problem_path
        self.sandbox = sandbox
        self.memory_bytes = memory_bytes
        self.profile_phases = profile_phases
        self.affinity_mask = affinity_mask
        self._next = 1

    def _worker_command(self) -> tuple[str, ...]:
        return ("adagraph_nest.r07.isolated_verify",)

    def __call__(self, problem: Problem, raw: bytes, limit: int, deadline: float) -> VerifyResult:
        trial = self.sandbox / f"verify-{self._next:04d}"
        self._next += 1
        trial.mkdir()
        candidate = trial / "candidate.json"
        token_path = trial / "token.json"
        profile = PhaseProfile(self.profile_phases)
        with profile.measure("candidate_stage_write"):
            candidate.write_bytes(raw)
        remaining = deadline - monotonic()
        if remaining <= 0:
            raise TimeoutError("verifier deadline passed before spawn")
        argv = [sys.executable, "-m", *self._worker_command(), str(self.problem_path),
                str(candidate), "--limit", str(limit)]
        if self.profile_phases:
            argv.append("--phase-profile")
        with profile.measure("verifier_job"):
            result = run_invocation(
                argv, cwd=trial, stdout_path=token_path, stderr_path=trial / "verifier.stderr",
                wall_seconds=remaining, job_memory_limit_bytes=self.memory_bytes,
                **({"job_affinity_mask": self.affinity_mask} if self.affinity_mask is not None else {}),
            )
        (trial / "invocation.json").write_text(
            json.dumps({**asdict(result), "deadline_met": result.deadline_met}, indent=2), encoding="utf-8",
        )
        if result.status == "timed_out" or not result.deadline_met:
            profile.write(trial / "verify-bridge-phases.json")
            raise TimeoutError("isolated verifier deadline or cleanup")
        if result.status != "exited" or result.returncode != 0 or result.errors:
            profile.write(trial / "verify-bridge-phases.json")
            raise ContractError("isolated verifier process failure")
        with profile.measure("token_read_validate"):
            token = _read_token(token_path)
        profile.write(trial / "verify-bridge-phases.json")
        if token.problem_digest != problem.problem_digest:
            raise ContractError("incorrect isolated verifier problem")
        return token


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("problem", type=Path)
    parser.add_argument("candidate", type=Path)
    parser.add_argument("--limit", type=int, default=MAX_OUTPUT_BYTES)
    parser.add_argument("--phase-profile", action="store_true")
    args = parser.parse_args()
    if not 0 < args.limit <= MAX_OUTPUT_BYTES:
        return 2
    profile = PhaseProfile(args.phase_profile)
    geometry_profile = VerificationProfile() if args.phase_profile else None
    try:
        with profile.measure("problem_read_parse"):
            problem = parse(read_bounded_file(args.problem, MAX_INPUT_BYTES))
        with profile.measure("candidate_read"):
            raw = read_bounded_file(args.candidate, args.limit)
        with profile.measure("reference_verify"):
            token = verify_bytes(problem, raw, max_bytes=args.limit, profile=geometry_profile)
        with profile.measure("token_serialize_write"):
            print(json.dumps(asdict(token), default=str, separators=(",", ":")), flush=True)
        return 0
    except (OSError, ContractError) as exc:
        print(str(exc), file=sys.stderr)
        return 2
    finally:
        profile.write(Path("verifier-phases.json"))
        if geometry_profile is not None:
            try:
                Path("verifier-geometry.json").write_text(json.dumps(asdict(geometry_profile)), encoding="utf-8")
            except OSError:
                pass


if __name__ == "__main__":
    raise SystemExit(main())
