"""Probe the pinned native spyrrow wheel with synthetic inputs only.

Run this script in the reference Python (Shapely) and pass the separately
installed spyrrow interpreter as --backend-python. Each solver case runs in
its own process, including invalid seeds and the watchdog test.
"""

import argparse
from collections import Counter
from hashlib import sha256
from importlib import metadata
from itertools import combinations
import json
import math
from pathlib import Path
import subprocess
import sys
from threading import Thread
from time import sleep


TRIANGLE = [(7, 11), (11, 11), (7, 12)]
CONCAVE = [(0, 0), (5, 0), (5, 1), (1, 1), (1, 4), (0, 4)]
RECTANGLE = [(0, 0), (4, 0), (4, 2), (0, 2)]
CIRCLE_CENTER = (9, 13)
CIRCLE_RADIUS = 1
N_SIDES = 16
CIRCLE_PROXY = [
    (CIRCLE_CENTER[0] + CIRCLE_RADIUS * math.cos(math.tau * i / N_SIDES) / math.cos(math.pi / N_SIDES),
     CIRCLE_CENTER[1] + CIRCLE_RADIUS * math.sin(math.tau * i / N_SIDES) / math.cos(math.pi / N_SIDES))
    for i in range(N_SIDES)
]
EXACT_RECTANGLE = [(0, 0), (2999.5, 0), (2999.5, 1500), (0, 1500)]
NATIVE_EXTENSION_SHA256 = "6073b900ba17a4f5daeb6b3adf5998a62158750ef9533af99378f7c530c69229"
CASES = (
    "pose", "free_angle", "concave_proxy", "gap_zero", "gap_one",
    "exact_sheet", "slack_sheet", "warm_start", "progress", "watchdog",
)


def emit(record):
    print(json.dumps(record, allow_nan=False), flush=True)


def native_poses(solution):
    return [
        {"id": item.id, "translation": item.translation, "rotation": item.rotation,
         "reflected": item.reflected}
        for item in solution.placed_items
    ]


def worker(case):
    import spyrrow as s

    def config(gap=0, **options):
        return s.StripPackingConfig(
            min_items_separation=gap, num_workers=1, seed=42,
            poly_simpl_tolerance=None, **{"total_computation_time": 1,
                                          "max_evaluations": 100, **options},
        )

    def solve(instance, cfg):
        solution = instance.solve(cfg)
        return {
            "solution": json.loads(solution.to_json_str()),
            "native_poses": native_poses(solution),
            "native_width": solution.width,
            "sparrow": json.loads(instance.to_sparrow_json_str(cfg, solution)),
            "configured_workers": cfg.num_workers,
        }

    if case == "pose":
        p = s.StripPackingInstance(case, 10, [s.Item("triangle", TRIANGLE, 1, [30])])
        emit(solve(p, config(1)))
    elif case == "free_angle":
        p = s.StripPackingInstance(case, 10, [s.Item("triangle", TRIANGLE, 1, None)])
        emit(solve(p, config(1)))
    elif case == "concave_proxy":
        p = s.StripPackingInstance(case, 8, [
            s.Item("concave", CONCAVE, 1, None),
            s.Item("circle_proxy", CIRCLE_PROXY, 1, [27.5]),
        ])
        emit(solve(p, config(1)))
    elif case in ("gap_zero", "gap_one"):
        gap = int(case == "gap_one")
        p = s.StripPackingInstance(case, 2.0625 + 2 * gap, [
            s.Item("rectangle", RECTANGLE, 2, [0]),
        ])
        emit(solve(p, config(gap)))
    elif case in ("exact_sheet", "slack_sheet"):
        height = 1502 if case == "exact_sheet" else 1502.125
        p = s.StripPackingInstance(case, height, [
            s.Item("rectangle", EXACT_RECTANGLE, 2, [0]),
        ])
        emit(solve(p, config(1)))
    elif case == "warm_start":
        warm_start(s, config)
    else:
        progress(s, config, case)


