"""Measured local invocations using Windows jobs or POSIX process groups."""

from __future__ import annotations

import ctypes as C
import math
import os
import stat
import subprocess
import time
from collections.abc import Sequence
from contextlib import ExitStack
from ctypes import wintypes as W
from dataclasses import asdict, dataclass
from functools import lru_cache
from typing import Literal


@dataclass(frozen=True)
class InvocationResult:
    """Root outcome plus independent observations of cleanup and wall time.

    A termination request may fail or finish asynchronously. A job drained
    after the deadline can have cleanup_confirmed=True and deadline_met=False.
    """

    argv: tuple[str, ...]
    cwd: str
    stdout_path: str
    stderr_path: str
    started_at: float
    execution_cutoff: float
    deadline: float
    finished_at: float
    status: Literal["exited", "timed_out", "error"]
    pid: int | None
    returncode: int | None
    termination_requested: bool
    cleanup_confirmed: bool
    errors: tuple[str, ...]
    cpu_seconds: float | None
    reported_peak_job_memory_bytes: int | None
    total_processes: int | None
    job_memory_limit_bytes: int | None
    job_affinity_mask: int | None
    sampled_peak_tree_working_set_bytes: int | None = None
    working_set_samples: int = 0
    working_set_sample_errors: int = 0

    @property
    def elapsed_seconds(self) -> float:
        return self.finished_at - self.started_at

    @property
    def deadline_met(self) -> bool:
        return self.cleanup_confirmed and self.finished_at <= self.deadline


_CREATE_SUSPENDED = 0x00000004
_EXTENDED_STARTUPINFO_PRESENT = 0x00080000
_STARTF_USESTDHANDLES = 0x00000100
_PROC_THREAD_ATTRIBUTE_HANDLE_LIST = 0x00020002
_PROC_THREAD_ATTRIBUTE_JOB_LIST = 0x0002000D
_JOB_OBJECT_BASIC_ACCOUNTING_INFORMATION = 1
_JOB_OBJECT_BASIC_PROCESS_ID_LIST = 3
_JOB_OBJECT_EXTENDED_LIMIT_INFORMATION = 9
_JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE = 0x00002000
_JOB_OBJECT_LIMIT_JOB_MEMORY = 0x00000200
_JOB_OBJECT_LIMIT_AFFINITY = 0x00000010
_WAIT_OBJECT_0 = 0
_WAIT_TIMEOUT = 258
_MAX_FINITE_WAIT_MS = 0xFFFFFFFE
_ERROR_INSUFFICIENT_BUFFER = 122
_ERROR_INVALID_PARAMETER = 87
_ERROR_MORE_DATA = 234
_DWORD_FAILURE = 0xFFFFFFFF
_SYNCHRONIZE = 0x00100000
_posix_cancelled = False
_PROCESS_QUERY_LIMITED_INFORMATION = 0x1000


class _StartupInfo(C.Structure):
    _fields_ = [
        ("cb", W.DWORD), ("lpReserved", W.LPWSTR), ("lpDesktop", W.LPWSTR),
        ("lpTitle", W.LPWSTR), ("dwX", W.DWORD), ("dwY", W.DWORD),
        ("dwXSize", W.DWORD), ("dwYSize", W.DWORD), ("dwXCountChars", W.DWORD),
        ("dwYCountChars", W.DWORD), ("dwFillAttribute", W.DWORD),
        ("dwFlags", W.DWORD), ("wShowWindow", W.WORD), ("cbReserved2", W.WORD),
        ("lpReserved2", C.c_void_p), ("hStdInput", W.HANDLE),
        ("hStdOutput", W.HANDLE), ("hStdError", W.HANDLE),
    ]


class _StartupInfoEx(C.Structure):
    _fields_ = [("StartupInfo", _StartupInfo), ("lpAttributeList", C.c_void_p)]


class _ProcessInformation(C.Structure):
    _fields_ = [
        ("hProcess", W.HANDLE), ("hThread", W.HANDLE),
        ("dwProcessId", W.DWORD), ("dwThreadId", W.DWORD),
    ]


