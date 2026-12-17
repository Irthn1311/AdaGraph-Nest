import ctypes
import os
import sys
import textwrap
import time
from ctypes import wintypes

import pytest

from adagraph_nest.r07 import runner


pytestmark = pytest.mark.skipif(os.name != "nt", reason="requires Windows Job Objects")


def _run(tmp_path, code, *args, wall_seconds=4, reserve=0.4, memory_limit=None, affinity_mask=None):
    return runner.run_invocation(
        [sys.executable, "-B", "-c", textwrap.dedent(code), *args],
        cwd=tmp_path,
        stdout_path=tmp_path / "stdout.bin",
        stderr_path=tmp_path / "stderr.bin",
        wall_seconds=wall_seconds,
        cleanup_reserve_seconds=reserve,
        job_memory_limit_bytes=memory_limit,
        job_affinity_mask=affinity_mask,
    )


def _assert_reaped(pid, wait_ms=0):
    api = ctypes.WinDLL("kernel32", use_last_error=True)
    api.OpenProcess.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
    api.OpenProcess.restype = wintypes.HANDLE
    api.WaitForSingleObject.argtypes = [wintypes.HANDLE, wintypes.DWORD]
    api.WaitForSingleObject.restype = wintypes.DWORD
    api.CloseHandle.argtypes = [wintypes.HANDLE]
    api.CloseHandle.restype = wintypes.BOOL
    synchronize = 0x00100000
    handle = api.OpenProcess(synchronize, False, pid)
    if not handle:
        assert ctypes.get_last_error() == 87  # ERROR_INVALID_PARAMETER for a vanished PID.
        return
    try:
        assert api.WaitForSingleObject(handle, wait_ms) == 0
    finally:
        api.CloseHandle(handle)


@pytest.mark.parametrize("exit_code", [0, 23, 259])
def test_exit_captures_bytes_argv_and_cwd(tmp_path, exit_code):
    argument = 'space é "quote" \\'
    stdout = tmp_path / "stdout.bin"
    stdout.write_bytes(b"old output that must be truncated")
    result = _run(tmp_path, """
        import os, sys
        from pathlib import Path

        assert sys.stdin.buffer.read() == b''
        Path('child-cwd.txt').write_text(sys.argv[1], encoding='utf-8')
        os.write(1, bytes([255, 0]))
        os.write(2, b'error stream')
        sys.exit(int(sys.argv[2]))
    """, argument, str(exit_code))

    assert result.status == "exited"
    assert result.returncode == exit_code
    assert result.pid and result.elapsed_seconds > 0
    assert result.finished_at <= result.deadline
    assert result.deadline_met and result.cleanup_confirmed
    assert not result.termination_requested and not result.errors
    assert result.cpu_seconds >= 0
    assert result.reported_peak_job_memory_bytes > 0
    assert result.total_processes >= 1
    assert stdout.read_bytes() == b"\xff\x00"
    assert (tmp_path / "stderr.bin").read_bytes() == b"error stream"
    assert (tmp_path / "child-cwd.txt").read_text(encoding="utf-8") == argument
    _assert_reaped(result.pid)


def test_job_memory_cap_is_enforced(tmp_path):
    limit = 64 << 20
    result = _run(tmp_path, """
        try:
            bytearray(128 << 20)
        except MemoryError:
            print("commit denied")
        else:
            raise SystemExit(42)
    """, memory_limit=limit)
    assert result.status == "exited" and result.returncode == 0
    assert result.cleanup_confirmed and not result.errors
    assert result.job_memory_limit_bytes == limit
    assert result.reported_peak_job_memory_bytes > 0
    assert (tmp_path / "stdout.bin").read_bytes().strip() == b"commit denied"


