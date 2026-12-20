"""Export D1 source-transfer evidence from a closed R0 phase without running solvers.

The retention measure is a multiset intersection of exact R0.7 wire placements
by piece type, circle center or ordered polygon vertices. It ignores kit labels
and placement order. A re-rounded or moved shape may fail to match. A match
can occur in the cold arm and does not identify an individual physical piece.
"""

import argparse
from collections import Counter, defaultdict
import csv
from dataclasses import asdict, dataclass
from hashlib import sha256
import json
from pathlib import Path
import re
import sqlite3
from tempfile import TemporaryDirectory

from adagraph_nest.r07.framing import read_bounded_file
from adagraph_nest.r07.isolated_verify import _read_token
from adagraph_nest.r07.problem import MAX_INPUT_BYTES, MAX_OUTPUT_BYTES, Problem, parse, parse_output, waste_area_interval
from adagraph_nest.r07.verifier import MODEL_ID, VERIFIER_VERSION
from adagraph_nest.r07.v06_registry import _read_verified, _run_directory
from adagraph_nest.r07.v06_registry_profile import JSON_LIMIT, distribution, object_document, seconds
from adagraph_nest.r07.v064_portfolio import CONDITIONED
from v062_evidence import PUBLIC_STATUS, read_phase
from v064_campaign import PROBES
from v064_results import _trace


DATASET = "AdaGraph-Nest ADA-DO-04 D1"
CONTROL = {
    "d1-team-warm": "d1-team-cold",
    **dict.fromkeys(("d1-full", "d1-selective", "d1-destroy", "d1-persistent"), "d1-native-cold"),
    **dict.fromkeys(("d1-geometry", "d1-d4", "d1-widen"), "d1-direct"),
}
OFFICIAL = re.compile(r"set_[0-9]{6}\.json")


@dataclass(frozen=True)
class Witness:
    name: str
    problem: Problem
    n: int
    digest: str
    poses: Counter

    @property
    def pose_count(self):
        return sum(self.poses.values())


@dataclass(frozen=True)
class Transfer:
    receipt_status: str
    import_stage: str
    submitted_poses: int | None = None
    acknowledged_poses: int | None = None
    source_conversion_seconds: float | None = None
    seed_read_seconds: float | None = None
    first_initialization_seconds: float | None = None
    native_search_seconds: float | None = None


def _need(condition, message):
    if not condition:
        raise ValueError(message)


def _within(root, path):
    path = (root / path).resolve()
    _need(path != root and path.is_relative_to(root), "evidence path leaves its containing directory")
    return path


def _document(path):
    return object_document(read_bounded_file(path, JSON_LIMIT))


def _sha(raw):
    return sha256(raw).hexdigest()


def _poses(problem, raw, n):
    placements = parse_output(problem, raw)
    _need(len({piece.set_id for piece in placements}) == n, "wire placement count differs from the verified quota")
    return Counter((piece.type_index, piece.center, piece.vertices) for piece in placements)


def _option(arm, flag):
    argv = arm["argv"]
    _need(argv.count(flag) == 1 and argv.index(flag) + 1 < len(argv), f"D1 recipe lacks one {flag} option")
    return argv[argv.index(flag) + 1]


def _artifact(phase, arm, path):
    return arm["artifacts"].get(str((phase.root / path).resolve()))


def _witnesses(phase, sources, arms):
    recorded = _document(_within(sources, "source-receipt-private.json"))["cases"]
    witnesses = {}
    for case_id, case in phase.cases.items():
        name = case_id + ".json"
        _need(OFFICIAL.fullmatch(name) and Path(case["input"]).name == name, "expected an official development name")
        problem = parse(read_bounded_file(phase.root / case["input"], MAX_INPUT_BYTES))
        ref = recorded[name]
        expected_input = case.get("sha256", phase.provenance.get("input_sha256_by_case", {}).get(case_id))
        _need(problem.source_sha256 == expected_input == ref.get("input_sha256", expected_input)
              and problem.problem_digest == ref.get("problem_digest", problem.problem_digest),
              f"{name}: source input identity differs")
        raw = read_bounded_file(_within(sources, name), MAX_OUTPUT_BYTES)
        token_path = _within(sources, Path("tokens", name))
        token = _read_token(token_path)
        digest, token_digest = _sha(raw), _sha(read_bounded_file(token_path, 4096))
        _need(token.verdict == "VALID" and type(ref["n"]) is int and token.n == ref["n"] > 0
              and token.problem_digest == problem.problem_digest
              and digest == token.byte_sha256 == ref["candidate_sha256"] and token_digest == ref["token_sha256"]
              and token.wa_interval == waste_area_interval(problem, token.n),
              f"{name}: witnessed source token or SHA-256 differs")
        for arm in arms.values():
            source = Path(_option(arm, "--conditioned-sources"), name)
            token_source = Path(_option(arm, "--conditioned-tokens"), name)
            _need(_artifact(phase, arm, source) == digest and _artifact(phase, arm, token_source) == token_digest,
                  f"{name}: source or token does not match a frozen arm pin")
        witnesses[case_id] = Witness(name, problem, token.n, digest, _poses(problem, raw, token.n))
    return witnesses


