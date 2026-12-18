"""Exercise affinity, checkpoint recovery, and physical-core counterbalancing."""

from collections import Counter
from hashlib import sha256
import json
import os
from pathlib import Path
import sys
from types import SimpleNamespace

import pytest

from adagraph_nest.r07 import runner
from adagraph_nest.r07.v06_host import topology
from adagraph_nest.r07.v06_parallel import Checkpoint, _plans, _write


def test_each_core_counterbalances_arm_order():
    cases = [SimpleNamespace(id=f"case-{index}") for index in range(12)]
    arms = [SimpleNamespace(id=identifier) for identifier in ("a", "b")]
    _, schedule, runs = _plans(cases, [23], arms, {"strategy": "counterbalance", "seed": 121}, 6, "ab" * 32)
    assert len({row.run_id for row in runs}) == len(runs) == 24
    for slot in range(6):
        assert Counter(row["arm_ids"][0] for row in schedule if row["cpu_slot"] == slot) == {"a": 1, "b": 1}


def test_resume_reads_atomic_receipt_and_deduplicates_views(tmp_path):
    runs = [SimpleNamespace(index=1, run_id=sha256(b"x").hexdigest())]
    checkpoint = Checkpoint(tmp_path)
    attempt = checkpoint.claim(runs[0])
    folder = checkpoint.location(1, attempt)
    folder.mkdir(parents=True)
    row = {"run": 1, "attempt": attempt, "run_id": runs[0].run_id, "status": "valid"}
    _write(folder / "result.json", row)
    checkpoint.db.close()
    (tmp_path / "runs.jsonl").write_bytes(b"interrupted projection")
    resumed = Checkpoint(tmp_path)
    try:
        assert resumed.restore(runs) == [row]
        assert resumed.restore(runs) == [row]
        assert [json.loads(line) for line in (tmp_path / "attempts.jsonl").read_bytes().splitlines()] == [row]
        assert [json.loads(line) for line in (tmp_path / "runs.jsonl").read_bytes().splitlines()] == [row]
    finally:
        resumed.db.close()


@pytest.mark.skipif(os.name != "nt", reason="Windows Job Object affinity")
def test_windows_job_child_observes_pinned_affinity(tmp_path):
    mask = topology()[0].one_thread
    code = """
import ctypes as c
k = c.WinDLL('kernel32', use_last_error=True)
k.GetCurrentProcess.restype = c.c_void_p
k.GetProcessAffinityMask.argtypes = (c.c_void_p, c.POINTER(c.c_size_t), c.POINTER(c.c_size_t))
process, system = c.c_size_t(), c.c_size_t()
assert k.GetProcessAffinityMask(k.GetCurrentProcess(), c.byref(process), c.byref(system))
print(process.value)
"""
    output = tmp_path / "stdout"
    result = runner.run_invocation([sys.executable, "-c", code], cwd=tmp_path,
                                   stdout_path=output, stderr_path=tmp_path / "stderr", wall_seconds=6,
                                   job_affinity_mask=mask, job_memory_limit_bytes=128 << 20)
    assert result.cleanup_confirmed and result.deadline_met and result.returncode == 0
    assert int(output.read_text()) == mask