def test_job_affinity_limits_real_child(tmp_path):
    api = ctypes.WinDLL("kernel32", use_last_error=True)
    api.GetCurrentProcess.restype = wintypes.HANDLE
    api.GetProcessAffinityMask.argtypes = [
        wintypes.HANDLE, ctypes.POINTER(ctypes.c_size_t), ctypes.POINTER(ctypes.c_size_t),
    ]
    process_mask = ctypes.c_size_t()
    system_mask = ctypes.c_size_t()
    assert api.GetProcessAffinityMask(api.GetCurrentProcess(), ctypes.byref(process_mask), ctypes.byref(system_mask))
    mask = process_mask.value & -process_mask.value
    result = _run(tmp_path, """
        import ctypes
        from ctypes import wintypes
        api = ctypes.WinDLL("kernel32", use_last_error=True)
        api.GetCurrentProcess.restype = wintypes.HANDLE
        api.GetProcessAffinityMask.argtypes = [
            wintypes.HANDLE, ctypes.POINTER(ctypes.c_size_t), ctypes.POINTER(ctypes.c_size_t),
        ]
        process_mask = ctypes.c_size_t()
        system_mask = ctypes.c_size_t()
        assert api.GetProcessAffinityMask(api.GetCurrentProcess(), ctypes.byref(process_mask), ctypes.byref(system_mask))
        print(process_mask.value)
    """, affinity_mask=mask)
    assert result.status == "exited" and result.returncode == 0
    assert result.job_affinity_mask == mask
    assert (tmp_path / "stdout.bin").read_bytes().strip() == str(mask).encode("ascii")


_TREE = """
    import subprocess, sys, time
    from pathlib import Path

    child = subprocess.Popen([sys.executable, '-B', '-c',
        'from pathlib import Path; import os, time; '
        'pid_file = Path("worker.tmp"); pid_file.write_text(str(os.getpid())); '
        'pid_file.rename("worker.pid"); time.sleep(60)'])
    Path('launcher.pid').write_text(str(child.pid))
    while not Path('worker.pid').exists():
        time.sleep(0.01)
    if sys.argv[1] == 'hang':
        time.sleep(60)
"""


@pytest.mark.parametrize("mode, status", [("hang", "timed_out"), ("exit", "exited")])
def test_reaps_running_descendants_on_timeout_or_root_exit(tmp_path, mode, status):
    result = _run(tmp_path, _TREE, mode, wall_seconds=2, reserve=0.5)

    assert result.status == status
    assert result.returncode == (0 if mode == "exit" else None)
    assert result.termination_requested and result.cleanup_confirmed and result.deadline_met
    assert not result.errors
    if mode == "hang":
        assert result.finished_at >= result.execution_cutoff - 0.001
    for pid_file in ("launcher.pid", "worker.pid"):
        _assert_reaped(int((tmp_path / pid_file).read_text()))
    _assert_reaped(result.pid)


def test_fast_launch_error_is_measured(tmp_path):
    result = runner.run_invocation(
        ["missing.exe"], cwd=tmp_path, stdout_path=tmp_path / "stdout.bin",
        stderr_path=tmp_path / "stderr.bin", wall_seconds=4,
    )

    assert result.status == "error" and result.pid is None and result.returncode is None
    assert result.elapsed_seconds > 0 and result.deadline_met
    assert result.cleanup_confirmed and not result.termination_requested
    assert "CreateProcessW" in result.errors[0]


@pytest.mark.parametrize("startup_delay, on_time", [(0.85, True), (1.55, False)])
def test_suspended_child_never_runs_past_startup_cutoff(tmp_path, monkeypatch, startup_delay, on_time):
    create_suspended = runner._create_suspended

    def delayed_startup(*args):
        create_suspended(*args)
        # Consume the execution allowance after real process creation.
        time.sleep(startup_delay)

    monkeypatch.setattr(runner, "_create_suspended", delayed_startup)
    result = _run(tmp_path, "from pathlib import Path; Path('ran').touch()",
                  wall_seconds=1.4, reserve=0.65)

    assert result.pid and result.status == "timed_out" and result.returncode is None
    assert result.termination_requested
    assert result.deadline_met == on_time
    assert (result.finished_at <= result.deadline) == on_time
    assert not (tmp_path / "ran").exists()
    if result.cleanup_confirmed:
        _assert_reaped(result.pid)
    else:
        assert not on_time and result.errors
        _assert_reaped(result.pid, wait_ms=2000)
