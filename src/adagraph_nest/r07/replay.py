"""Local integration harness that replays candidate files through the parent."""

import argparse
from dataclasses import asdict
from hashlib import sha256
import json
from pathlib import Path
import sys
from time import monotonic, sleep

from .problem import MAX_INPUT_BYTES, MAX_OUTPUT_BYTES, ContractError, parse
from .supervisor import Budget, Limits, Phase, ProposalHeader, ProtocolError, Supervisor


def _read_capped(path: Path, cap: int) -> bytes:
    with path.open("rb") as stream:
        raw = stream.read(cap + 1)
    if len(raw) > cap:
        raise ContractError("file exceeds the configured byte limit")
    return raw


def _log(**event) -> None:
    print(json.dumps(event, separators=(",", ":")), file=sys.stderr)


def main() -> int:
    started = monotonic()
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("input", type=Path)
    cli.add_argument("candidates", type=Path, nargs="*")
    cli.add_argument("--seconds", type=float, default=10.0)
    args = cli.parse_args()
    span = args.seconds
    try:
        problem = parse(_read_capped(args.input, MAX_INPUT_BYTES))
        budget = Budget(
            deadline=started + span, dispatch_until=started + span * 0.5,
            verify_seconds=span * 0.2, reap_seconds=span * 0.03,
            emit_fixed_seconds=span * 0.02, emit_seconds_per_byte=1e-8,
            safety_seconds=span * 0.02,
        )
        supervisor = Supervisor(
            problem, budget=budget,
            limits=Limits(worker_cpu_tokens=1, worker_memory_bytes=MAX_OUTPUT_BYTES, max_pending=1),
        )
        lease = None
        if args.candidates:
            lease = supervisor.dispatch(
                until=started + span * 0.5, cpu_tokens=1, memory_bytes=MAX_OUTPUT_BYTES,
            )
        supervisor.close_dispatch()
        verifier_timed_out = False
        if lease is not None:
            for candidate in args.candidates:
                if monotonic() >= lease.until:
                    _log(event="replay_lease_expired")
                    break
                try:
                    raw = _read_capped(candidate, MAX_OUTPUT_BYTES)
                except (ContractError, OSError) as exc:
                    _log(event="candidate_read_failed", diagnostic=str(exc))
                    continue
                header = ProposalHeader(lease.action_id, problem.problem_digest, len(raw), sha256(raw).hexdigest())
                disposition = supervisor.offer(header, lambda limit: raw[:limit])
                _log(event="offer", byte_sha256=header.byte_sha256, disposition=disposition)
                if disposition != "queued":
                    continue
                while supervisor.phase != Phase.FINALIZE:
                    decision = supervisor.poll()
                    if decision is not None:
                        _log(event="verification", **asdict(decision))
                        verifier_timed_out |= decision.outcome == "verify_timeout"
                        break
                    sleep(0.001)
            supervisor.reaped(lease.action_id)
        cleanup_until = supervisor.begin_finalize()
        if verifier_timed_out:
            sleep(max(0.0, cleanup_until - monotonic()))
        final = supervisor.emit(sys.stdout.buffer)
        _log(
            event="final", n=supervisor.best.n, **asdict(final),
            byte_sha256=supervisor.best.token.byte_sha256, model_id=supervisor.best.token.model_id,
        )
        return 2 if final.cleanup_overrun or final.deadline_missed else 0
    except (OSError, ProtocolError, ValueError) as exc:
        _log(event="replay_error", diagnostic=str(exc))
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
