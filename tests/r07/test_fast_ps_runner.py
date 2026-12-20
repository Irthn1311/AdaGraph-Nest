"""Unit tests for the standalone fast_ps_runner module."""

from pathlib import Path
import pytest

from adagraph_nest.r07 import fast_ps_runner as runner


def test_build_ps_command_modes():
    ps = Path("packingsolver_irregular.exe")
    inst = Path("inst.json")
    cert = Path("cert.json")

    cmd_direct = runner.build_ps_command(ps, inst, cert, time_limit=5.5, seed=7, engine_mode="direct")
    assert "--use-local-search-direct-trigonometry" in cmd_direct
    assert "--time-limit" in cmd_direct and "5.500" in cmd_direct

    cmd_mult = runner.build_ps_command(ps, inst, cert, time_limit=5.0, seed=7, engine_mode="direct-mult")
    assert "--local-search-weighting-scheme" in cmd_mult
    assert "multiplicative" in cmd_mult

    cmd_add = runner.build_ps_command(ps, inst, cert, time_limit=5.0, seed=7, engine_mode="direct-add")
    assert "additive" in cmd_add

    cmd_per = runner.build_ps_command(ps, inst, cert, time_limit=5.0, seed=7, engine_mode="direct-periodic")
    assert "--use-tree-search-periodic-packing" in cmd_per

    cmd_auto = runner.build_ps_command(ps, inst, cert, time_limit=5.0, seed=7, engine_mode="auto")
    assert "--use-local-search-direct-trigonometry" not in cmd_auto


def test_build_ps_command_rejects_unknown_mode():
    with pytest.raises(ValueError, match="unknown engine_mode"):
        runner.build_ps_command(
            Path("ps.exe"), Path("i.json"), Path("c.json"),
            time_limit=1.0, seed=0, engine_mode="nope",
        )


def test_solve_case_validates_args(tmp_path):
    dummy = tmp_path / "dummy.json"
    dummy.write_text("{}", encoding="utf-8")
    with pytest.raises(ValueError, match="unknown rotation"):
        runner.solve_case(dummy, ps_exe=Path("ps.exe"), rotation="bad")
    with pytest.raises(ValueError, match="unknown growth"):
        runner.solve_case(dummy, ps_exe=Path("ps.exe"), growth="bad")
    with pytest.raises(ValueError, match="positive"):
        runner.solve_case(dummy, ps_exe=Path("ps.exe"), seconds=0)


def test_solve_portfolio_picks_higher_n_then_lower_wa(monkeypatch, tmp_path):
    dummy = tmp_path / "dummy.json"
    dummy.write_text("{}", encoding="utf-8")

    def fake_solve_case(path, *, rotation, seed, **kwargs):
        if rotation == "cardinal":
            return runner.RunResult(11, 2.35, b"card", 6, "hybrid", 10.0, "a")
        return runner.RunResult(12, 1.74, b"cont", 6, "hybrid", 10.0, "b")

    monkeypatch.setattr(runner, "solve_case", fake_solve_case)
    best = runner.solve_portfolio(dummy, ps_exe=Path("ps.exe"), seconds=30.0, seed=7)
    assert best.n == 12
    assert best.raw == b"cont"