def _trace_metrics(phase, row, witness, operator, mode, verified_n):
    trace = [item["reported"] for item in _trace(phase, row)]

    def one(name, action_id=None):
        matches = [event for event in trace if event["event"] == name
                   and (action_id is None or event.get("action_id") == action_id)]
        _need(len(matches) <= 1, f"{witness.name}: ambiguous D1 {name} event")
        return matches[0] if matches else {}

    source = one("verification", 0)
    if source:
        _need(source.get("phase") == "conditioned_source" and source.get("outcome") == "committed"
              and source.get("b_before") == 0 and source.get("b_after") == witness.n
              and source["header"]["byte_sha256"] == witness.digest, f"{witness.name}: D1 trace used a different source")
    dispatch, outcome, commit = one("dispatch", 1), one("action_outcome", 1), one("verification", 1)
    target = witness.n + 1
    if dispatch:
        _need((dispatch.get("n"), dispatch.get("target_k"), dispatch.get("seed"),
               dispatch.get("operator"), dispatch.get("source_mode"), dispatch.get("target_mode"))
              == (witness.n, target, row["seed"], operator, mode, "exact"), f"{witness.name}: D1 dispatch differs")
    if outcome and verified_n is not None:
        _need(outcome.get("gain") == verified_n - witness.n, f"{witness.name}: action gain disagrees with the referee")
    action_time = seconds(outcome.get("seconds"))
    time_to_gain = None
    if commit and verified_n is not None:
        _need(verified_n == target and commit.get("outcome") == "committed"
              and (commit.get("b_before"), commit.get("b_after"), commit["header"]["byte_sha256"])
              == (witness.n, target, row["output_sha256"]), f"{witness.name}: commit disagrees with the referee")
        if dispatch:
            started, at = seconds(dispatch.get("at")), seconds(commit.get("at"))
            cutoff = seconds(dispatch["lease"].get("action_deadline"))
            _need(started is not None and at is not None and cutoff is not None and started <= at < cutoff,
                  f"{witness.name}: commit is outside the action lease")
            time_to_gain = at - started
    return bool(dispatch), action_time, time_to_gain


def _native_receipt(work, area, phase, arm, row, witness, operator):
    path = _within(work, _document(area / "origin.json")["receipt"])
    receipt = _document(path)
    engine, name, backend_flag = {
        "warm": ("packing-warm-v063", "receipt.json", "--warm-backend"),
        "team": ("team-v064", "action.json", "--team-backend"),
    }[operator]
    binary_hash = _artifact(phase, arm, _option(arm, backend_flag))
    _need(path.name == name and receipt["engine"] == engine and binary_hash is not None
          and receipt["backend_sha256"] == binary_hash and receipt["seed"] == row["seed"]
          and receipt["target_k"] == witness.n + 1 and receipt["problem_digest"] == witness.problem.problem_digest
          and receipt["input_sha256"] == witness.problem.source_sha256, "native receipt identity differs")
    return path.parent, receipt


def _check_seed(folder, receipt_digest):
    path = _within(folder, "seed.json")
    _need(_sha(read_bounded_file(path, MAX_OUTPUT_BYTES)) == receipt_digest, "native seed SHA-256 differs")


def _reported_poses(count, limit):
    _need(type(count) is int and 0 <= count <= limit, "invalid reported seed pose count")
    return count


