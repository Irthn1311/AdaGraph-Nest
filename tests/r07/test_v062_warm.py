import json
from types import SimpleNamespace
from time import monotonic

import pytest

import adagraph_nest.r07.v062_warm as warm
from adagraph_nest.r07.v062_warm_insert import fill_seed
from adagraph_nest.r07.problem import ContractError, Pose, parse, serialize
from adagraph_nest.r07.verifier import verify_bytes


RAW = b'{"L":6000,"W":1500,"pieces":[{"id":"p","quantity":2,"vertices":[[17,-23],[117,-23],[117,27],[17,27]]},{"id":"c","quantity":1,"radius":70}]}'


def source(problem):
    return serialize(problem, [
        Pose("p1", 0, 200, 240, 0, "fixture"), Pose("p2", 0, 2400, 300, 0, "fixture"),
        Pose("c1", 1, 1700, 720, 0, "fixture"),
    ])


def test_roundtrip_preserves_identity_frame_and_quantities():
    problem = parse(RAW)
    wire = source(problem)
    assert verify_bytes(problem, wire).verdict == "VALID"
    rows, error = warm._source_rows(problem, wire, 1)
    assert error == 0
    assert [row["id"] for row in rows] == [0, 0, 1]
    assert (rows[0]["x"], rows[0]["y"], rows[0]["center_x"]) == (183, 263, 250)
    assert "center_x" not in json.loads(warm._certificate(rows))["bins"][0]["items"][0]
    with pytest.raises(ContractError, match="incomplete target"):
        warm._source_rows(problem, wire, 2)


def test_anytime_warm_starts_cold_and_keeps_exact_verified_source(tmp_path):
    launched = []

    def run_action(**action):
        launched.append(action)
        target = action["target_k"]
        unclean = len(launched) > 1
        return warm.WarmActionResult(b"held" if unclean else b"verified", target, monotonic(), "verified_target",
                                     tmp_path / "receipt.json", None, not unclean)

    now = monotonic()
    end = now + 20
    solver = SimpleNamespace(upper=3, run_action=run_action)
    output, kits, cleanup = warm.scan(solver, seed=13, deadline=end, started=now, variant="full",
                                      slices=1, persistent=False)
    assert (output, kits, cleanup) == (b"verified", 2, False)
    assert [(action["variant"], action["source"], action["target_k"]) for action in launched] == [
        ("cold", None, 2), ("full", b"verified", 3),
    ]


@pytest.mark.parametrize("variant", ("random-insert", "geometry-insert"))
def test_warm_insertion_preserves_seed_and_matches_quota_and_allowed_angles(variant):
    problem = parse(RAW)
    rows, _ = warm._source_rows(problem, source(problem), 1)
    seeded = fill_seed(problem, rows, target_k=2, variant=variant, seed=31, deadline=monotonic() + 2,
                       gap=1, wall=0)
    assert seeded[:len(rows)] == rows and len(seeded) == 2 * len(rows)
    assert [entry["id"] for entry in seeded[len(rows):]] == [0, 0, 1]
    assert all(entry["angle"] == 0 and not entry["mirror"] for entry in seeded)
    if variant == "geometry-insert":
        raw = serialize(problem, warm.complete_candidate(problem, 2, warm._certificate(seeded)))
        assert verify_bytes(problem, raw).n == 2


def test_template_and_quota_condition_are_independent_of_variant():
    problem = parse(RAW)
    rows, _ = warm._source_rows(problem, source(problem), 1)
    template = json.loads(warm._template(problem, rows, 1, 0))
    assert template["item_types"][0]["allowed_rotations"] == [{"start": 0, "end": 0, "mirror": False}]
    assert [item["copies"] for item in template["item_types"]] == [2, 1]
    assert not template["bin_types"][0].get("fixed_items")
    sizes = {variant: len(warm._initial_seed(rows, variant, 1, problem.W, problem.L))
             for variant in warm.CONDITIONED_VARIANTS}
    assert sizes == {"cold": 0, "full": 3, "selective": 2, "perturbed": 3, "destroy": 2}
    perturb = warm._initial_seed(rows, "perturbed", 11, problem.W, problem.L)
    assert perturb == warm._initial_seed(rows, "perturbed", 11, problem.W, problem.L)
    assert warm._retained(rows, perturb) == 0
    assert warm._retained(rows, list(reversed(rows))) == 3
    assert warm._retained([rows[0], rows[0]], rows) == 1


def test_pair_allowance_uses_pinned_n_times_n_plus_one_over_two():
    assert warm.pair_allowance(100) == 48 * 5050
    with pytest.raises(ContractError):
        warm.pair_allowance(4001)


