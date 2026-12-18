"""Reconcile the private native study to a coordinate-free aggregate."""

from argparse import ArgumentParser
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
from statistics import median

from adagraph_nest.r07.isolated_verify import _read_token


def load(path):
    return json.loads(Path(path).read_bytes())


def require(condition, message):
    if not condition:
        raise ValueError(message)


def digest(path):
    return sha256(Path(path).read_bytes()).hexdigest()


def audit_job(job, affinity, *, success, verifier=False):
    expected_process_counts = (1, 2) if verifier else (1,)
    require(job["cleanup_confirmed"] and job["deadline_met"] and job["total_processes"] in expected_process_counts
            and job["job_affinity_mask"] == affinity and job["job_memory_limit_bytes"] == 512 << 20
            and not job["errors"], "Job cleanup, topology, process count or cap mismatch")
    if success:
        require((job["status"], job["returncode"]) == ("exited", 0), "required child did not exit cleanly")


def proof(job, problem_digest, wire_digest, n, affinity):
    audit_job(job, affinity, success=True, verifier=True)
    token = _read_token(Path(job["stdout_path"]))
    require((token.verdict, token.problem_digest, token.byte_sha256, token.n) ==
            ("VALID", problem_digest, wire_digest, n), "isolated verification proof mismatch")