def attempt(call):
    try:
        value = call()
    except Exception as exc:
        return {"status": "rejected", "type": type(exc).__name__, "message": str(exc)}
    if hasattr(value, "to_json_str"):
        return {"status": "accepted", "solution": json.loads(value.to_json_str())}
    return {"status": "accepted"}


def warm_start(s, config):
    short = s.StripPackingInstance("quota_1", 2.0625, [
        s.Item("rectangle", RECTANGLE, 1, [0]),
    ])
    full = s.StripPackingInstance("quota_2", 2.0625, [
        s.Item("rectangle", RECTANGLE, 2, [0]),
    ])
    tall = s.StripPackingInstance("quota_2_tall", 5, full.items)
    seed_short = short.solve(config())
    seed_full = full.solve(config())
    seed_tall = tall.solve(config())
    emit({
        "seed_full": json.loads(seed_full.to_json_str()),
        "seed_tall": json.loads(seed_tall.to_json_str()),
        "same_target": attempt(lambda: full.solve(config(), initial_solution=seed_full)),
        "partial_target": attempt(lambda: full.solve(config(), initial_solution=seed_short)),
        "changed_gap": attempt(lambda: tall.solve(config(1), initial_solution=seed_tall)),
        "solution_constructor": attempt(lambda: s.StripPackingSolution(
            seed_full.width, seed_full.placed_items, seed_full.density,
        )),
        "placed_item_constructor": attempt(lambda: s.PlacedItem("rectangle", (0, 0), 0, False)),
        "solution_public_members": [name for name in dir(s.StripPackingSolution)
                                    if not name.startswith("_")],
        "instance_public_members": [name for name in dir(s.StripPackingInstance)
                                    if not name.startswith("_")],
    })


def progress(s, config, case):
    p = s.StripPackingInstance(case, 19, [
        s.Item("concave", CONCAVE, 16, None),
        s.Item("triangle", TRIANGLE, 16, None),
    ])
    cfg = config(1, total_computation_time=2 if case == "progress" else 30,
                 max_evaluations=None, early_termination=False)
    queue = s.ProgressQueue(detailed=True, max_events=256)
    outcomes = []
    emit({"phase": "start", "configured_workers": cfg.num_workers})
    thread = Thread(target=lambda: outcomes.append(attempt(lambda: p.solve(cfg, queue))))
    thread.start()
    first_live = False
    while thread.is_alive():
        reports = queue.drain()
        if reports and thread.is_alive() and not first_live:
            kind, sol = reports[0]
            emit({"phase": "live", "report": kind.phase_name(),
                  "solution": json.loads(sol.to_json_str())})
            first_live = True
        sleep(0.005)
    thread.join()
    emit({"phase": "finished", "outcome": outcomes[0],
          "events": dict(Counter(type(event).__name__ for event in queue.drain_events())),
          "dropped_events": queue.dropped_events})


def transform(point, pose):
    x, y = point
    if pose["reflected"]:
        y = -y
    angle = math.radians(pose["rotation"])
    tx, ty = pose["translation"]
    return (tx + x * math.cos(angle) - y * math.sin(angle),
            ty + x * math.sin(angle) + y * math.cos(angle))