class _BasicLimitInformation(C.Structure):
    _fields_ = [
        ("PerProcessUserTimeLimit", C.c_int64), ("PerJobUserTimeLimit", C.c_int64),
        ("LimitFlags", W.DWORD), ("MinimumWorkingSetSize", C.c_size_t),
        ("MaximumWorkingSetSize", C.c_size_t), ("ActiveProcessLimit", W.DWORD),
        ("Affinity", C.c_size_t), ("PriorityClass", W.DWORD),
        ("SchedulingClass", W.DWORD),
    ]


class _ExtendedLimitInformation(C.Structure):
    _fields_ = [
        ("BasicLimitInformation", _BasicLimitInformation),
        ("IoInfo", C.c_uint64 * 6), ("ProcessMemoryLimit", C.c_size_t),
        ("JobMemoryLimit", C.c_size_t), ("PeakProcessMemoryUsed", C.c_size_t),
        ("PeakJobMemoryUsed", C.c_size_t),
    ]


class _ProcessMemoryCounters(C.Structure):
    _fields_ = [
        ("cb", W.DWORD), ("PageFaultCount", W.DWORD),
        ("PeakWorkingSetSize", C.c_size_t), ("WorkingSetSize", C.c_size_t),
        ("QuotaPeakPagedPoolUsage", C.c_size_t), ("QuotaPagedPoolUsage", C.c_size_t),
        ("QuotaPeakNonPagedPoolUsage", C.c_size_t), ("QuotaNonPagedPoolUsage", C.c_size_t),
        ("PagefileUsage", C.c_size_t), ("PeakPagefileUsage", C.c_size_t),
    ]


class _BasicAccountingInformation(C.Structure):
    _fields_ = [
        ("TotalUserTime", C.c_int64), ("TotalKernelTime", C.c_int64),
        ("ThisPeriodTotalUserTime", C.c_int64), ("ThisPeriodTotalKernelTime", C.c_int64),
        ("TotalPageFaultCount", W.DWORD), ("TotalProcesses", W.DWORD),
        ("ActiveProcesses", W.DWORD), ("TotalTerminatedProcesses", W.DWORD),
    ]


@lru_cache(maxsize=1)
def _kernel32():
    api = C.WinDLL("kernel32", use_last_error=True)
    ptr = C.c_void_p
    signatures = {
        "CreateJobObjectW": (W.HANDLE, ptr, W.LPCWSTR),
        "SetInformationJobObject": (W.BOOL, W.HANDLE, C.c_int, ptr, W.DWORD),
        "QueryInformationJobObject": (W.BOOL, W.HANDLE, C.c_int, ptr, W.DWORD, ptr),
        "TerminateJobObject": (W.BOOL, W.HANDLE, W.UINT),
        "InitializeProcThreadAttributeList": (W.BOOL, ptr, W.DWORD, W.DWORD, ptr),
        "UpdateProcThreadAttribute": (W.BOOL, ptr, W.DWORD, C.c_size_t,
                                      ptr, C.c_size_t, ptr, ptr),
        "DeleteProcThreadAttributeList": (None, ptr),
        "CreateProcessW": (W.BOOL, W.LPCWSTR, W.LPWSTR, ptr, ptr, W.BOOL,
                           W.DWORD, ptr, W.LPCWSTR, ptr, ptr),
        "ResumeThread": (W.DWORD, W.HANDLE),
        "WaitForSingleObject": (W.DWORD, W.HANDLE, W.DWORD),
        "GetExitCodeProcess": (W.BOOL, W.HANDLE, ptr),
        "CloseHandle": (W.BOOL, W.HANDLE),
        "OpenProcess": (W.HANDLE, W.DWORD, W.BOOL, W.DWORD),
        "IsProcessInJob": (W.BOOL, W.HANDLE, W.HANDLE, ptr),
        "K32GetProcessMemoryInfo": (W.BOOL, W.HANDLE, ptr, W.DWORD),
    }
    for name, (restype, *argtypes) in signatures.items():
        function = getattr(api, name)
        function.restype = restype
        function.argtypes = argtypes
    return api