def summarize(root, *, allow_incomplete_prep=False):
    design_path = root / "design-private.json"
    design = load(design_path)
    cases = {row["case"]: row for row in design["inputs"]}
    ledger = root / "runs-private.jsonl"
    rows = [json.loads(row) for row in ledger.read_bytes().splitlines()]
    affinity = design["affinity"]
    expected = {
        (case, "conditioned_variants", seed, variant, False)
        for case in cases for seed in design["seed_order"]
        for variant in ("cold", "full", "selective", "perturbed", "destroy")
    } | {(case, "persistent_comparison", 0, "full", mode) for case in cases for mode in (False, True)}
    seen = set()
    templates = {}
    preparation = {}
    missing_prep = 0
    source_cost = {}
    for row in rows:
        key = tuple(row[k] for k in ("case", "group", "seed", "variant", "persistent"))
        require(key in expected and key not in seen, "unexpected or duplicate action")
        seen.add(key)
        case = cases[row["case"]]
        require(all(row[k] == case[k] for k in ("input_sha256", "source_sha256", "target_k")), "action identity mismatch")
        require(row["backend_sha256"] == design["backend_sha256"], "binary mismatch")
        require(row["template_sha256"] == templates.setdefault(row["case"], row["template_sha256"]), "unequal angle menu")
        path = Path(row["receipt_path"])
        receipt = load(path)
        require(all(row[key] == value for key, value in receipt.items()), "ledger and action receipt disagree")
        require(digest(path.parent / "template.json") == row["template_sha256"], "template bytes changed")
        if row["requested_seed_poses"]:
            require(digest(path.parent / "seed.json") == row["native_seed_sha256"], "seed bytes changed")
        prepared = Path(row["prepared_source_receipt"])
        require(digest(prepared) == row["prepared_source_receipt_sha256"], "prepared source receipt changed")
        source_row = load(prepared)
        require(digest(prepared.parent / "source.r07.json") == row["source_sha256"], "source bytes changed")
        proof(source_row["source_invocation"], row["problem_digest"], row["source_sha256"], case["source_n"], affinity)
        source_cost[row["case"]] = source_row["ended_at"] - source_row["started_at"]
        audit_job(row["native_invocation"], affinity, success=False)
        group_seconds = "native_seconds" if row["group"] == "conditioned_variants" else "persistent_native_seconds"
        require(row["requested_native_seconds"] == design[group_seconds], "unequal native budget")
        if row["outcome"] == "verified_target":
            require(digest(path.parent / "candidate.r07.json") == row["output_sha256"]
                    and digest(path.parent / "certificate.json") == row["native_certificate_sha256"],
                    "candidate bytes changed")
            proof(row["candidate_invocation"], row["problem_digest"], row["output_sha256"], row["target_k"], affinity)
            require(row["started_at"] <= row["verified_at"] <= row["deadline"], "late candidate")
        elif "candidate_invocation" in row:
            audit_job(row["candidate_invocation"], affinity, success=False, verifier=True)
    require(seen == expected, "study is incomplete")
    for case in cases:
        preparation[case] = []
        prep_digest = None
        for index in range(4):
            path = root / case / f"prep-{index}" / "receipt.json"
            if allow_incomplete_prep and not path.is_file():
                missing_prep += 1
                continue
            row = load(path)
            audit_job(row["native_invocation"], affinity, success=True)
            staged = Path(row["native_invocation"]["cwd"]) / "template.json"
            require(digest(staged) == row["template_sha256"], "preprocessing template bytes changed")
            if prep_digest is None:
                prep_digest = row["template_sha256"]
            require(row["template_sha256"] == prep_digest, "preprocessing arms have different templates")
            profile = row["profile"]
            target_counts = [(x["target_k"], x["items"]) for x in profile["targets"]]
            if not preparation[case]:
                expected_counts = target_counts
            require(len(target_counts) == 24 and target_counts == expected_counts, "preprocessing quota mismatch")
            preparation[case].append({
                "cached": row["cache_template"], "native_ms": 1000 * profile["total_seconds"],
                "parse_ms": 1000 * (profile["template_read_seconds"] + sum(t["parse_seconds"] for t in profile["targets"])),
                "build_ms": 1000 * sum(t["build_seconds"] for t in profile["targets"]),
            })
    variants = {}
    for split in ("fixture", "development"):
        variants[split] = {}
        for variant in ("cold", "full", "selective", "perturbed", "destroy"):
            subset = [r for r in rows if r["group"] == "conditioned_variants" and r["variant"] == variant
                      and r["case"].endswith("fixture") == (split == "fixture")]
            initialized = [r for r in subset if "submitted_poses_retained" in r]
            final = [r for r in subset if r["outcome"] == "verified_target"]
            variants[split][variant] = {
                "outcomes": dict(Counter(r["outcome"] for r in subset)),
                "requested": sum(r["requested_seed_poses"] for r in subset),
                "retained_after_init": sum(r["submitted_poses_retained"] for r in initialized),
                "initialized_attempts": len(initialized),
                "original_retained_after_init": sum(r["original_poses_retained_initial"] for r in initialized),
                "median_initialization_ms": 1000 * median(
                    r["native_profile"]["slices"][0]["initialize_seconds"] for r in subset
                ),
                "median_verified_wall_seconds": median(r["verified_at"] - r["started_at"] for r in final) if final else None,
            }
    persistence = {}
    for row in rows:
        if row["group"] != "persistent_comparison":
            continue
        timings = row["native_profile"]["slices"]
        persistence.setdefault(row["case"], {})["resume" if row["persistent"] else "restart"] = {
            "outcome": row["outcome"], "wall_seconds": row["ended_at"] - row["started_at"],
            "native_seconds": row["native_profile"]["total_seconds"],
            "slices": len(timings), "fresh_constructors": sum(s["fresh"] for s in timings),
            "constructor_ms": 1000 * sum(s["constructor_seconds"] for s in timings),
            "initialization_ms": 1000 * sum(s["initialize_seconds"] for s in timings),
            "search_ms": 1000 * sum(s["search_seconds"] for s in timings),
            "evaluations": sum(s["evaluations_total"] for s in timings if s["fresh"]) if not row["persistent"]
            else timings[-1]["evaluations_total"],
        }
    return {
        "version": 1, "design_sha256": digest(design_path), "ledger_sha256": digest(ledger),
        "backend_sha256": design["backend_sha256"], "case_counts": {"fixture": 2, "development": 4},
        "attempts": len(rows), "variants": variants, "persistence": persistence, "preprocessing": preparation,
        "missing_preprocessing_receipts": missing_prep,
        "source_preparation_seconds": source_cost,
        "max_reported_native_job_memory_bytes": max(r["native_invocation"]["reported_peak_job_memory_bytes"] for r in rows),
    }


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("study", type=Path)
    parser.add_argument("--allow-incomplete-prep", action="store_true")
    args = parser.parse_args()
    print(json.dumps(summarize(args.study, allow_incomplete_prep=args.allow_incomplete_prep), indent=2))


if __name__ == "__main__":
    main()