def _packing_transfer(folder, receipt, witness, mode, final_digest):
    _need(receipt["variant"] == mode, "PackingSolver receipt mode differs")
    if final_digest is not None:
        _need(receipt.get("output_sha256") == final_digest and receipt.get("proposed_n") == witness.n + 1
              and receipt.get("cleanup_confirmed") is True, "PackingSolver receipt names a different proposal")
    if "source_sha256" not in receipt:
        return Transfer("bound", "not_requested" if mode == "cold" else "unobserved")
    _need(receipt["source_sha256"] == witness.digest, "PackingSolver source SHA-256 differs")
    count = receipt.get("requested_seed_poses")
    if count is not None:
        count = _reported_poses(count, witness.pose_count)
        if count:
            _need(mode != "cold" and receipt["source_n"] == witness.n and receipt["source_poses"] == witness.pose_count
                  and receipt["source_model_id"] == MODEL_ID and receipt["source_verifier_version"] == VERIFIER_VERSION,
                  "PackingSolver source token identity differs")
            _check_seed(folder, receipt["native_seed_sha256"])
    profile = receipt.get("native_profile", {})
    slices = profile.get("slices", [])
    search = [seconds(stage.get("search_seconds")) for stage in slices]
    ack = None
    stage = "not_requested" if mode == "cold" else "wire_bound"
    if count:
        stage = "submitted"
        if "submitted_seed_poses" in profile:
            _need(profile["submitted_seed_poses"] == count, "PackingSolver read a different seed count")
            stage = "native_read"
            if "initial_poses" in receipt:
                stage, ack = "native_initialized", count
    return Transfer(
        "bound", stage, count, ack, seconds(receipt.get("source_conversion_seconds")),
        seconds(profile.get("seed_read_seconds")), seconds(slices[0].get("initialize_seconds")) if slices else None,
        sum(search) if search and None not in search else None,
    )


def _team_transfer(folder, receipt, row, witness, mode, final_digest):
    _need(receipt["mode"] == "single", "expected the D1 single-slice team receipt")
    cold = mode == "cold"
    seed_n = receipt["source_n"]
    if cold:
        _need(seed_n == 0 and receipt["source_sha256"] is None, "team cold received a seed")
    else:
        _need(receipt["source_sha256"] == witness.digest and receipt["source_token_bound"] is True
              and seed_n in (0, witness.n), "team receipt does not bind the requested source")
        if seed_n:
            _check_seed(folder, receipt["seed_layout_sha256"])
    paths = receipt["slices"]
    _need(type(paths) is list and len(paths) <= 1, "unexpected team slice count")
    stage = _document(_within(folder, paths[0])) if paths else {}
    if stage:
        _need(stage["stage"] == "single" and stage["seed"] == row["seed"] % (1 << 64), "team slice identity differs")
    if final_digest is not None:
        _need(receipt["cleanup_confirmed"] is True and stage.get("cleanup_confirmed") is True
              and all(any(proposal["byte_sha256"] == final_digest and proposal["declared_n"] == witness.n + 1
                          for proposal in proposals) for proposals in (receipt["proposals"], stage["captured"])),
              "team receipt names a different proposal")
    ack = stage.get("seed_loaded_n")
    _need(ack is None or (seed_n == witness.n and ack == seed_n), "team acknowledged a different source quota")
    imported = ack is not None and stage.get("cleanup_confirmed") is True
    import_stage = "not_requested" if cold else "native_loaded" if imported else "submitted" if seed_n else "wire_bound"
    return Transfer("bound", import_stage, witness.pose_count if seed_n else 0,
                    witness.pose_count if imported else None, native_search_seconds=seconds(stage.get("native_search_seconds")))


def _repair_transfer(area, row, witness, operator, final_digest):
    report = _document(area / "repair.json")
    _need(_sha(read_bounded_file(_within(area, "source.json"), MAX_OUTPUT_BYTES)) == witness.digest,
          "worker source SHA-256 differs")
    if final_digest is not None:
        _need(_sha(read_bounded_file(_within(area, "candidate.json"), MAX_OUTPUT_BYTES)) == final_digest,
              "worker emitted different candidate bytes")
    if "source_sha256" not in report:
        return Transfer("bound", "submitted", witness.pose_count)
    _need((report["source_sha256"], report["source_n"], report["source_poses"])
          == (witness.digest, witness.n, witness.pose_count), "worker receipt source identity differs")
    if operator == "geometry":
        _need((report["problem_digest"], report["seed"], report["target_k"])
              == (witness.problem.problem_digest, row["seed"], witness.n + 1), "geometry receipt identity differs")
        trimmed = report.get("seed_trimmed")
    else:
        _need(report["engine"] == "D4", "expected the D4 conditioned worker")
        trimmed = report["trimmed_reference_poses"] if report.get("strict_seed_clean") is True else None
    ack = None if trimmed is None else witness.pose_count - _reported_poses(trimmed, witness.pose_count)
    return Transfer("bound", "search_seed_prepared" if ack is not None else "wire_bound",
                    witness.pose_count, ack, source_conversion_seconds=seconds(report.get("phases_seconds", {}).get("fit")))