def _win_error(operation):
    code = C.get_last_error()
    return C.WinError(code, f"{operation}: {C.FormatError(code).strip()}")


def _checked(function, *args):
    result = function(*args)
    if not result:
        raise _win_error(function.__name__)
    return result


class _ExecutionCutoff(Exception):
    pass


def _require_execution_time(cutoff):
    if time.monotonic() >= cutoff:
        raise _ExecutionCutoff


def _create_suspended(api, job, process, owner, argv, cwd, stdout_path, stderr_path, cutoff):
    import msvcrt

    with ExitStack() as launch:
        stdin = launch.enter_context(open(os.devnull, "rb", buffering=0))
        stdout = launch.enter_context(open(stdout_path, "ab", buffering=0))
        stderr = launch.enter_context(open(stderr_path, "ab", buffering=0))
        if os.path.samefile(stdout_path, stderr_path):
            raise OSError("stdout and stderr must be separate files")
        for stream in (stdout, stderr):
            if not stat.S_ISREG(os.fstat(stream.fileno()).st_mode):
                raise OSError("stdout and stderr must be regular files")
            stream.truncate(0)
            stream.seek(0)

        std_handles = (W.HANDLE * 3)(
            *(msvcrt.get_osfhandle(stream.fileno()) for stream in (stdin, stdout, stderr))
        )
        # Both arrays must outlive the attribute list. The job handle is not inherited.
        job_handles = (W.HANDLE * 1)(job)
        for handle in std_handles:
            os.set_handle_inheritable(handle, True)
        size = C.c_size_t()
        api.InitializeProcThreadAttributeList(None, 2, 0, C.byref(size))
        if C.get_last_error() != _ERROR_INSUFFICIENT_BUFFER:
            raise _win_error("InitializeProcThreadAttributeList size query")
        attributes = C.create_string_buffer(size.value)
        _checked(api.InitializeProcThreadAttributeList, attributes, 2, 0, C.byref(size))
        launch.callback(api.DeleteProcThreadAttributeList, attributes)
        _checked(api.UpdateProcThreadAttribute, attributes, 0,
                 _PROC_THREAD_ATTRIBUTE_HANDLE_LIST, std_handles, C.sizeof(std_handles), None, None)
        _checked(api.UpdateProcThreadAttribute, attributes, 0,
                 _PROC_THREAD_ATTRIBUTE_JOB_LIST, job_handles, C.sizeof(job_handles), None, None)

        startup = _StartupInfoEx()
        startup.StartupInfo.cb = C.sizeof(startup)
        startup.StartupInfo.dwFlags = _STARTF_USESTDHANDLES
        stdin_handle, stdout_handle, stderr_handle = std_handles
        startup.StartupInfo.hStdInput = stdin_handle
        startup.StartupInfo.hStdOutput = stdout_handle
        startup.StartupInfo.hStdError = stderr_handle
        startup.lpAttributeList = C.cast(attributes, C.c_void_p)
        executable = os.path.abspath(os.path.join(cwd, argv[0]))
        command_line = C.create_unicode_buffer(subprocess.list2cmdline(argv))
        _require_execution_time(cutoff)
        _checked(api.CreateProcessW, executable, command_line, None, None, True,
                 _CREATE_SUSPENDED | _EXTENDED_STARTUPINFO_PRESENT, None, cwd,
                 C.byref(startup), C.byref(process))
        owner.callback(_checked, api.CloseHandle, process.hProcess)
        owner.callback(_checked, api.CloseHandle, process.hThread)


def _process_signaled(api, process, milliseconds):
    state = api.WaitForSingleObject(process, milliseconds)
    if state == _WAIT_OBJECT_0:
        return True
    if state == _WAIT_TIMEOUT:
        return False
    raise _win_error("WaitForSingleObject")


