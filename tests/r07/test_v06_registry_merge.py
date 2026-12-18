from collections import Counter
from dataclasses import replace
import json
import sqlite3
from types import SimpleNamespace

import pytest

from adagraph_nest.r07.problem import CONTRACT_VERSION
from adagraph_nest.r07.v06_registry import _encode, _full120_bks
from adagraph_nest.r07.verifier import MODEL_ID, VERIFIER_VERSION
from scripts.r07 import v06_registry_merge as merge
from test_v06_registry import INPUT, PROBLEM, case_record, digest, dump, make_row, write_ledger


def build_phase(root, case, arms, commit, *, failed_retry=False):
    root.mkdir()
    arms = [{"id": name, "mode": "anytime", "argv": ["fixture"], "artifacts": {}} for name in arms]
    budget = {"wall_seconds": 120, "cleanup_reserve_seconds": 0.35,
              "job_memory_limit_bytes": 10000, "sample_working_set": True}
    manifest_hash = dump(root / "manifest.json", {
        "version": 1, "dataset": merge.DATASET, "code_commit": commit, "seeds": [7], "cases": [case], "arms": arms,
        "setup": {}, "solver_seconds": 118, "recheck_seconds": 16, "recheck_memory_limit_bytes": 8000, **budget,
    })
    schedule_hash = dump(root / "schedule.json", [
        {"case_id": case["id"], "seed": 7, "arm_ids": [arm["id"] for arm in arms], "cpu_slot": 0},
    ])
    dump(root / "provenance.json", {
        "version": 1, "manifest_sha256": manifest_hash, "schedule_sha256": schedule_hash,
        "dataset": merge.DATASET, "contract": CONTRACT_VERSION, "model_id": MODEL_ID,
        "verifier_version": VERIFIER_VERSION, "runtime_profile": {"core_class": "performance", "slots": [[1, 1]]},
        "platform": "Windows", "python_executable_sha256": "b" * 64, "setup": {},
        "source_sha256": {"problem.py": "c" * 64, "verifier.py": "d" * 64},
        "budget": budget, "solver_seconds": 118, "external_recheck_budget": {"seconds": 16, "memory_bytes": 8000},
        "arms": arms, "planned_runs": len(arms), "code_commit": commit, "observed_git_head": commit,
        "r07_source_dirty": False,
    })
    attempts = []
    final = []
    for index, arm in enumerate(arms, 1):
        name = arm["id"]
        folder, row = make_row(root, case, name, index, n=4 if name == "dual-new" else 2)
        identity = json.dumps([manifest_hash, case["id"], 7, name], separators=(",", ":")).encode("ascii")
        row.update(run_id=digest(identity), block=0, cpu_slot=0, workers_requested=1, efficiency_class=1,
                   requested_job_affinity_mask=1, runner_job_affinity_mask=1, attempt=1)
        if failed_retry and index == 1:
            retried = dict(row, status="infrastructure_retry", n=0)
            attempts.append(retried)
            dump(folder / "result.json", retried)
            folder = root / "retries" / "000001-2"
            folder.mkdir(parents=True)
            row.update(attempt=2, status="infrastructure_error", n=0, deadline_met=False,
                       wa_lower_mm2="9000000", wa_upper_mm2="9000000", verdict=None, verified_n=None)
            row.pop("input_path")
        attempts.append(row)
        final.append(row)
        dump(folder / "result.json", row)
    write_ledger(root / "runs.jsonl", final)
    write_ledger(root / "attempts.jsonl", attempts)
    summary = {"status": "complete", "active_runs": 0, "planned_runs": len(final), "completed_runs": len(final),
               "planned_inputs": 1, "completed_inputs": 1, "status_counts": Counter(row["status"] for row in final)}
    dump(root / "summary.json", summary)
    dump(root / "progress.json", summary)
    database = sqlite3.connect(root / "checkpoint.sqlite3")
    with database:
        database.execute("CREATE TABLE attempts (run INTEGER, attempt INTEGER, row TEXT, terminal INTEGER)")
        database.executemany("INSERT INTO attempts VALUES (?,?,?,?)", [
            (row["run"], row["attempt"], _encode(row).decode("ascii"), int(row in final)) for row in attempts
        ])
    database.close()
    return arms, final


