"""Paired development warm and native persistence pilot on one coordinated Job slot."""

from argparse import ArgumentParser
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import random
from tempfile import mkdtemp
from time import monotonic

from adagraph_nest.r07.framing import read_bounded_file
from adagraph_nest.r07.isolated_verify import _read_token
from adagraph_nest.r07.problem import MAX_INPUT_BYTES, MAX_OUTPUT_BYTES, parse
from adagraph_nest.r07.v062_warm import (
    CONDITIONED_VARIANTS, WarmPackingSolver, _exited, _json_bytes, _source_rows, _template,
)
from adagraph_nest.r07.v06_parallel import _exclusive


def digest(raw):
    return sha256(raw).hexdigest()


def archive(row):
    path = Path(row["input_path"])
    raw = read_bounded_file(path, MAX_INPUT_BYTES)
    if digest(raw) != row["input_sha256"] or digest(raw) != row["input_sha256_after"]:
        raise ValueError("archived input hash mismatch")
    verify = path.parent / "verify-0001"
    evidence = row["external_recheck_evidence"]
    for name, limit in (("candidate.json", MAX_OUTPUT_BYTES), ("token.json", 4096),
                        ("invocation.json", 32768)):
        if digest(read_bounded_file(verify / name, limit)) != evidence[name]:
            raise ValueError("archived independent evidence hash mismatch")
    job = json.loads((verify / "invocation.json").read_bytes())
    if (job["status"], job["returncode"], job["deadline_met"], job["cleanup_confirmed"]) != ("exited", 0, True, True):
        raise ValueError("archived verifier Job failed")
    wire = read_bounded_file(verify / "candidate.json", MAX_OUTPUT_BYTES)
    token = _read_token(verify / "token.json")
    n = row["verified_n"]
    problem = parse(raw)
    if (token.verdict, token.n, token.byte_sha256, token.problem_digest) != (
        "VALID", n, digest(wire), problem.problem_digest,
    ) or token.byte_sha256 != row["output_sha256"] or token.problem_digest != row["problem_digest"]:
        raise ValueError("archived token does not bind input, count and exact source bytes")
    return raw, wire, n


def select_development(args):
    if json.loads((args.ledger.parent / "summary.json").read_bytes())["status"] != "complete":
        raise ValueError("expected a completed A0-A1 development archive")
    eligible = []
    for row in map(json.loads, args.ledger.read_text(encoding="utf-8").splitlines()):
        if row["split"] != "development" or row["status"] != "valid" or not row["verified_n"]:
            continue
        meta = row["case_metadata"]
        n = row["verified_n"]
        if n >= meta["judge_model_combined_upper_bound"] or (n + 1) * meta["kit_pieces"] > 260:
            continue
        eligible.append(row)
    selected = {}
    for reverse in (False, True):
        ranked = sorted(eligible, key=lambda r: (
            (r["verified_n"] + 1) * r["case_metadata"]["kit_pieces"],
            r["case_metadata"]["vertices_with_multiplicity"], r["run"],
        ), reverse=reverse)
        stop_at = len(selected) + 2
        for row in ranked:
            selected.setdefault(row["problem_digest"], row)
            if len(selected) == stop_at:
                break
        if len(selected) != stop_at:
            raise ValueError("study requires four unique eligible positive development cases")
    return list(selected.values())


def study_inputs(args):
    fixture = args.fixture_root / "fixture"
    expansion = args.fixture_root / "expansion" / "mixed-quota"
    yield "lock-fixture", (fixture / "problem.json").read_bytes(), (fixture / "seed.json.r07.json").read_bytes(), 1, None
    yield "mixed-fixture", (expansion / "problem.json").read_bytes(), (expansion / "source.r07.json").read_bytes(), 2, None
    for index, row in enumerate(select_development(args), 1):
        yield f"dev-{index}", *archive(row), row["run"]


def prep_runs(solver, folder, source, n):
    template = _template(solver.problem, _source_rows(solver.problem, source, n)[0], 1, 0)
    targets = [n, n + 1] * 12
    rows = []
    for index, cached in enumerate((False, True, True, False)):
        destination = folder / f"prep-{index}"
        destination.mkdir(exist_ok=True)
        existing = destination / "receipt.json"
        if existing.exists():
            rows.append(json.loads(existing.read_bytes()))
            continue
        directory = destination
        if (destination / "request.json").exists():
            directory = Path(mkdtemp(prefix="retry-", dir=destination))
        (directory / "template.json").write_bytes(template)
        (directory / "request.json").write_bytes(_json_bytes({
            "operation": "prepare", "cache_template": cached, "targets": targets,
            "quantities": solver.quantities, "pair_limit": solver.memory_limit_bytes // 2,
        }))
        receipt = {"cleanup_confirmed": True, "cache_template": cached, "template_sha256": digest(template)}
        job = solver._invoke([str(solver.backend_path)], directory, "native", monotonic() + 15, receipt)
        if not _exited(job, 0):
            (directory / "failed-receipt.json").write_bytes(_json_bytes(receipt))
            raise ValueError(f"preprocessing Job failed: {directory}")
        profile = json.loads((directory / "native.stdout").read_bytes())
        if [(r["target_k"], r["items"]) for r in profile["targets"]] != [
            (k, k * sum(solver.quantities)) for k in targets
        ]:
            raise ValueError("preprocessing changed target identity or quota")
        receipt["profile"] = profile
        existing.write_bytes(_json_bytes(receipt))
        rows.append(receipt)
    return rows


