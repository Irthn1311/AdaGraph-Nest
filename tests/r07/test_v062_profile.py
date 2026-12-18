import importlib.util
import json
from pathlib import Path

import pytest

from adagraph_nest.r07.problem import parse


_SPEC = importlib.util.spec_from_file_location(
    "v062_profile", Path(__file__).resolve().parents[2] / "scripts" / "r07" / "v062_profile.py",
)
profile = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(profile)


def test_statistics_report_sample_size_and_missing_rss():
    assert profile.stats(range(1, 21)) == {"n": 20, "median": 10.5, "p95": 19, "max": 20}
    job = {"started_at": 1, "finished_at": 3, "execution_cutoff": 4,
           "reported_peak_job_memory_bytes": 2 * profile.MIB, "working_set_samples": 0}
    values = profile.job_metrics(job)
    assert values["job_wall_s"] == 2
    assert values["job_peak_commit_mib"] == 2
    assert profile.stats([values["sampled_peak_tree_rss_mib"]])["n"] == 0


def _archive_row(case, vertices, n=1):
    return {"arm_id": "arm", "case_id": case, "status": "valid", "verified_n": n,
            "case_metadata": {"vertices_with_multiplicity": vertices}}


def test_replay_selection_distinct_cases_and_positive_snapshots():
    records = [_archive_row("A", 4, 1), _archive_row("A", 4, 2),
               _archive_row("B", 10), _archive_row("C", 25), _archive_row("D", 100, 0)]
    assert [(size, row["case_id"], row["verified_n"]) for size, row in profile.selection(records)] == [
        ("low", "A", 2), ("middle", "B", 1), ("high", "C", 1)]


def test_development_gate_rejects_other_splits_before_opening_ledger(tmp_path):
    (tmp_path / "manifest.json").write_text(json.dumps({"cases": [{"id": "case", "split": "heldout"}]}))
    (tmp_path / "summary.json").write_text("{}")
    with pytest.raises(ValueError, match="development"):
        profile.development_rows(tmp_path)


def test_reject_path_and_byte_mismatch(tmp_path):
    candidate = tmp_path / "cohort" / "candidate.json"
    candidate.parent.mkdir()
    candidate.write_bytes(b"test")
    with pytest.raises(ValueError, match="escapes"):
        profile.in_phase(candidate, tmp_path / "other")
    with pytest.raises(ValueError, match="artifact digest"):
        profile.checked(candidate, "bad digest")
    assert profile.checked(candidate, profile.digest(b"test")) == b"test"


def test_complexity_counts_disks_and_concavity_with_multiplicity():
    problem = parse(b'{"L":6000,"W":1500,"pieces":['
                    b'{"id":"disk","quantity":2,"radius":110},'
                    b'{"id":"part","quantity":3,"vertices":[[0,0],[20,0],[20,10],[10,10],[10,20],[0,20]]}]}')
    measured = profile.shape_metrics(problem, 2, b"wire")
    assert measured == {"piece_types": 2, "kit_pieces": 5, "kit_disks": 2,
                        "kit_concave_polygons": 3, "max_polygon_vertices": 6, "placements": 10,
                        "placed_vertices": 36, "output_bytes": 4}