def measure(case, record):
    from shapely.geometry import Point, Polygon

    raw = record["sparrow"]
    poses = record["native_poses"]
    originals = {
        "triangle": TRIANGLE, "concave": CONCAVE, "circle_proxy": CIRCLE_PROXY,
        "rectangle": EXACT_RECTANGLE if case.endswith("_sheet") else RECTANGLE,
    }
    polygons = []
    for pose in poses:
        polygons.append(Polygon(transform(point, pose) for point in originals[pose["id"]]))
    if case == "concave_proxy":
        by_id = {pose["id"]: (pose, polygon) for pose, polygon in zip(poses, polygons, strict=True)}
        circle_pose, proxy = by_id["circle_proxy"]
        _, concave = by_id["concave"]
        center = Point(transform(CIRCLE_CENTER, circle_pose))
        record["circle_proxy"] = {
            "center": list(center.coords[0]),
            "center_inside_proxy": proxy.covers(center),
            "side_distance": proxy.boundary.distance(center),
            "true_radius": CIRCLE_RADIUS,
            "true_circle_to_concave_clearance": concave.distance(center) - CIRCLE_RADIUS,
        }

    left = min(poly.bounds[0] for poly in polygons)
    bottom = min(poly.bounds[1] for poly in polygons)
    right = max(poly.bounds[2] for poly in polygons)
    top = max(poly.bounds[3] for poly in polygons)
    gap = raw["min_item_separation"] or 0
    distances = [a.distance(b) for a, b in combinations(polygons, 2)]
    overlaps = [a.intersection(b).area for a, b in combinations(polygons, 2)]
    record["measurements"] = {
        "valid_original_polygons": all(poly.is_valid for poly in polygons),
        "unreflected": all(not pose["reflected"] for pose in poses),
        "counts": dict(Counter(pose["id"] for pose in poses)),
        "world_bounds": [left, bottom, right, top],
        "wall_clearances_left_right_bottom_top": [
            left, record["native_width"] - right, bottom, raw["strip_height"] - top,
        ],
        "pair_distances": distances,
        "pair_intersection_areas": overlaps,
        "true_spans": [right - left, top - bottom],
        "strict_sheet_fit_after_rigid_translation": (
            right - left <= 6000 and top - bottom <= 1500
            and all(distance >= gap for distance in distances)
            and all(area == 0 for area in overlaps)
        ),
    }


def run(case, python):
    child = subprocess.Popen(
        [str(python), "-I", str(Path(__file__).resolve()), "--worker", case],
        stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, encoding="utf-8",
    )
    try:
        stdout, stderr = child.communicate(timeout=2 if case == "watchdog" else 10)
        killed = False
    except subprocess.TimeoutExpired:
        child.kill()
        stdout, stderr = child.communicate(timeout=5)
        killed = True
    return {"pid": child.pid, "returncode": child.returncode, "watchdog_killed": killed,
            "records": [json.loads(line) for line in stdout.splitlines()], "stderr": stderr}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--backend-python", type=Path)
    parser.add_argument("--output", type=Path)
    parser.add_argument("--worker", choices=CASES, help=argparse.SUPPRESS)
    args = parser.parse_args()
    if args.worker:
        worker(args.worker)
        return
    if not args.backend_python or not args.output:
        parser.error("--backend-python and --output are required")
    if sys.platform != "win32":
        parser.error("this probe targets native Windows")
    backend = args.backend_python.resolve()
    preflight = subprocess.check_output(
        [str(backend), "-I", "-c",
         "from importlib.metadata import distribution; import sys; "
         "dist = distribution('spyrrow'); "
         "assert sys.platform == 'win32' and dist.version == '0.10.0'; "
         "print(sys.version); print(dist.locate_file('spyrrow/spyrrow.cp313-win_amd64.pyd'))"],
        text=True, timeout=10,
    ).splitlines()
    extension_hash = sha256(Path(preflight[1]).read_bytes()).hexdigest()
    if extension_hash != NATIVE_EXTENSION_SHA256:
        parser.error("the installed extension differs from the verified PyPI wheel")
    result = {
        "backend_python": str(backend),
        "backend_version": preflight[0],
        "backend_extension_path": preflight[1],
        "backend_extension_sha256": extension_hash,
        "reference_python": sys.executable,
        "shapely": metadata.version("shapely"),
        "cases": {},
    }
    for case in CASES:
        observation = run(case, backend)
        for record in observation["records"]:
            if "sparrow" in record:
                measure(case, record)
        result["cases"][case] = observation
        print(f"{case}: exit={observation['returncode']} reports={len(observation['records'])}")
    args.output.write_text(json.dumps(result, indent=2, allow_nan=False) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