@pytest.fixture
def full_fixture(tmp_path, monkeypatch):
    monkeypatch.setattr(merge, "OFFICIAL_COUNT", 1)
    case = case_record(tmp_path, "set_000000", INPUT)
    case["input"] = str(tmp_path / case["input"])
    case["family"] = "contest-training"
    inventory = tmp_path / "inventory.json"
    dump(inventory, [case])
    a, a_rows = build_phase(tmp_path / merge.PHASES[0], case, sorted(merge.BASELINES), "a" * 40)
    b, b_rows = build_phase(tmp_path / merge.PHASES[1], case, ["packing-new", "dual-new"], "f" * 40, failed_retry=True)
    selection = tmp_path / "finalist-development-120"
    selection.mkdir()
    write_ledger(selection / "runs.jsonl", [{"development_only": True}])
    freeze = {
        "version": 1, "code_commit": "f" * 40, "full_seed": 7, "outer_budget_seconds": 120,
        "selection_ledger_sha256": digest((selection / "runs.jsonl").read_bytes()),
        "record_mapping": dict(zip(merge.ROLES, ["packing-new", "dual-new", "v05-certified-d6"])),
        "deduplicated_arm_ids": ["packing-new", "dual-new", "v05-certified-d6"], "arms": [a[0], *b],
    }
    dump(tmp_path / "official-finalists-freeze.json", freeze)
    return tmp_path, inventory, a_rows + b_rows


def test_assemble_preserves_failed_retry_and_freeze_alias(full_fixture):
    stage, inventory, rows = full_fixture
    output = stage / "bundle"
    result = merge.assemble(stage, output, inventory_path=inventory)
    assert result["coverage"]["final_runs"] == 4
    assert result["design"]["tag"] == merge.DESIGN_TAG
    assert result["design"]["record_mapping"]["v06_integrated"] == "v05-certified-d6"
    assert result["design"]["arm_source_phase"]["v05-certified-d6"] == merge.PHASES[0]
    by_arm = {row["arm_id"]: row for row in result["runs"]}
    assert by_arm["packing-new"]["status"] == "infrastructure_error"
    assert by_arm["packing-new"]["score_treatment"] == "full_sheet_penalty"
    assert by_arm["packing-new"]["run_dir"] == "retries/000001-2"
    assert by_arm["packing-new"]["input_path"] is None
    assert by_arm["dual-new"]["input_path"] == rows[-1]["input_path"]
    assert by_arm["dual-new"]["source_phase"] == merge.PHASES[1]
    best = result["cases"][0]["new_bks_120s"]
    assert best["verified_n"] == 4
    assert best["local_optimality"]["status"] == "proven_optimal"
    book = result["new_bks_120s"]
    assert book["population_score"]["inputs"] == 1
    assert book["local_optimality_counts"] == {"proven_optimal": 1}
    reference = book["references_by_sha256"][best["reference_sha256"]]
    assert digest(_encode(reference)) == best["reference_sha256"]
    assert reference["arm_id"] == "dual-new"
    assert reference["output_sha256"] == reference["candidate_sha256"] == rows[-1]["output_sha256"]
    assert reference["token_sha256"] == rows[-1]["external_recheck_evidence"]["token.json"]
    assert result["by_arm"]["packing-new"]["failure_penalty"]["wa_interval_mm2"] == ["9000000"] * 2
    assert json.loads((output / "registry.json").read_bytes()) == result
    retry_archive = output / "sources" / merge.PHASES[1] / "attempts.jsonl"
    assert retry_archive.read_bytes() == (stage / merge.PHASES[1] / "attempts.jsonl").read_bytes()
    for line in (output / "SHA256SUMS").read_text().splitlines():
        expected, relative = line.split("  ", 1)
        assert expected == digest((output / relative).read_bytes())
    with pytest.raises(ValueError, match="already exists"):
        merge.assemble(stage, output, inventory_path=inventory)