def _observe_exit(api, process, cutoff, sample=None):
    while True:
        if sample is not None:
            sample()
        remaining = cutoff - time.monotonic()
        if remaining <= 0:
            raise _ExecutionCutoff
        max_wait = _MAX_FINITE_WAIT_MS if sample is None else 100
        milliseconds = int(min(remaining * 1000, max_wait))
        if _process_signaled(api, process, milliseconds):
            _require_execution_time(cutoff)
            code = W.DWORD()
            _checked(api.GetExitCodeProcess, process, C.byref(code))
            return code.value
        if milliseconds == 0:
            raise _ExecutionCutoff


def _job_drained(api, job, process):
    accounting = _job_accounting(api, job)
    return accounting.ActiveProcesses == 0 and (not process or _process_signaled(api, process, 0))


def _job_accounting(api, job):
    accounting = _BasicAccountingInformation()
    _checked(api.QueryInformationJobObject, job, _JOB_OBJECT_BASIC_ACCOUNTING_INFORMATION,
             C.byref(accounting), C.sizeof(accounting), None)
    return accounting


def _job_peak_memory(api, job):
    limits = _ExtendedLimitInformation()
    _checked(api.QueryInformationJobObject, job, _JOB_OBJECT_EXTENDED_LIMIT_INFORMATION,
             C.byref(limits), C.sizeof(limits), None)
    return limits.PeakJobMemoryUsed


def _job_member_handles(api, job, owner):
    # JOBOBJECT_BASIC_PROCESS_ID_LIST has two DWORDs followed by ULONG_PTR IDs.
    class ProcessIds(C.Structure):
        _fields_ = [
            ("assigned", W.DWORD), ("listed", W.DWORD), ("ids", C.c_size_t * 1),
        ]

    capacity = 16
    while capacity <= 65536:
        data = C.create_string_buffer(ProcessIds.ids.offset + C.sizeof(C.c_size_t) * capacity)
        header = ProcessIds.from_buffer(data)
        if api.QueryInformationJobObject(
            job, _JOB_OBJECT_BASIC_PROCESS_ID_LIST, data, C.sizeof(data), None,
        ):
            break
        if C.get_last_error() != _ERROR_MORE_DATA:
            raise _win_error("QueryInformationJobObject process IDs")
        capacity = max(capacity * 2, header.assigned)
    else:
        raise OSError("Job member list exceeds runner limit")
    ids = (C.c_size_t * header.listed).from_buffer(data, ProcessIds.ids.offset)
    handles = []
    for pid in ids:
        handle = api.OpenProcess(_SYNCHRONIZE | _PROCESS_QUERY_LIMITED_INFORMATION, False, pid)
        if not handle:
            if C.get_last_error() == _ERROR_INVALID_PARAMETER:
                continue  # PID already exited.
            raise _win_error("OpenProcess job member")
        owner.callback(_checked, api.CloseHandle, handle)
        is_member = W.BOOL()
        _checked(api.IsProcessInJob, handle, job, C.byref(is_member))
        if is_member.value:
            handles.append(handle)
    return handles


@dataclass
class _WorkingSetSampler:
    peak: int | None = None
    samples: int = 0
    errors: int = 0

    def sample(self, api, job):
        total = 0
        try:
            with ExitStack() as owner:
                handles = _job_member_handles(api, job, owner)
                for handle in handles:
                    counters = _ProcessMemoryCounters()
                    counters.cb = C.sizeof(counters)
                    if api.K32GetProcessMemoryInfo(handle, C.byref(counters), counters.cb):
                        total += counters.WorkingSetSize
                    elif not _process_signaled(api, handle, 0):
                        self.errors += 1
                        return
        except OSError:
            self.errors += 1
            return
        if handles:
            self.samples += 1
            self.peak = max(self.peak or 0, total)


