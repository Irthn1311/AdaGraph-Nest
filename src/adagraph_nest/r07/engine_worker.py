"""Private worker entry point. Emit one bounded proposal frame on stdout."""

import argparse
from dataclasses import asdict
from hashlib import sha256
import json
import os
from pathlib import Path
import sys
from time import monotonic

from .framing import read_bounded_file, write_proposal
from .phase_profile import PhaseProfile
from .problem import CONTRACT_VERSION, MAX_INPUT_BYTES, MAX_OUTPUT_BYTES, ContractError, Pose, parse, serialize
from .state import GeometryPolicy, snapshot

ENGINES = ("D0", "D1", "D2", "D3", "D4", "D5", "D6")


def _engine(name):
    if name in ("D0", "D1"):
        from . import construction as module
    elif name in ("D2", "D3"):
        from . import native_engines as module
    elif name == "D4":
        from . import repair as module
    elif name == "D5":
        from . import finite as module
    else:
        from . import continuous as module
    return getattr(module, f"run_{name.lower()}")


def _read_source(problem, path):
    if path is None:
        return (), None
    raw = read_bounded_file(path, MAX_OUTPUT_BYTES)
    data = json.loads(raw)
    if data["contract_version"] != CONTRACT_VERSION or data["problem_digest"] != problem.problem_digest:
        raise ContractError("source belongs to a different problem or contract")
    poses = tuple(Pose(**record) for record in data["poses"])
    policy = GeometryPolicy("sheet", (0, 0, problem.L, problem.W))
    return snapshot(problem, policy, poses, action_id="import", target_k=0).poses, sha256(raw).hexdigest()


def _position(pose):
    return pose.type_index, pose.anchor_x_mm, pose.anchor_y_mm, pose.theta_rad


