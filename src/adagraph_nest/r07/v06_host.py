"""Windows CPU topology and capacity observations for benchmark admission."""

import ctypes as C
from ctypes import wintypes as W
from dataclasses import asdict, dataclass
import os
import platform
import struct


@dataclass(frozen=True, slots=True)
class Core:
    efficiency_class: int
    group: int
    mask: int

    @property
    def one_thread(self) -> int:
        return self.mask & -self.mask


class _MemoryStatus(C.Structure):
    _fields_ = [("length", W.DWORD), ("load", W.DWORD)] + [
        (name, C.c_ulonglong) for name in ("physical", "available", "commit", "commit_available",
                                          "virtual", "virtual_available", "extended_virtual")
    ]


def _windows():
    if os.name != "nt":
        raise ValueError("Windows resource observation is required")
    return C.WinDLL("kernel32", use_last_error=True)


def memory_status() -> dict:
    api = _windows().GlobalMemoryStatusEx
    api.argtypes = (C.POINTER(_MemoryStatus),)
    api.restype = W.BOOL
    status = _MemoryStatus()
    status.length = C.sizeof(status)
    if not api(C.byref(status)):
        raise C.WinError(C.get_last_error())
    return {"physical_bytes": status.physical, "available_bytes": status.available,
            "commit_available_bytes": status.commit_available, "load_percent": status.load}


def cpu_times() -> tuple[int, int]:
    api = _windows().GetSystemTimes
    api.argtypes = (C.POINTER(W.FILETIME),) * 3
    api.restype = W.BOOL
    idle, kernel, user = W.FILETIME(), W.FILETIME(), W.FILETIME()
    if not api(C.byref(idle), C.byref(kernel), C.byref(user)):
        raise C.WinError(C.get_last_error())
    elapsed = [(part.dwHighDateTime << 32) + part.dwLowDateTime for part in (idle, kernel, user)]
    return elapsed[0], elapsed[1] + elapsed[2]


def _parse_core_records(raw: bytes, pointer_size: int) -> tuple[Core, ...]:
    mask_format = "<Q" if pointer_size == 8 else "<I"
    records = []
    offset = 0
    while offset < len(raw):
        relation, size = struct.unpack_from("<II", raw, offset)
        if relation != 0 or size < 32 or offset + size > len(raw):
            raise ValueError("unexpected Windows processor core topology record")
        efficiency = raw[offset + 9]
        count, = struct.unpack_from("<H", raw, offset + 30)
        if not count or 32 + count * (pointer_size + 8) > size:
            raise ValueError("invalid Windows processor group affinity data")
        for n in range(count):
            group_offset = offset + 32 + n * (pointer_size + 8)
            mask, = struct.unpack_from(mask_format, raw, group_offset)
            group, = struct.unpack_from("<H", raw, group_offset + pointer_size)
            if mask:
                records.append(Core(efficiency, group, mask))
        offset += size
    return tuple(sorted(records, key=lambda entry: (entry.group, entry.mask)))


def topology() -> tuple[Core, ...]:
    kernel = _windows()
    query = kernel.GetLogicalProcessorInformationEx
    query.argtypes = (C.c_int, C.c_void_p, C.POINTER(W.DWORD))
    query.restype = W.BOOL
    required = W.DWORD()
    if query(0, None, C.byref(required)) or C.get_last_error() != 122:
        raise C.WinError(C.get_last_error())
    buffer = C.create_string_buffer(required.value)
    if not query(0, buffer, C.byref(required)):
        raise C.WinError(C.get_last_error())
    cores = _parse_core_records(buffer.raw[:required.value], C.sizeof(C.c_void_p))
    if not cores or any(core.group != 0 for core in cores):
        raise ValueError("the current Windows Job Object affinity contract requires one processor group")
    allowed = C.c_size_t()
    system = C.c_size_t()
    current = kernel.GetCurrentProcess
    current.argtypes, current.restype = (), W.HANDLE
    mask = kernel.GetProcessAffinityMask
    mask.argtypes = (W.HANDLE, C.POINTER(C.c_size_t), C.POINTER(C.c_size_t))
    mask.restype = W.BOOL
    if not mask(current(), C.byref(allowed), C.byref(system)):
        raise C.WinError(C.get_last_error())
    return tuple(Core(core.efficiency_class, core.group, core.mask & allowed.value)
                 for core in cores if core.mask & allowed.value)


def inventory() -> dict:
    cores = topology()
    return {"platform": platform.platform(), "logical_cpus": os.cpu_count(), "cores": [asdict(core) for core in cores],
            "memory": memory_status()}