def _transfer(phase, arm, row, run_input, witness, operator, mode, dispatched, final_digest):
    initial = "not_requested" if mode == "cold" else "unobserved"
    if operator in ("direct", "widen"):
        return Transfer("not_applicable", initial)
    if not dispatched:
        return Transfer("dispatch_unobserved", initial)
    try:
        work = _within(run_input.parent, "work")
        area = _within(work, "a5-action-0001")
        if operator in ("repair", "geometry"):
            return _repair_transfer(area, row, witness, operator, final_digest)
        folder, receipt = _native_receipt(work, area, phase, arm, row, witness, operator)
        if operator == "warm":
            return _packing_transfer(folder, receipt, witness, mode, final_digest)
        return _team_transfer(folder, receipt, row, witness, mode, final_digest)
    except FileNotFoundError:
        return Transfer("missing", initial)
    except (OSError, KeyError, TypeError, ValueError, AttributeError, ArithmeticError, RecursionError):
        return Transfer("unbound", initial)


def _row(phase, arm, row, witness, operator, mode):
    status = row["status"]
    _need(status in PUBLIC_STATUS and row["mode"] == "anytime" and row.get("target_k") is None
          and row["split"] == "development" and row["family"] == phase.cases[row["case_id"]]["family"]
          and row["input_sha256"] == witness.problem.source_sha256
          and row["problem_digest"] == witness.problem.problem_digest, f"{witness.name}: invalid terminal row identity")
    run_input = _run_directory(phase.root, row)
    target = witness.n + 1
    verified_n = final_digest = retained = None
    if status == "valid":
        verified_n, _, evidence = _read_verified(run_input, row, witness.problem, phase.manifest["wall_seconds"], VERIFIER_VERSION)
        final_digest = evidence["candidate.json"]
        stdout = _within(run_input.parent, row["stdout_path"])
        _need(stdout == run_input.parent / "stdout.bin", "stdout path does not select the final attempt")
        raw = read_bounded_file(stdout, MAX_OUTPUT_BYTES)
        _need(_sha(raw) == final_digest, "stdout differs from the independently verified bytes")
        _need(verified_n == target or (verified_n == witness.n and final_digest == witness.digest),
              f"{witness.name}: result differs from the source and the exact next-kit quota")
        if verified_n == target:
            retained = sum((witness.poses & _poses(witness.problem, raw, target)).values())
    dispatched, action_time, time_to_gain = _trace_metrics(phase, row, witness, operator, mode, verified_n)
    transfer = _transfer(phase, arm, row, run_input, witness, operator, mode, dispatched,
                         final_digest if verified_n == target else None)
    return {
        "input": witness.name, "arm": row["arm_id"], "seed": row["seed"], "source_mode": mode,
        "status": status, "source_kits": witness.n, "target_kits": target, "verified_kits": verified_n,
        "verified_next_kit": verified_n == target, "source_poses": witness.pose_count, "wire_retained_poses": retained,
        "wire_retained_fraction": None if retained is None else retained / witness.pose_count,
        "budget_seconds": phase.manifest["wall_seconds"], "runtime_seconds": seconds(row["wall_seconds"]),
        "action_seconds": action_time, "time_to_next_kit_seconds": time_to_gain,
        "external_recheck_seconds": seconds(row.get("external_recheck_seconds")), **asdict(transfer),
    }