def run(args):
    observed = digest(args.backend_path.read_bytes())
    if args.backend_sha256 is not None and observed != args.backend_sha256:
        raise ValueError("native binary does not match the requested build")
    args.backend_sha256 = observed
    inputs = list(study_inputs(args))
    design = {
        "version": 1, "backend_sha256": args.backend_sha256, "affinity": args.affinity,
        "case_selection": "two smallest then two largest target piece counts among distinct eligible development cases <=260",
        "seed_order": [0, 1], "order_shuffle_seed": 624, "native_seconds": 0.6, "action_seconds": 30,
        "persistent_native_seconds": 0.9, "persistent_action_seconds": 30, "persistent_slices": 3,
        "source_preparation_seconds": 45,
        "inputs": [{"case": name, "archive_run": archive_run, "source_n": n, "target_k": n + 1,
                    "input_sha256": digest(raw), "source_sha256": digest(source)}
                   for name, raw, source, n, archive_run in inputs],
    }
    design_path = args.output / "design-private.json"
    ledger_path = args.output / "runs-private.jsonl"
    if args.resume:
        if design_path.read_bytes() != _json_bytes(design):
            raise ValueError("resume design does not match the existing study")
        all_rows = [json.loads(line) for line in ledger_path.read_bytes().splitlines()]
    else:
        args.output.mkdir()
        design_path.write_bytes(_json_bytes(design))
        all_rows = []
    completed = {action_key(row) for row in all_rows}
    if len(completed) != len(all_rows) or any(not row["cleanup_confirmed"] for row in all_rows):
        raise ValueError("resume ledger has duplicate actions or unconfirmed cleanup")
    shuffle = random.Random(design["order_shuffle_seed"])
    with ledger_path.open("ab" if args.resume else "xb") as ledger:
        for index, (name, raw, source, n, _) in enumerate(inputs):
            folder = args.output / name
            variants_by_seed = {}
            for seed in design["seed_order"]:
                variants = list(CONDITIONED_VARIANTS)
                shuffle.shuffle(variants)
                variants_by_seed[seed] = variants
            persistent_modes = [False, True]
            shuffle.shuffle(persistent_modes)
            actions = [
                (name, "conditioned_variants", seed, variant, False)
                for seed, variants in variants_by_seed.items() for variant in variants
            ] + [(name, "persistent_comparison", 0, "full", mode) for mode in persistent_modes]
            pending = [key for key in actions if key not in completed]
            if not pending and all((folder / f"prep-{i}/receipt.json").is_file() for i in range(4)):
                continue
            folder.mkdir(exist_ok=True)
            input_path = folder / "input.json"
            if not input_path.exists():
                input_path.write_bytes(raw)
            elif input_path.read_bytes() != raw:
                raise ValueError("staged resume input differs from the archive")
            solver = WarmPackingSolver(
                input_path, backend_path=args.backend_path, backend_sha256=args.backend_sha256,
                work_dir=folder, job_affinity_mask=args.affinity, gap_mm=5 if index < 2 else 1,
                wall_mm=5 if index < 2 else 0,
            )
            if pending:
                solver.prepare_source(source, deadline=monotonic() + design["source_preparation_seconds"])
            for _, group, seed, variant, persistent in pending:
                sliced = group == "persistent_comparison"
                prefix = "persistent_" if sliced else ""
                action = solver.run_action(
                    target_k=n + 1, seed=seed, deadline=monotonic() + design[prefix + "action_seconds"],
                    source=source, variant=variant, native_seconds=design[prefix + "native_seconds"],
                    slices=design["persistent_slices"] if sliced else 1, persistent=persistent,
                )
                all_rows.append(record(ledger, action, name, group))
            prep_runs(solver, folder, source, n)
    for group in ("conditioned_variants", "persistent_comparison"):
        print(group, dict(Counter((row["variant"], row["persistent"], row["outcome"])
                                  for row in all_rows if row["group"] == group)))


def record(ledger, action, name, group):
    details = json.loads(action.receipt_path.read_bytes())
    row = details | {"case": name, "group": group, "receipt_path": str(action.receipt_path)}
    ledger.write(_json_bytes(row))
    ledger.flush()
    if not action.cleanup_confirmed:
        raise RuntimeError(f"Job cleanup pending; stopped after {action.receipt_path}")
    return row


def action_key(row):
    return tuple(row[key] for key in ("case", "group", "seed", "variant", "persistent"))


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--backend-path", required=True, type=Path)
    parser.add_argument("--backend-sha256", help="optional pinned binary digest")
    parser.add_argument("--fixture-root", required=True, type=Path)
    parser.add_argument("--ledger", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--slot-lock", required=True, type=Path)
    parser.add_argument("--affinity", required=True, type=lambda value: int(value, 0))
    parser.add_argument("--resume", action="store_true")
    args = parser.parse_args()
    args.output = args.output.resolve()
    with _exclusive(args.slot_lock):
        run(args)


if __name__ == "__main__":
    main()
