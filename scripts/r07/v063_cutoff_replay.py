"""Reference-check a bounded sample of archived admission cutoffs for diagnosis."""

import argparse
from collections import Counter, defaultdict, deque
from hashlib import sha256
import json
from pathlib import Path
from time import monotonic

from adagraph_nest.r07.framing import read_bounded_file
from adagraph_nest.r07.isolated_verify import IsolatedVerifier
from adagraph_nest.r07.problem import MAX_INPUT_BYTES, MAX_OUTPUT_BYTES, ContractError, parse
from adagraph_nest.r07.v06_host import topology
from adagraph_nest.r07.v06_registry import _run_directory
from v061_measure import read
from v062_campaign import require
from v062_evidence import read_phase
from v063_campaign import STAGE

TRIALS = {"verify-final", "verify-snapshot", "coordinator-admission"}


def _cutoffs(phase):
    for row in phase.rows:
        input_path = _run_directory(phase.root, row)
        for path in sorted((input_path.parent / "work").rglob("invocation.json")):
            trial = path.parent
            candidate = trial / "candidate.json"
            if trial.name not in TRIALS or not candidate.is_file():
                continue
            invocation = read(path)
            if invocation["status"] != "timed_out" and invocation["deadline_met"]:
                continue
            if not invocation["cleanup_confirmed"]:
                continue
            receipt = trial.parent / "receipt.json"
            target = read(receipt).get("target_k") if receipt.is_file() else None
            raw = read_bounded_file(candidate, MAX_OUTPUT_BYTES)
            digest = sha256(raw).hexdigest()
            yield (input_path, candidate, digest, target, row, trial.name)


def _stratified_sample(entries, count):
    by_arm = defaultdict(deque)
    for entry in entries:
        by_arm[entry[4]["arm_id"]].append(entry)
    seen = set()
    while by_arm and count:
        for queue in tuple(by_arm.values()):
            while queue:
                entry = queue.popleft()
                signature = entry[4]["problem_digest"], entry[2]
                if signature not in seen:
                    seen.add(signature)
                    yield entry
                    count -= 1
                    break
            if not count:
                return
        by_arm = {arm: queue for arm, queue in by_arm.items() if queue}


def replay(workspace, source, output, limit):
    private = (workspace / STAGE / "private").resolve()
    require(source.is_relative_to(private) and output.is_relative_to(private) and not output.exists(),
            "diagnostics require a completed local phase and new private output")
    phase = read_phase(source)
    cutoffs = list(_cutoffs(phase))
    cpu = min(topology(), key=lambda core: (core.efficiency_class, -core.one_thread))
    output.mkdir(parents=True)
    observations = []
    for index, (input_path, candidate_path, digest, target, row, stage) in enumerate(_stratified_sample(cutoffs, limit), 1):
        directory = output / f"sample-{index:04d}"
        directory.mkdir()
        solver_input = parse(read_bounded_file(input_path, MAX_INPUT_BYTES))
        raw = read_bounded_file(candidate_path, MAX_OUTPUT_BYTES)
        require(sha256(raw).hexdigest() == digest and solver_input.problem_digest == row["problem_digest"],
                "archived candidate or input changed")
        verifier = IsolatedVerifier(input_path, directory, 512 << 20, affinity_mask=cpu.one_thread)
        started = monotonic()
        try:
            token = verifier(solver_input, raw, MAX_OUTPUT_BYTES, deadline=started + 24)
            if token.verdict != "VALID":
                outcome = token.verdict.lower()
            elif target is None:
                outcome = "valid_no_target_in_receipt"
            else:
                outcome = "valid_target" if token.n == target else "valid_wrong_target"
        except TimeoutError:
            token, outcome = None, "retrospective_timeout"
        except (ContractError, OSError):
            token, outcome = None, "retrospective_verifier_failure"
        observations.append({"case": row["case_id"], "arm": row["arm_id"], "run": row["run"],
                             "attempt": row["attempt"], "role": stage, "candidate": str(candidate_path),
                             "candidate_sha256": digest, "target": target, "n": token.n if token else None,
                             "retrospective_outcome": outcome, "seconds": monotonic() - started})
    (output / "replay-private.json").write_text(json.dumps(observations, indent=2) + "\n", encoding="utf-8", newline="\n")
    aggregate = {"phase": source.name, "archived_cutoff_records": len(cutoffs),
                 "unique_input_candidate_pairs": len({(entry[4]["problem_digest"], entry[2]) for entry in cutoffs}),
                 "rechecked": len(observations), "observed_outcomes": Counter(row["retrospective_outcome"] for row in observations),
                 "affinity_mask": cpu.one_thread, "core_class": cpu.efficiency_class}
    (output / "summary-public.json").write_text(json.dumps(aggregate, indent=2) + "\n", encoding="utf-8", newline="\n")
    return aggregate


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--workspace", required=True, type=Path)
    parser.add_argument("--phase", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--limit", type=int, default=12)
    args = parser.parse_args()
    if not 1 <= args.limit <= 50:
        parser.error("choose between one and 50 retrospective checks")
    try:
        result = replay(args.workspace.resolve(strict=True), args.phase.resolve(strict=True), args.output.resolve(), args.limit)
    except (OSError, ValueError, KeyError) as exc:
        parser.exit(2, f"{exc}\n")
    print(json.dumps(result))


if __name__ == "__main__":
    main()