def _summary(phase, rows):
    by_arm = defaultdict(dict)
    for row in rows:
        by_arm[row["arm"]][row["input"], row["seed"]] = row
    arms, matched = {}, {}
    for arm, blocks in by_arm.items():
        arms[arm] = {
            "runs": len(blocks),
            "statuses": Counter(row["status"] for row in blocks.values()),
            "verified_next_kit": sum(row["verified_next_kit"] for row in blocks.values()),
            "receipts": Counter(row["receipt_status"] for row in blocks.values()),
            "import_stages": Counter(row["import_stage"] for row in blocks.values()),
            **{key: distribution([row[key] for row in blocks.values() if row[key] is not None])
               for key in ("submitted_poses", "acknowledged_poses", "wire_retained_fraction",
                           "action_seconds", "time_to_next_kit_seconds", "source_conversion_seconds")},
        }
        if arm not in CONTROL:
            continue
        control = by_arm.get(CONTROL[arm], {})
        pairs = [(row, control[key]) for key, row in blocks.items() if key in control]
        retention_deltas = [a["wire_retained_poses"] - b["wire_retained_poses"] for a, b in pairs
                            if a["verified_next_kit"] and b["verified_next_kit"]]
        matched[arm] = {
            "control": CONTROL[arm],
            "pairs": len(pairs), "missing_control": len(blocks) - len(pairs),
            "both_verified_final": sum(a["status"] == b["status"] == "valid" for a, b in pairs),
            "only_challenger_next_kit": sum(a["verified_next_kit"] and not b["verified_next_kit"] for a, b in pairs),
            "only_control_next_kit": sum(b["verified_next_kit"] and not a["verified_next_kit"] for a, b in pairs),
            "both_next_kit": len(retention_deltas),
            "neither_next_kit": sum(not a["verified_next_kit"] and not b["verified_next_kit"] for a, b in pairs),
            "matched_wire_retained_pose_delta": distribution(retention_deltas),
        }
    return {
        "version": 1, "phase": "D1", "runs": len(rows), "input_count": len(phase.cases),
        "retention_metric": "exact R0.7 wire multiset equality by type; ignores kit IDs and placement order",
        "retention_population": "independently verified exact next-kit final outputs only",
        "import_population": "all observed D1 dispatches, including actions without a verified gain",
        "admission_referee": {"model_id": MODEL_ID, "verifier_version": VERIFIER_VERSION},
        "control_scope": "same case and seed; native cold may use the source orientation template without seeding poses",
        "evidence_sha256": phase.hashes, "arms": arms, "matched": matched,
    }


def export(phase_root, sources, output):
    phase_root, sources, output = phase_root.resolve(), sources.resolve(), output.resolve()
    _need(not output.exists() and not output.is_relative_to(phase_root) and not output.is_relative_to(sources),
          "choose a new output directory outside the R0 and witnessed source directories")
    complete_path = phase_root / "summary.json"
    _need(complete_path.is_file(), "D1 requires a complete R0 summary")
    complete = _document(complete_path)
    _need(complete.get("status") == "complete" and complete.get("active_runs") == 0, "D1 requires a complete R0 summary")
    phase = read_phase(phase_root, efficiency_datasets=(DATASET,))
    manifest = phase.manifest
    _need(manifest["dataset"] == DATASET and manifest["dataset_metadata"]["phase"] == "D1"
          and manifest["dataset_metadata"]["conditioned"] is True and manifest["wall_seconds"] == 24
          and "d1-direct" in phase.arms and set(phase.arms) <= PROBES.keys(), "expected the frozen conditioned D1 protocol")
    arms = {arm["id"]: arm for arm in phase.provenance["arms"]}
    for name, arm in arms.items():
        _need(arm["mode"] == "anytime" and _option(arm, "--operator") == PROBES[name]
              and _option(arm, "--conditioned-case") == "{input_name}"
              and float(_option(arm, "--conditioned-allowance")) == 18, "D1 arm differs from its matched recipe")
    witnesses = _witnesses(phase, sources, arms)
    rows = [_row(phase, arms[row["arm_id"]], row, witnesses[row["case_id"]], *CONDITIONED[PROBES[row["arm_id"]]])
            for row in phase.rows]
    _need(bool(rows), "D1 has no completed runs")
    summary = _summary(phase, rows)
    output.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(prefix=".v064-retention-", dir=output.parent) as scratch:
        pending = Path(scratch) / "evidence"
        pending.mkdir()
        with (pending / "retention.csv").open("w", encoding="utf-8", newline="") as stream:
            writer = csv.DictWriter(stream, fieldnames=list(rows[0]), lineterminator="\n")
            writer.writeheader()
            writer.writerows(rows)
        (pending / "summary.json").write_text(json.dumps(summary, indent=2, sort_keys=True, allow_nan=False) + "\n",
                                             encoding="utf-8")
        _need(not output.exists(), "output was created during export")
        pending.rename(output)
    return len(rows)


def main(argv=None):
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--phase", type=Path, required=True, help="Complete D1 R0 result directory")
    cli.add_argument("--sources", type=Path, required=True, help="Private D1 source directory with tokens and source receipt")
    cli.add_argument("--output", type=Path, required=True, help="New directory for retention.csv and summary.json")
    args = cli.parse_args(argv)
    try:
        count = export(args.phase, args.sources, args.output)
    except (OSError, KeyError, TypeError, ValueError, ArithmeticError, RecursionError, sqlite3.Error) as exc:
        cli.exit(2, f"{exc}\n")
    print(f"Exported retention evidence for {count} completed D1 runs.")


if __name__ == "__main__":
    main()