def _cleanup_job(api, job, process, deadline, errors):
    try:
        if _job_drained(api, job, process):
            return False, True
    except OSError as exc:
        errors.append(str(exc))

    try:
        with ExitStack() as owner:
            try:
                # Job accounting can reach zero just before a member signals exit.
                handles = _job_member_handles(api, job, owner)
            except OSError as exc:
                handles = None
                errors.append(str(exc))
            try:
                _checked(api.TerminateJobObject, job, 1)
            except OSError as exc:
                errors.append(str(exc))
            if handles is None:
                return True, False
            while True:
                if _job_drained(api, job, process) and all(_process_signaled(api, handle, 0) for handle in handles):
                    return True, True
                remaining = deadline - time.monotonic()
                if remaining <= 0:
                    errors.append("Job drain was not confirmed before the wall deadline")
                    return True, False
                time.sleep(min(remaining, 0.01))
    except OSError as exc:
        errors.append(str(exc))
        return True, False


def _sample_posix_group(pgid, sampler):
    from pathlib import Path

    total = 0
    try:
        for entry in Path("/proc").iterdir():
            if not entry.name.isdecimal():
                continue
            try:
                # comm may contain spaces and parentheses.
                fields = (entry / "stat").read_text().rsplit(")", 1)[1].split()
                if int(fields[2]) == pgid:
                    total += int((entry / "statm").read_text().split()[1])
            except (FileNotFoundError, ProcessLookupError, PermissionError):
                continue
    except (OSError, IndexError, ValueError):
        sampler.errors += 1
    else:
        if total:
            sampler.samples += 1
            sampler.peak = max(sampler.peak or 0, total * os.sysconf("SC_PAGE_SIZE"))