def setup_solver(tmp_path, **kwargs):
    (tmp_path / "input").write_bytes(RAW)
    (tmp_path / "native.exe").write_bytes(b"test-binary")
    return warm.WarmPackingSolver(
        tmp_path / "input", backend_path=tmp_path / "native.exe",
        backend_sha256=warm.sha256(b"test-binary").hexdigest(), work_dir=tmp_path / "work",
        job_affinity_mask=0x3000, **kwargs,
    )


def test_guard_precedes_verifier_and_native(tmp_path, monkeypatch):
    solver = setup_solver(tmp_path, memory_limit_bytes=512)
    monkeypatch.setattr(solver, "_invoke", lambda *_: pytest.fail("unexpected child"))
    result = solver.run_action(target_k=2, seed=1, deadline=monotonic() + 5,
                               variant="full", source=source(solver.problem))
    assert (result.outcome, result.output, result.cleanup_confirmed) == ("pair_memory_guard", None, True)


def test_bad_source_prevents_native_dispatch(tmp_path, monkeypatch):
    solver = setup_solver(tmp_path)
    monkeypatch.setattr(solver, "_verify", lambda *_: SimpleNamespace(n=2))
    monkeypatch.setattr(solver, "_invoke", lambda *_: pytest.fail("unexpected native child"))
    result = solver.run_action(target_k=2, seed=1, deadline=monotonic() + 5,
                               variant="full", source=source(solver.problem))
    assert (result.outcome, result.output) == ("source_invalid", None)


def test_prepare_source_is_bound_to_the_exact_bytes(tmp_path, monkeypatch):
    solver = setup_solver(tmp_path)
    original = source(solver.problem)
    checks = []

    def verify(folder, name, raw, deadline, receipt, *, target=None):
        checks.append(raw)
        return SimpleNamespace(n=1) if raw == original else None

    monkeypatch.setattr(solver, "_verify", verify)
    monkeypatch.setattr(solver, "_invoke", lambda *_: pytest.fail("unexpected native launch"))
    prepared = solver.prepare_source(original, deadline=monotonic() + 2)
    exact = solver.run_action(target_k=2, seed=1, deadline=monotonic() + 0.1,
                              variant="full", source=original)
    assert exact.outcome == "insufficient_native_time"
    record = json.loads(exact.receipt_path.read_bytes())
    assert record["prepared_source_receipt_sha256"] == warm.sha256(prepared.read_bytes()).hexdigest()
    amended = solver.run_action(target_k=2, seed=1, deadline=monotonic() + 2,
                                variant="full", source=original + b" ")
    assert amended.outcome == "source_invalid"
    assert checks == [original, original + b" "]


@pytest.mark.parametrize("accept", [False, True])
def test_output_is_exact_bytes_seen_by_verifier(tmp_path, monkeypatch, accept):
    solver = setup_solver(tmp_path)
    original = source(solver.problem)
    seen = {}

    def verify(folder, name, raw, deadline, receipt, *, target=None):
        seen[name] = raw
        if name == "source":
            return SimpleNamespace(n=1)
        assert target == 2
        token = verify_bytes(solver.problem, raw)
        assert token.verdict == "VALID" and token.n == 2
        return token if accept else None

    def native(argv, folder, name, deadline, receipt):
        request = json.loads((folder / "request.json").read_bytes())
        assert request["import"] and request["quantities"] == [2, 1]
        seed = json.loads((folder / "seed.json").read_bytes())["bins"][0]["items"]
        (folder / "initial.json").write_bytes(warm._certificate(seed))
        final = seed + [dict(row, y=row["y"] + 500) for row in seed]
        (folder / "certificate.json").write_bytes(warm._certificate(final))
        (folder / "native.stdout").write_bytes(warm._json_bytes({
            "submitted_seed_poses": 3, "pieces": 6, "candidate": True,
        }))
        receipt["native_invocation"] = {"started_at": monotonic()}
        return SimpleNamespace(status="exited", returncode=0, deadline_met=True, cleanup_confirmed=True, errors=[])

    monkeypatch.setattr(solver, "_verify", verify)
    monkeypatch.setattr(solver, "_invoke", native)
    action = solver.run_action(target_k=2, seed=1, deadline=monotonic() + 5, variant="full", source=original)
    assert seen["source"] == original
    assert action.output == (seen["candidate"] if accept else None)
    receipt = json.loads(action.receipt_path.read_bytes())
    assert receipt["submitted_poses_retained"] == 3
    assert receipt["output_sha256"] == (warm.sha256(seen["candidate"]).hexdigest() if accept else None)
    assert action.outcome == ("verified_target" if accept else "candidate_rejected")
