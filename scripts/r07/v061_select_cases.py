"""Select a frozen development cohort from the official training register."""

import argparse
from collections import Counter, defaultdict
import hashlib
import hmac
import json
from pathlib import Path
import secrets


SCREEN_PHASES = ("screen-baselines", "screen-v06-full")
BASELINE_ARMS = ("v05-certified-d6", "v05-quota-ladder")
SCREEN_ARMS = (*BASELINE_ARMS, "d6-graph-portfolio", "dual-full-exploration",
               "dual-switch-online", "packing-bound-orthogonal")
STAGE = Path("experiments/V061/A0-A1")
INVENTORY = Path("experiments/V05/data/official-enriched/official-all-ranked.json")


def load(path):
    return json.loads(path.read_bytes())


def records(path):
    return [json.loads(line) for line in path.read_text(encoding="utf-8-sig").splitlines()]


def write(path, value):
    path.write_bytes((json.dumps(value, indent=2, sort_keys=True) + "\n").encode())


def sha256(path):
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest()


def order(case_id):
    return hashlib.sha256(f"v061-a0.2-1/{case_id}".encode()).hexdigest()


def pick(inventory, screen):
    by_stratum = defaultdict(list)
    for case in inventory:
        case_id = case["id"]
        if all(screen.get(case_id, {}).get(arm, {}).get("status") == "valid" for arm in SCREEN_ARMS):
            by_stratum[case["metadata"]["stratum"]].append(case)
    strata = sorted({case["metadata"]["stratum"] for case in inventory})
    if len(strata) != 10:
        raise ValueError("expected the ten official area/complexity strata")
    core = []
    for stratum in strata:
        quota = 4 if stratum in {"area-q1-complexity-low", "area-q5-complexity-high"} else 3
        pool = sorted(by_stratum[stratum], key=lambda case: order(case["id"]))
        if len(pool) < quota:
            raise ValueError(f"incomplete screen coverage in {stratum}")
        core.extend(pool[:quota])
    selected = {case["id"] for case in core}

    def metrics(case):
        rows = screen.get(case["id"], {}).values()
        valid = [row for row in rows if row["status"] == "valid" and type(row["verified_n"]) is int]
        counts = [row["verified_n"] for row in valid]
        times = [row.get("time_to_last_gain_outer_seconds_reported") for row in valid]
        times = [t for t in times if type(t) in (int, float)]
        upper = case["metadata"]["judge_model_combined_upper_bound"]
        return {
            "complete": len(valid) == len(SCREEN_ARMS),
            "absent": len(rows) == 0,
            "gap": upper - max(counts) if counts else None,
            "spread": max(counts) - min(counts) if counts else None,
            "last_gain": max(times) if times else None,
        }

    cache = {case["id"]: metrics(case) for case in inventory}
    groups = (
        ("paired_arm_miss", lambda m: m["complete"] and m["spread"] > 0, "spread"),
        ("early_plateau", lambda m: m["complete"] and m["last_gain"] is not None
         and m["gap"] >= 2, "last_gain"),
        ("high_certified_gap", lambda m: m["complete"] and m["gap"] >= 2, "gap"),
        ("missing_screen_evidence", lambda m: m["absent"], None),
    )
    extra = []
    for label, admissible, metric in groups:
        pool = sorted(
            (case for case in inventory if admissible(cache[case["id"]])),
            key=lambda case: (
                (1 if label == "early_plateau" else -1) * cache[case["id"]][metric] if metric else 0,
                order(case["id"]),
            ),
        )
        group = []
        for case in pool:
            if case["id"] not in selected:
                group.append(case)
                selected.add(case["id"])
                if len(group) == 3:
                    break
        if len(group) != 3:
            raise ValueError(f"insufficient diagnostic cases for {label}")
        extra.extend((case, label) for case in group)

    # One high-gap core case per stratum, plus two diagnostics including one blind spot.
    long_ids = {
        min((case for case in core if case["metadata"]["stratum"] == stratum),
            key=lambda case: (-cache[case["id"]]["gap"], order(case["id"])))["id"]
        for stratum in strata
    }
    for label in ("high_certified_gap", "missing_screen_evidence"):
        long_ids.add(next(case["id"] for case, kind in extra if kind == label))
    return [(case, "stratified", None, case["id"] in long_ids) for case in core] + [
        (case, "diagnostic", label, case["id"] in long_ids) for case, label in extra
    ]