@pytest.mark.parametrize("change,message", [
    ("ledger", "stale runs.jsonl"),
    ("attempts", "stale attempts.jsonl"),
    ("progress", "progress and summary disagree"),
    ("recipe", "frozen recipe"),
    ("selection", "stale freeze"),
    ("pclass", "P-class runtime provenance"),
])
def test_refuses_stale_or_incompatible_input(full_fixture, change, message):
    stage, inventory, rows = full_fixture
    challenger = stage / merge.PHASES[1]
    if change == "ledger":
        wrong = dict(rows[-1], n=0)
        write_ledger(challenger / "runs.jsonl", [rows[-2], wrong])
    if change == "attempts":
        write_ledger(challenger / "attempts.jsonl", rows[-2:])
    if change == "progress":
        dump(challenger / "progress.json", {"status": "running"})
    if change == "recipe":
        path = stage / "official-finalists-freeze.json"
        doc = json.loads(path.read_bytes())
        doc["arms"][1]["argv"] = ["changed"]
        dump(path, doc)
    if change == "selection":
        (stage / "finalist-development-120/runs.jsonl").write_bytes(b"{}\n")
    if change == "pclass":
        path = challenger / "provenance.json"
        doc = json.loads(path.read_bytes())
        doc["runtime_profile"]["core_class"] = "efficiency"
        dump(path, doc)
    output = stage / "bundle"
    with pytest.raises(ValueError, match=message):
        merge.assemble(stage, output, inventory_path=inventory)
    assert not output.exists()


def test_cross_phase_checks_inventory_budget_and_efficiency_class(full_fixture):
    stage, inventory_path, _ = full_fixture
    a, b = (merge._read_phase(stage / name) for name in merge.PHASES)
    inventory = json.loads(inventory_path.read_bytes())
    freeze = json.loads((stage / "official-finalists-freeze.json").read_bytes())
    pin = freeze["selection_ledger_sha256"]

    wrong_inventory = [dict(inventory[0], sha256="0" * 64)]
    with pytest.raises(ValueError, match="differs from the official inventory"):
        merge._validate_design(a, b, wrong_inventory, freeze, pin)
    budget = dict(b.provenance["budget"], job_memory_limit_bytes=9000)
    with pytest.raises(ValueError, match="provenance differs on budget"):
        merge._validate_design(a, replace(b, provenance=dict(b.provenance, budget=budget)), inventory, freeze, pin)
    runtime = dict(b.provenance["runtime_profile"], slots=[[1, 2]])
    with pytest.raises(ValueError, match="Windows P-class identifier differs"):
        merge._validate_design(a, replace(b, provenance=dict(b.provenance, runtime_profile=runtime)), inventory, freeze, pin)


def test_no_credible_output_has_exact_penalty_and_no_optimality():
    case_id = "disk"
    population = {case_id: SimpleNamespace(problem=PROBLEM)}
    landscape = [{
        "case_id": case_id, "bound": {"upper": 0},
        "bks": {"long": {"n": 4}, "120s": {"n": 2}},
    }]
    result = _full120_bks(landscape, population, {case_id: [{"verified": False}]}, {}, {})
    best = landscape[0]["new_bks_120s"]
    assert best["status"] == "no_credible_output"
    assert best["reference_sha256"] is None
    assert best["verified_n"] is None
    assert best["wa_interval_mm2"] == ["9000000", "9000000"]
    assert result["population_score"] == result["failure_penalty"]
    assert result["population_score"]["inputs"] == 1
    assert result["local_optimality_counts"] == {"no_incumbent": 1}
    assert result["historical_tier_counts"] == {"120s": 1, "long": 1}


def test_archived_official_manifests_allow_only_the_known_split_note_alias():
    old = {"split_notes": "training development, with reserved external holdout excluded", "cache_policy": "cache"}
    new = {"split_notes": "development, with reserved external holdout excluded", "cache_policy": "cache"}
    assert merge._same_official_setup(old, new)
    assert not merge._same_official_setup(old, dict(new, cache_policy="cold"))
    assert not merge._same_official_setup(old, dict(new, split_notes="holdout"))


def test_baseline_recipe_matches_relocated_pinned_wrapper_only():
    one = r"E:\runner-one\v05_pinned_solver.py"
    two = r"E:\runner-two\v05_pinned_solver.py"
    sha = "3" * 64
    a = {"id": "v05-certified-d6", "argv": ["python", one, "baseline", "--seconds", "{seconds}"],
         "artifacts": {one: sha}}
    b = dict(a, argv=["python", two, *a["argv"][2:]], artifacts={two: sha})
    assert merge._same_recipe(a["id"], a, b)
    assert not merge._same_recipe("v06-challenger", a, b)
    assert not merge._same_recipe(a["id"], a, dict(b, artifacts={two: "4" * 64}))
    assert not merge._same_recipe(a["id"], a, dict(b, argv=[*b["argv"][:-1], "118"]))
    assert not merge._same_recipe(a["id"], a, dict(b, artifacts={two: sha, "extra.exe": sha}))