def _run_invocation_posix(argv, cwd, stdout_path, stderr_path, started_at, cutoff, deadline,
                          job_memory_limit_bytes, job_affinity_mask, sample_working_set):
    import resource
    import signal
    import sys

    errors = []
    proc = None
    status = "error"
    returncode = None
    termination_requested = False
    cleanup_confirmed = True
    cpu_seconds = peak_memory = total_processes = None
    sampler = _WorkingSetSampler() if sample_working_set else None

    def limit_child():
        if job_affinity_mask is not None and hasattr(os, "sched_setaffinity"):
            try:
                cpus = {cpu for cpu in os.sched_getaffinity(0) if job_affinity_mask >> cpu & 1}
                if cpus:
                    os.sched_setaffinity(0, cpus)
            except OSError:
                pass
        if job_memory_limit_bytes is not None and hasattr(resource, "RLIMIT_AS"):
            try:
                _, hard = resource.getrlimit(resource.RLIMIT_AS)
                cap = job_memory_limit_bytes if hard == resource.RLIM_INFINITY else min(hard, job_memory_limit_bytes)
                resource.setrlimit(resource.RLIMIT_AS, (cap, cap))
            except (OSError, ValueError, OverflowError):
                pass

    def account(usage):
        nonlocal cpu_seconds, peak_memory, total_processes
        cpu_seconds = (cpu_seconds or 0) + usage.ru_utime + usage.ru_stime
        peak_memory = max(peak_memory or 0, usage.ru_maxrss * (1 if sys.platform == "darwin" else 1024))
        total_processes = (total_processes or 0) + 1

    def poll_root():
        if proc.returncode is None:
            pid, code, usage = os.wait4(proc.pid, os.WNOHANG)
            if pid:
                proc.returncode = os.waitstatus_to_exitcode(code)
                account(usage)
        return proc.returncode

    def group_exists():
        try:
            os.killpg(proc.pid, 0)
        except ProcessLookupError:
            return False
        return True

    next_sample = started_at
    try:
        with ExitStack() as streams:
            stdin = streams.enter_context(open(os.devnull, "rb"))
            outputs = []
            stats = []
            for path in (stdout_path, stderr_path):
                fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_NONBLOCK, 0o666)
                stream = streams.enter_context(os.fdopen(fd, "wb"))
                info = os.fstat(fd)
                if not stat.S_ISREG(info.st_mode):
                    raise OSError("stdout and stderr must be regular files")
                outputs.append(stream)
                stats.append(info)
            if os.path.samestat(*stats):
                raise OSError("stdout and stderr must be separate files")
            for stream in outputs:
                stream.truncate(0)
            if _posix_cancelled:
                raise _ExecutionCutoff
            _require_execution_time(cutoff)
            proc = subprocess.Popen(
                argv, executable=os.path.join(cwd, argv[0]), cwd=cwd,
                stdin=stdin, stdout=outputs[0], stderr=outputs[1], start_new_session=True,
                preexec_fn=limit_child if job_memory_limit_bytes or job_affinity_mask else None,
            )
        while True:
            if _posix_cancelled:
                # A nested invocation's helper remains in its caller's
                # group. Forward cancellation to the detached child group.
                raise _ExecutionCutoff
            _require_execution_time(cutoff)
            code = poll_root()
            if code is not None:
                _require_execution_time(cutoff)
                status, returncode = "exited", code
                break
            now = time.monotonic()
            if sampler is not None and now >= next_sample:
                _sample_posix_group(proc.pid, sampler)
                next_sample = now + 0.075
            time.sleep(max(0, min(0.005, cutoff - time.monotonic())))
    except _ExecutionCutoff:
        status = "timed_out"
    except (OSError, subprocess.SubprocessError) as exc:
        errors.append(str(exc))
    finally:
        if proc is not None:
            cleanup_confirmed = False
            try:
                now = time.monotonic()
                cleanup_until = min(deadline, now + 0.20) if _posix_cancelled else deadline
                grace = 0 if _posix_cancelled else 0.05
                force_at = now + min(grace, max(0, cleanup_until - now) / 3)
                if group_exists():
                    termination_requested = True
                    try:
                        os.killpg(proc.pid, signal.SIGTERM)
                    except ProcessLookupError:
                        pass
                while True:
                    if poll_root() is not None:
                        while True:
                            try:
                                pid, _, usage = os.wait4(-proc.pid, os.WNOHANG)
                            except ChildProcessError:
                                break
                            if not pid:
                                break
                            account(usage)
                    now = time.monotonic()
                    if proc.returncode is not None and not group_exists():
                        cleanup_confirmed = now <= deadline
                    if cleanup_confirmed:
                        break
                    if now >= force_at:
                        try:
                            os.killpg(proc.pid, signal.SIGKILL)
                        except ProcessLookupError:
                            pass
                    if now >= cleanup_until:
                        errors.append("Process group drain was not confirmed before the wall deadline")
                        break
                    time.sleep(min(0.005, cleanup_until - now))
            except OSError as exc:
                errors.append(str(exc))

    return InvocationResult(
        tuple(argv), cwd, stdout_path, stderr_path, started_at, cutoff, deadline,
        time.monotonic(), status, None if proc is None else proc.pid, returncode,
        termination_requested, cleanup_confirmed, tuple(errors), cpu_seconds,
        max(peak_memory or 0, sampler.peak or 0) if sampler and sampler.peak else peak_memory,
        total_processes, job_memory_limit_bytes, job_affinity_mask,
        None if sampler is None else sampler.peak, 0 if sampler is None else sampler.samples,
        0 if sampler is None else sampler.errors,
    )


def _posix_invocation(*args):
    import json
    import sys

    # Python preexec callbacks run only in the single-threaded helper. On
    # Linux it also reaps orphans, even under a PID 1 that leaves zombies.
    try:
        result = subprocess.run(
            [sys.executable, os.path.abspath(__file__)],
            input=json.dumps(args), capture_output=True, text=True, check=True,
        )
        fields = json.loads(result.stdout)
    except (OSError, ValueError, subprocess.CalledProcessError) as exc:
        argv, cwd, stdout, stderr, started, cutoff, deadline, memory, affinity, _ = args
        return InvocationResult(
            tuple(argv), cwd, stdout, stderr, started, cutoff, deadline, time.monotonic(),
            "error", None, None, False, False, (str(exc),), None, None, None, memory, affinity,
        )
    fields["argv"] = tuple(fields["argv"])
    fields["errors"] = tuple(fields["errors"])
    fields["finished_at"] = time.monotonic()
    return InvocationResult(**fields)