def _bottleneck_probe(args, problem, source, digest):
    from collections import defaultdict

    from .finite import _Deadline
    from .repair import _generated_pool
    from .search_geometry import SearchGeometry
    from .v05_bottleneck import diagnose_fixed_source

    start = monotonic()
    cutoff = start + min(0.75, max(0.0, args.deadline - start) * 0.20)
    policy = GeometryPolicy("sheet", (0, 0, problem.L, problem.W))
    summary = None
    generated = 0
    try:
        groups = defaultdict(list)
        pool = _generated_pool(problem, policy, SearchGeometry(problem, policy), source,
                               args.target_k, cutoff, args.seed)
        generated = len(pool)
        for pose in pool:
            groups[pose.type_index].append(pose)
        cap = max(1, 64 // len(groups)) if groups else 1
        candidates = tuple(items[i * len(items) // min(cap, len(items))]
                           for items in groups.values() for i in range(min(cap, len(items))))
        diagnosis = diagnose_fixed_source(problem, policy, source=source, candidates=candidates,
                                          target_k=args.target_k, max_removed=2, deadline=cutoff,
                                          generation={"limits_hit": ["sampled_pool", "right_angle_grid"]})
        if diagnosis is not None:
            summary = diagnosis.summary()
            Path("bottleneck-full.json").write_text(json.dumps(diagnosis.as_dict()), encoding="utf-8")
    except (_Deadline, ContractError):
        pass
    receipt = {"action_id": args.action_id, "target_k": args.target_k,
               "problem_digest": problem.problem_digest, "source_sha256": digest, "summary": summary,
               "generated": generated, "seconds": monotonic() - start}
    Path("bottleneck-summary.json").write_text(json.dumps(receipt), encoding="utf-8")


def main() -> int:
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("problem", type=Path)
    cli.add_argument("--engine", choices=ENGINES, required=True)
    cli.add_argument("--target-k", type=int, required=True)
    cli.add_argument("--deadline", type=float, required=True)
    cli.add_argument("--action-id", type=int, required=True)
    cli.add_argument("--seed", type=int, required=True)
    cli.add_argument("--backend-path", type=Path)
    cli.add_argument("--native-profile", choices=("strict", "slack"), default="strict")
    cli.add_argument("--source-snapshot", type=Path)
    cli.add_argument("--phase-profile", action="store_true")
    cli.add_argument("--bottleneck-profile", action="store_true")
    cli.add_argument("--d6-variant", choices=("base", "ils", "grid", "opportunity", "guided", "restart", "combined"), default="base")
    cli.add_argument("--d2-verifier-fallback", action="store_true")
    cli.add_argument("--d3-retained-crop", action="store_true")
    cli.add_argument("--d5-graph", choices=("reference", "lazy", "spatial", "compact"), default="reference")
    cli.add_argument("--d5-search", choices=("ordered", "quorum", "compact"), default="ordered")
    args = cli.parse_args()
    # The engine lease represents one compute lane. Set library defaults
    # before importing NumPy/GEOS-dependent engines inside this child only.
    for variable in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS", "BLIS_NUM_THREADS"):
        os.environ[variable] = "1"
    profile = PhaseProfile(args.phase_profile)
    try:
        with profile.measure("problem_read_parse"):
            problem = parse(read_bounded_file(args.problem, MAX_INPUT_BYTES))
        with profile.measure("source_decode"):
            source, source_sha256 = _read_source(problem, args.source_snapshot)
        with profile.measure("engine_import"):
            run = _engine(args.engine)
        if monotonic() >= args.deadline:
            return 0
        settings = {}
        search_metrics = None
        build_metrics = None
        d6_metrics = None
        if args.engine in ("D2", "D3"):
            settings.update(sandbox=Path.cwd(), backend_path=args.backend_path, profile=args.native_profile)
            if args.engine == "D2" and args.d2_verifier_fallback:
                settings["allow_verifier_fallback"] = True
            if args.engine == "D3" and args.d3_retained_crop:
                settings["retained_y_only"] = True
        elif args.engine == "D6" and (args.d6_variant != "base" or profile.enabled):
            from .d6_ils import D6Profile

            d6_metrics = D6Profile() if profile.enabled else None
            settings.update(variant=args.d6_variant, profile=d6_metrics)
        elif args.engine == "D5" and (
            args.d5_search != "ordered" or args.d5_graph != "reference" or profile.enabled
        ):
            from .graph_profiles import GraphMetrics, GraphWorkspace

            search_metrics = GraphMetrics() if profile.enabled else None
            build_metrics = GraphMetrics() if profile.enabled else None
            workspace = None if args.d5_graph == "reference" else GraphWorkspace(args.d5_graph)
            settings.update(search_strategy=args.d5_search, metrics=search_metrics, workspace=workspace,
                            build_metrics=build_metrics)
        if args.bottleneck_profile and source:
            with profile.measure("bottleneck_probe"):
                _bottleneck_probe(args, problem, source, source_sha256)
        with profile.measure("engine_search"):
            poses = run(problem, target_k=args.target_k, deadline=args.deadline, seed=args.seed, source=source, **settings)
        if d6_metrics is not None:
            Path("d6-search-phases.json").write_text(json.dumps(d6_metrics.as_dict()), encoding="utf-8")
        if build_metrics is not None:
            Path("d5-build-phases.json").write_text(json.dumps(asdict(build_metrics)), encoding="utf-8")
        if search_metrics is not None:
            Path("d5-search-phases.json").write_text(json.dumps(asdict(search_metrics)), encoding="utf-8")
        if source_sha256 is not None:
            with profile.measure("retained_positions"):
                retained = {_position(p) for p in source} & {_position(p) for p in poses}
                Path("source-receipt.json").write_text(json.dumps({
                    "action_id": args.action_id, "source_snapshot_sha256": source_sha256,
                    "passed_pose_count": len(source), "retained_positions_in_proposal": len(retained),
                }), encoding="utf-8")
        if poses:
            with profile.measure("placement_serialize"):
                raw = serialize(problem, poses)
            with profile.measure("snapshot_encode_write"):
                provenance = {
                    "contract_version": CONTRACT_VERSION, "problem_digest": problem.problem_digest,
                    "engine": args.engine, "target_k": args.target_k, "poses": [asdict(pose) for pose in poses],
                }
                Path("proposal-snapshot.json").write_text(json.dumps(provenance, allow_nan=False), encoding="utf-8")
            with profile.measure("frame_write"):
                write_proposal(sys.stdout.buffer, args.action_id, problem.problem_digest, raw)
        return 0
    except (OSError, ValueError, KeyError, TypeError, AttributeError, ImportError) as exc:
        print(json.dumps({"worker_failure": str(exc)}), file=sys.stderr)
        return 2
    finally:
        profile.write(Path("worker-phases.json"))


if __name__ == "__main__":
    raise SystemExit(main())