def source_rows(workspace, inventory):
    official = {case["id"]: case for case in inventory}
    result = defaultdict(dict)
    snapshots = {}
    for phase in SCREEN_PHASES:
        path = workspace / "experiments/V06" / phase / "runs.jsonl"
        data = path.read_bytes()
        snapshots[phase] = hashlib.sha256(data).hexdigest()
        for line in data.splitlines():
            row = json.loads(line)
            case_id, arm = row["case_id"], row["arm_id"]
            case = official[case_id]
            if row["split"] != "development" or row["input_sha256"] != case["sha256"] or row["seed"] != 10601:
                raise ValueError("unexpected screen identity")
            if row["problem_digest"] != case["metadata"]["problem_digest"] or arm in result[case_id]:
                raise ValueError("screen digest or uniqueness conflict")
            result[case_id][arm] = row
    return result, snapshots


def select(workspace):
    output = workspace / STAGE
    private = output / "private"
    private.mkdir(parents=True, exist_ok=True)
    pinned = private / "CASE_MANIFEST.json"
    if pinned.exists():
        raise ValueError("selection is already frozen; use the existing private manifest")
    inventory_file = workspace / INVENTORY
    inventory = load(inventory_file)
    if len(inventory) != 1000 or len({c["id"] for c in inventory}) != 1000:
        raise ValueError("expected 1,000 unique official cases")
    if any(c["family"] != "contest-training" or c["split"] != "development" for c in inventory):
        raise ValueError("expected official development only")
    screen, snapshots = source_rows(workspace, inventory)
    selections = pick(inventory, screen)
    secret = secrets.token_bytes(32)
    private_cases, public_cases, mappings = [], [], {}
    official_root = (workspace / "datasets/ITHackathon/train").resolve(strict=True)
    for case, role, label, is_long in selections:
        identity = case["id"]
        alias = "agn-" + hmac.digest(secret, identity.encode(), "sha256").hex()[:16]
        path = (inventory_file.parent / case["input"]).resolve(strict=True)
        if not path.is_relative_to(official_root) or sha256(path) != case["sha256"]:
            raise ValueError(f"unexpected official input bytes for {alias}")
        metadata = {"stratum": case["metadata"]["stratum"], "role": role, "long_horizon": is_long}
        public_cases.append({"id": alias, **metadata})
        private_cases.append({
            "id": alias, "input": path.as_posix(), "sha256": case["sha256"], "split": "development",
            "family": "contest-training", "metadata": {**metadata, "diagnostic": label},
        })
        mappings[alias] = {"official_id": identity, "problem_digest": case["metadata"]["problem_digest"]}
    public_cases.sort(key=lambda case: case["id"])
    private_cases.sort(key=lambda case: case["id"])
    manifest = {"version": 1, "purpose": "A0.2 development selection",
                "cases": private_cases,
                "long_case_ids": [case["id"] for case in private_cases if case["metadata"]["long_horizon"]]}
    write(private / "selection-provenance.json", {
        "inventory_sha256": sha256(inventory_file), "screen_runs_sha256": snapshots,
        "identity_by_alias": mappings,
    })
    write(output / "CASE_REGISTRY.json", {"version": 1, "split": "development", "cases": public_cases})
    write(pinned, manifest)
    return Counter(case["metadata"]["role"] for case in private_cases), len(manifest["long_case_ids"])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--workspace", type=Path, required=True)
    args = parser.parse_args()
    counts, long_count = select(args.workspace.resolve())
    print(f"Frozen {counts['stratified']} stratified + {counts['diagnostic']} diagnostic; {long_count} long.")
