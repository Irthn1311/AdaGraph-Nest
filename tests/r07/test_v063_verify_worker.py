import ctypes
from hashlib import sha256
import json
import os
from pathlib import Path
import sys
from types import SimpleNamespace

import pytest

from adagraph_nest.r07 import runner, verifier, v063_verify_worker
from adagraph_nest.r07.isolated_verify import _read_token
from adagraph_nest.r07.problem import parse
from adagraph_nest.r07.v05_external import _isolated_python

_INPUT = b'{"L":6000,"W":1500,"pieces":[{"id":"d","radius":1,"quantity":2}]}'
_CANDIDATE = (b'{"placements":[{"piece_id":"d","set_id":-3,"center":[10,10]},'
              b'{"piece_id":"d","set_id":-3,"center":[12.2,12.2]}]} \n')
_OVERLAP = _CANDIDATE.replace(b"12.2", b"12")


@pytest.fixture
def paths(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    problem = tmp_path / "problem.json"
    candidate = tmp_path / "candidate.json"
    problem.write_bytes(_INPUT)
    candidate.write_bytes(_CANDIDATE)
    return str(problem), str(candidate)


def _assert_token(tmp_path, out, candidate=_CANDIDATE):
    token = tmp_path / "token.json"
    token.write_bytes(out.encode("utf-8"))
    result = _read_token(token)
    assert result == verifier.verify_bytes(parse(_INPUT), candidate)
    assert result.byte_sha256 == sha256(candidate).hexdigest()
    return result


def _options(library, digest, variant="hybrid"):
    return ["--variant", variant, "--native-library", str(library), "--native-library-sha256", digest]


def test_reference_worker_matches_frozen_token_without_native_or_profile(paths, tmp_path, capsys, monkeypatch):
    monkeypatch.setattr(v063_verify_worker, "_load_filter", lambda *_: pytest.fail("called native loader"))
    assert v063_verify_worker.main(list(paths)) == 0
    captured = capsys.readouterr()
    assert _assert_token(tmp_path, captured.out).n == 1
    assert captured.err == ""
    assert not list(tmp_path.glob("verifier-*.json"))


def test_hybrid_fit_receipt_without_timing(paths, tmp_path, capsys):
    assert v063_verify_worker.main([*paths, "--variant", "hybrid-fit"]) == 0
    assert _assert_token(tmp_path, capsys.readouterr().out).n == 1
    receipt = json.loads((tmp_path / "verifier-native.json").read_bytes())
    assert receipt == {
        "requested_variant": "hybrid-fit", "effective_variant": "reference",
        "library_sha256": None, "fallback_reason": "library path and SHA-256 pin are required for native execution",
    }
    assert not (tmp_path / "verifier-geometry.json").exists()
    assert not (tmp_path / "verifier-phases.json").exists()


def test_receipt_records_pinned_hybrid_without_timing(paths, tmp_path, capsys, monkeypatch):
    library = tmp_path / "fixture.dll"
    library.write_bytes(b"fixture")
    pin = sha256(library.read_bytes()).hexdigest()
    monkeypatch.setattr(ctypes, "CDLL", lambda _: SimpleNamespace(
        agn_v062_verifier_abi=lambda: 1, agn_v062_pair_clear=lambda *_: 0,
    ))
    assert v063_verify_worker.main([*paths, *_options(library, pin, "hybrid-fit")]) == 0
    captured = capsys.readouterr()
    assert _assert_token(tmp_path, captured.out).n == 1 and captured.err == ""
    assert json.loads((tmp_path / "verifier-native.json").read_bytes()) == {
        "requested_variant": "hybrid-fit", "effective_variant": "hybrid-fit",
        "library_sha256": pin, "fallback_reason": None,
    }


@pytest.mark.parametrize("fault", ["omitted", "relative", "missing", "digest", "bad_binary", "abi"])
def test_library_admission_bypasses_bad_or_unpinned_library(fault, paths, tmp_path, capsys, monkeypatch):
    library = tmp_path / "library.dll"
    raw = b"not a DLL"
    digest = sha256(raw).hexdigest().upper()
    if fault == "relative":
        library = Path("library.dll")
    if fault != "missing":
        library.write_bytes(raw)
    if fault == "digest":
        digest = "0" * 64
    if fault == "abi":
        monkeypatch.setattr(ctypes, "CDLL", lambda _: SimpleNamespace(agn_v062_verifier_abi=lambda: 2))
    options = ["--variant", "hybrid"] if fault == "omitted" else _options(library, digest)
    assert v063_verify_worker.main([*paths, *options, "--phase-profile"]) == 0
    captured = capsys.readouterr()
    assert _assert_token(tmp_path, captured.out).n == 1
    assert "fallback" in captured.err
    profile = json.loads((tmp_path / "verifier-native.json").read_bytes())
    assert profile["requested_variant"] == "hybrid" and profile["effective_variant"] == "reference"
    assert profile["fallback_reason"] and profile["pairs"] is None


@pytest.mark.parametrize("native_failure", [OSError, ctypes.ArgumentError, None])
def test_native_call_fault_discards_partial_hybrid_and_runs_oracle(native_failure, paths, tmp_path,
                                                                 capsys, monkeypatch):
    library = tmp_path / "fixture.dll"
    library.write_bytes(b"fixture")
    Path(paths[1]).write_bytes(_OVERLAP)
    calls = []

    def clear(*args):
        calls.append(args)
        if native_failure is not None:
            raise native_failure("injected FFI failure")
        return 7

    monkeypatch.setattr(ctypes, "CDLL", lambda _: SimpleNamespace(
        agn_v062_verifier_abi=lambda: 1, agn_v062_pair_clear=clear,
    ))
    assert v063_verify_worker.main([*paths, *_options(library, sha256(b"fixture").hexdigest())]) == 0
    captured = capsys.readouterr()
    assert len(calls) == 1
    assert "fallback" in captured.err
    assert _assert_token(tmp_path, captured.out, _OVERLAP).verdict == "INVALID"


@pytest.mark.parametrize("malformed", [b'\xff', b'{"placements":[],"placements":[]}', b'{"placements":[1]}'])
def test_malformed_candidate_yields_frozen_invalid_token(malformed, paths, tmp_path, capsys):
    Path(paths[1]).write_bytes(malformed)
    assert v063_verify_worker.main([*paths, "--variant", "hybrid"]) == 0
    assert _assert_token(tmp_path, capsys.readouterr().out, malformed).verdict == "INVALID"


@pytest.mark.parametrize("fault", ["invalid_problem", "oversize_candidate", "bad_limit"])
def test_file_contract_failures_emit_no_token(fault, paths, capsys):
    extra = []
    if fault == "invalid_problem":
        Path(paths[0]).write_bytes(b"{}")
    elif fault == "oversize_candidate":
        extra = ["--limit", str(len(_CANDIDATE) - 1)]
    else:
        extra = ["--limit", "0"]
    assert v063_verify_worker.main([*paths, *extra]) == 2
    assert capsys.readouterr().out == ""


@pytest.mark.skipif(os.name != "nt", reason="requires the Windows Job runner")
@pytest.mark.parametrize("variant", ["hybrid", "hybrid-fit"])
def test_real_child_and_kill_after_writing_token(paths, tmp_path, variant):
    library = os.environ.get("AGN_V062_TEST_LIBRARY")
    if library is None:
        pytest.skip("set AGN_V062_TEST_LIBRARY to the trusted A2 verifier build")
    library = Path(library).resolve(strict=True)
    pin = sha256(library.read_bytes()).hexdigest()
    argv = _isolated_python(Path(sys.executable), "v063_verify_worker", "main")
    argv += [*paths, *_options(library, pin, variant), "--phase-profile"]
    token, errors = tmp_path / "token.json", tmp_path / "verifier.stderr"
    job = dict(cwd=tmp_path, stdout_path=token, stderr_path=errors, job_memory_limit_bytes=768 << 20)
    ok = runner.run_invocation(argv, wall_seconds=4, **job)
    assert ok.status == "exited" and ok.returncode == 0 and ok.deadline_met and not ok.errors
    assert _read_token(token) == verifier.verify_bytes(parse(_INPUT), _CANDIDATE)
    profile = json.loads((tmp_path / "verifier-native.json").read_bytes())
    assert profile["effective_variant"] == variant and profile["pairs"]["certified"] == 1
    if variant == "hybrid-fit":
        assert profile["fit_walls"]["disk_wall_ns"] > 0

    # Job expiry must invalidate even a complete token that was flushed before
    # the process hung. The wrapping coordinator admits successful exits only.
    argv[3] = argv[3].replace("sys.exit(main())", "assert main() == 0; import time; time.sleep(60)")
    late = runner.run_invocation(argv, wall_seconds=2, **job)
    assert late.status == "timed_out" and late.returncode is None
    assert late.termination_requested and late.cleanup_confirmed and not late.errors
    assert late.deadline_met and _read_token(token).n == 1
