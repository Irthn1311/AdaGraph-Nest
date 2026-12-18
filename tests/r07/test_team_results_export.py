"""Readable historical export does not require the original input bytes."""
import csv
import json
from pathlib import Path
import runpy

import pytest

export = runpy.run_path(str(Path(__file__).resolve().parents[2] /
                            "scripts/r07/export_team_results.py"))["export"]


def test_original_filename_and_failure_status_export(tmp_path):
    stage = tmp_path / "stage"
    phase = stage / "horizon120"
    phase.mkdir(parents=True)
    cases = [{"id": "agn-old", "input": "E:/data/train/set_000123.json", "split": "development"},
             {"id": "held", "input": "E:/data/secret/set_000124.json", "split": "heldout"}]
    plan = {"cases": cases, "wall_seconds": 120, "arms": [{"id": "D6"}], "seeds": [7]}
    (phase / "manifest.json").write_text(json.dumps(plan))
    (phase / "summary.json").write_text(json.dumps({"status": "complete"}))
    rows = [{"case_id": c["id"], "split": c["split"], "arm_id": "D6", "seed": 7,
             "status": "timeout", "n": 0, "wa_lower_mm2": "9000000", "wa_upper_mm2": "9000000",
             "input_sha256": "a" * 64} for c in cases]
    (phase / "runs.jsonl").write_text("\n".join(map(json.dumps, rows)))
    out = tmp_path / "export"
    export(stage, out)
    registry = json.loads((out / "CASE_REGISTRY_READABLE.json").read_text())
    assert [r["input"] for r in registry["cases"]] == ["set_000123.json"]
    with (out / "BENCHMARK_RESULTS.csv").open(newline="") as stream:
        [result] = list(csv.DictReader(stream))
    assert (result["input"], result["arm"], result["status"], result["wa_upper_m2"]) == (
        "set_000123.json", "D6", "timeout", "9.000000")
    assert "agn-old" not in (out / "BENCHMARK_RESULTS.csv").read_text()
    assert "sha" not in (out / "BENCHMARK_RESULTS.csv").read_text()
    with pytest.raises(ValueError, match="new output directory"):
        export(stage, out)


def test_fixed_target_phase_preserves_supplemental_inputs_separately(tmp_path):
    stage = tmp_path / "stage"
    private = stage / "private"
    phase = private / "factorial"
    phase.mkdir(parents=True)
    registered = {"id": "old-main-id", "input": "set_999991.json", "split": "development"}
    supplemental = {"id": "old-pilot-id", "input": "set_999992.json", "split": "development"}
    (private / "CASE_MANIFEST.json").write_text(json.dumps({"cases": [registered]}), encoding="utf-8")
    (phase / "manifest.json").write_text(json.dumps({"cases": [supplemental], "wall_seconds": 12,
                                                    "arms": [{"id": "direct"}], "seeds": [7]}), encoding="utf-8")
    (phase / "summary.json").write_text(json.dumps({"status": "complete"}), encoding="utf-8")
    row = {"case_id": "old-pilot-id", "split": "development", "arm_id": "direct", "seed": 7,
           "status": "valid", "n": 0, "wa_lower_mm2": "9000000", "wa_upper_mm2": "9000000"}
    (phase / "runs.jsonl").write_text(json.dumps(row) + "\n", encoding="utf-8")
    out = tmp_path / "export"
    export(stage, out)
    register = json.loads((out / "CASE_REGISTRY_READABLE.json").read_bytes())
    assert [case["input"] for case in register["cases"]] == ["set_999991.json"]
    assert [case["input"] for case in register["supplemental_cases"]] == ["set_999992.json"]
    assert b"set_999992.json,direct,7,12,valid,0,9.000000,9.000000" in (out / "BENCHMARK_RESULTS.csv").read_bytes()
