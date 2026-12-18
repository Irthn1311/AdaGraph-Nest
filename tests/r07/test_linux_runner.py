from pathlib import Path
import os
import sys
import time

import pytest

from adagraph_nest.r07.isolated_verify import IsolatedVerifier
from adagraph_nest.r07.problem import MAX_OUTPUT_BYTES, parse
from adagraph_nest.r07.runner import run_invocation
from adagraph_nest.r07.verifier import verify_bytes


pytestmark = pytest.mark.skipif(sys.platform != "linux", reason="Linux process groups and subreaping")
INPUT = b'{"L":6000,"W":1500,"pieces":[{"id":"disk","quantity":1,"radius":2}]}'


def run(tmp_path, *args, seconds=4, **settings):
    return run_invocation(
        [sys.executable, *args], cwd=tmp_path, stdout_path=tmp_path / "stdout",
        stderr_path=tmp_path / "stderr", wall_seconds=seconds, **settings,
    )


def test_captures_bytes_and_truncates(tmp_path):
    (tmp_path / "stdout").write_bytes(b"stale contents")
    result = run(tmp_path, "-c",
                 "import os, sys; assert not sys.stdin.read(); os.write(1, b'\\xff'); os.write(2, b'err')")
    assert result.status == "exited" and result.returncode == 0
    assert result.deadline_met and result.cpu_seconds >= 0 and result.reported_peak_job_memory_bytes > 0
    assert (tmp_path / "stdout").read_bytes() == b"\xff"
    assert (tmp_path / "stderr").read_bytes() == b"err"


@pytest.mark.parametrize("hang", [True, False])
def test_reaps_group(tmp_path, hang):
    code = """
import signal, subprocess, time
from pathlib import Path
child = subprocess.Popen(["sleep", "60"])
Path("child").write_text(str(child.pid))
if {hang}:
    signal.signal(signal.SIGTERM, signal.SIG_IGN)
    time.sleep(60)
"""
    result = run(tmp_path, "-c", code.format(hang=hang), seconds=1.5, cleanup_reserve_seconds=0.35,
                 sample_working_set=True)
    assert result.status == ("timed_out" if hang else "exited"), result
    assert result.termination_requested and result.cleanup_confirmed and result.deadline_met, result
    with pytest.raises(ProcessLookupError):
        os.killpg(result.pid, 0)
    assert not Path("/proc", (tmp_path / "child").read_text()).exists()


def test_isolated_verify_and_d0_cli(tmp_path):
    input_path = tmp_path / "input.json"
    input_path.write_bytes(INPUT)
    result = run(tmp_path, "-m", "adagraph_nest.r07.solve", str(input_path), "--engine", "D0",
                 "--target-k", "2", "--seconds", "6", seconds=8)
    assert result.returncode == 0 and result.deadline_met, (tmp_path / "stderr").read_text()
    raw = (tmp_path / "stdout").read_bytes()
    token = verify_bytes(parse(INPUT), raw)
    assert token.verdict == "VALID" and token.n == 2
    isolate = IsolatedVerifier(input_path, tmp_path, 128 << 20)
    assert isolate(parse(INPUT), raw, MAX_OUTPUT_BYTES, time.monotonic() + 3) == token


def test_timeout_cancels_nested_runner(tmp_path):
    code = """
import sys
from adagraph_nest.r07.runner import run_invocation
run_invocation([sys.executable, "-c",
    "import os, time; from pathlib import Path; Path('nested.pid').write_text(str(os.getpid())); time.sleep(60)"],
    cwd=".", stdout_path="nested.stdout", stderr_path="nested.stderr", wall_seconds=10)
"""
    result = run(tmp_path, "-c", code, seconds=1.5, cleanup_reserve_seconds=0.45)
    assert result.status == "timed_out" and result.deadline_met, result
    assert not Path("/proc", (tmp_path / "nested.pid").read_text()).exists()