def run_invocation(
    argv: Sequence[str],
    *,
    cwd: str | os.PathLike[str],
    stdout_path: str | os.PathLike[str],
    stderr_path: str | os.PathLike[str],
    wall_seconds: float,
    cleanup_reserve_seconds: float | None = None,
    job_memory_limit_bytes: int | None = None,
    job_affinity_mask: int | None = None,
    sample_working_set: bool = False,
) -> InvocationResult:
    """Run one native executable. Resolve argv[0] against cwd and file paths against the caller's cwd.

    The executable receives Windows CRT-style arguments, inherited environment,
    NUL stdin and two separate local output files. Existing output is truncated
    once both files are open. Callers own the paths for the duration of the run.

    The monotonic budget starts at entry. The execution cutoff leaves a cleanup
    reserve (by default 25% of the budget, capped at 250 ms). The root must be
    observed exiting by that cutoff to supply a return code, including nonzero
    exits. On root exit any remaining job members are terminated before return.
    The result measures through handle close and reports whether job accounting
    reached zero active members and the root process handle was signaled.

    Windows scheduling and synchronous file/kernel calls can overrun the wall
    deadline. Late observations and handle closure count against the budget.
    An unconfirmed drain remains a failure even when kill-on-close is armed.
    Incompatible enclosing jobs can reject launch. Containment covers ordinary
    job descendants, excluding work started by external brokers/services. This
    is a local harness for trusted executables. With job_memory_limit_bytes it
    limits aggregate committed virtual memory. The reported peak is the native
    Job Object high-water counter. It can include denied allocation requests.
    An explicit job affinity mask restricts the job to the given logical CPUs
    within one Windows processor group. Enclosing jobs can restrict it further.
    CPU time and the peak counter are queried after the cleanup attempt.
    The optional working-set sampler polls the live tree about every 100 ms.
    Its sampled maximum may miss short-lived peaks and sum shared pages more
    than once. The hard memory cap and accounting still use job commit.
    Concurrent launchers in the same host process must avoid unrestricted
    handle inheritance while the runner prepares its standard streams.

    POSIX uses a fresh process group. Linux reaps ordinary descendants via a
    dedicated subreaper. RLIMIT_AS applies per process, peak memory is a
    wait4 RSS high-water observation augmented by optional group sampling,
    and process counts include only members reaped by the runner. Affinity
    is best effort within the CPUs available to the caller. Invoked commands
    are trusted to keep their descendants in the group.
    """
    started_at = time.monotonic()
    if os.name not in ("nt", "posix"):
        raise NotImplementedError("The measured runner requires Windows or POSIX")
    if not math.isfinite(wall_seconds) or wall_seconds <= 0:
        raise ValueError("wall_seconds must be finite and positive")
    if cleanup_reserve_seconds is None:
        cleanup_reserve_seconds = min(wall_seconds / 4, 0.25)
    if not 0 < cleanup_reserve_seconds < wall_seconds:
        raise ValueError("cleanup_reserve_seconds must be positive and less than wall_seconds")
    if job_memory_limit_bytes is not None and (
        type(job_memory_limit_bytes) is not int or not 0 < job_memory_limit_bytes <= C.c_size_t(-1).value
    ):
        raise ValueError("job_memory_limit_bytes must be a positive SIZE_T")
    if job_affinity_mask is not None and (
        type(job_affinity_mask) is not int or job_affinity_mask <= 0
        or (os.name == "nt" and job_affinity_mask > C.c_size_t(-1).value)
    ):
        raise ValueError("job_affinity_mask must be a positive integer within the platform limit")
    deadline = started_at + wall_seconds
    cutoff = deadline - cleanup_reserve_seconds
    if isinstance(argv, (str, bytes)):
        raise ValueError("argv must be a sequence of arguments")
    argv = tuple(argv)
    if not argv or any(not isinstance(arg, str) or "\0" in arg for arg in argv):
        raise ValueError("argv must contain strings without NUL characters")
    if not argv[0] or (os.name == "nt" and argv[0].lower().endswith((".bat", ".cmd"))):
        raise ValueError("argv[0] must specify a native executable")
    cwd, stdout_path, stderr_path = (os.path.abspath(path) for path in (cwd, stdout_path, stderr_path))
    if any("\0" in path for path in (cwd, stdout_path, stderr_path)):
        raise ValueError("paths must not contain NUL characters")

    if os.name == "posix":
        return _posix_invocation(argv, cwd, stdout_path, stderr_path, started_at, cutoff, deadline,
                                 job_memory_limit_bytes, job_affinity_mask, sample_working_set)

    process = _ProcessInformation()
    job = None
    errors = []
    status: Literal["exited", "timed_out", "error"] = "error"
    returncode = None
    termination_requested = False
    cleanup_confirmed = True
    cpu_seconds = peak_memory = total_processes = None
    sampler = _WorkingSetSampler() if sample_working_set else None
    try:
        with ExitStack() as owner:
            try:
                _require_execution_time(cutoff)
                api = _kernel32()
                job = _checked(api.CreateJobObjectW, None, None)
                owner.callback(_checked, api.CloseHandle, job)
                limits = _ExtendedLimitInformation()
                limits.BasicLimitInformation.LimitFlags = _JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE
                if job_memory_limit_bytes is not None:
                    limits.BasicLimitInformation.LimitFlags |= _JOB_OBJECT_LIMIT_JOB_MEMORY
                    limits.JobMemoryLimit = job_memory_limit_bytes
                if job_affinity_mask is not None:
                    limits.BasicLimitInformation.LimitFlags |= _JOB_OBJECT_LIMIT_AFFINITY
                    limits.BasicLimitInformation.Affinity = job_affinity_mask
                _checked(api.SetInformationJobObject, job, _JOB_OBJECT_EXTENDED_LIMIT_INFORMATION,
                         C.byref(limits), C.sizeof(limits))
                _require_execution_time(cutoff)
                _create_suspended(api, job, process, owner, argv, cwd, stdout_path, stderr_path, cutoff)
                # CreateProcessW and closing the launch streams used the same budget.
                _require_execution_time(cutoff)
                previous_count = api.ResumeThread(process.hThread)
                if previous_count == _DWORD_FAILURE:
                    raise _win_error("ResumeThread")
                if previous_count != 1:
                    raise OSError(f"Unexpected root thread suspend count: {previous_count}")
                sample = None if sampler is None else lambda: sampler.sample(api, job)
                returncode = _observe_exit(api, process.hProcess, cutoff, sample)
                status = "exited"
            except _ExecutionCutoff:
                status = "timed_out"
            except OSError as exc:
                errors.append(str(exc))
            finally:
                if job:
                    termination_requested, cleanup_confirmed = _cleanup_job(
                        api, job, process.hProcess, deadline, errors
                    )
                    try:
                        accounting = _job_accounting(api, job)
                        cpu_seconds = (accounting.TotalUserTime + accounting.TotalKernelTime) / 10_000_000
                        total_processes = accounting.TotalProcesses
                        peak_memory = _job_peak_memory(api, job)
                    except OSError as exc:
                        errors.append(str(exc))
    except OSError as exc:
        errors.append(str(exc))

    return InvocationResult(
        argv, cwd, stdout_path, stderr_path, started_at, cutoff, deadline,
        time.monotonic(), status, process.dwProcessId or None, returncode,
        termination_requested, cleanup_confirmed, tuple(errors),
        cpu_seconds, peak_memory, total_processes, job_memory_limit_bytes, job_affinity_mask,
        None if sampler is None else sampler.peak, 0 if sampler is None else sampler.samples,
        0 if sampler is None else sampler.errors,
    )


if __name__ == "__main__":
    import json
    import signal
    import sys

    def _cancel_posix(signum, frame):
        global _posix_cancelled
        _posix_cancelled = True

    signal.signal(signal.SIGTERM, _cancel_posix)
    if sys.platform.startswith("linux"):
        # PR_SET_CHILD_SUBREAPER
        if C.CDLL(None, use_errno=True).prctl(36, 1, 0, 0, 0) != 0:
            raise OSError(C.get_errno(), "cannot become process-group subreaper")
    print(json.dumps(asdict(_run_invocation_posix(*json.load(sys.stdin)))))
