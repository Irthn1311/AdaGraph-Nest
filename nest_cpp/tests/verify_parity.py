"""End-to-end test & verifier parity suite for NestCore C++ (nest_solver.exe).

Cross-checks every solver output against AdaGraph-Nest's independent exact
Fraction reference verifier (adagraph_nest.r07.verifier.verify_bytes), plus
negative parity tests for nest_solver --verify.
"""

import json
import math
from pathlib import Path
import subprocess
import sys
import tempfile
from time import perf_counter

ROOT = Path(__file__).resolve().parents[1]
EXE = ROOT / ("nest_solver.exe" if sys.platform == "win32" else "nest_solver")
ADAGRAPH_REPO = ROOT.parent if (ROOT.parent / "src" / "adagraph_nest").is_dir() else (ROOT.parent / "AdaGraph-Nest")
ADAGRAPH_SRC = ADAGRAPH_REPO / "src"
sys.path.insert(0, str(ADAGRAPH_SRC))

from adagraph_nest.r07.problem import parse as parse_ref
from adagraph_nest.r07.verifier import verify_bytes as verify_ref


def make_star_polygon(n_spikes: int, r_outer: float, r_inner: float) -> list[list[float]]:
    pts = []
    total = n_spikes * 2
    for i in range(total):
        ang = 2.0 * math.pi * i / total
        r = r_outer if i % 2 == 0 else r_inner
        pts.append([round(r * math.cos(ang), 4), round(r * math.sin(ang), 4)])
    return pts


def make_rotated_rect(w: float, h: float, deg: float) -> list[list[float]]:
    rad = math.radians(deg)
    c, s = math.cos(rad), math.sin(rad)
    base = [(0.0, 0.0), (w, 0.0), (w, h), (0.0, h)]
    return [[round(c * x - s * y, 4), round(s * x + c * y, 4)] for x, y in base]


def build_test_cases() -> dict[str, dict]:
    return {
        # 1. Official example from IT Hackathon 2026 docx (scaled up so U is realistic)
        "01_mixed_rect_circle": {
            "L": 6000,
            "W": 1500,
            "pieces": [
                {"id": "R1", "quantity": 2, "vertices": [[0, 0], [600, 0], [600, 400], [0, 400]]},
                {"id": "C1", "quantity": 2, "radius": 220},
            ],
        },
        # 2. Concave L-shape + circle + triangle (tests concave nesting & motif)
        "02_concave_L_and_disk": {
            "L": 6000,
            "W": 1500,
            "pieces": [
                {
                    "id": "L_panel",
                    "quantity": 2,
                    "vertices": [[0, 0], [700, 0], [700, 220], [220, 220], [220, 620], [0, 620]],
                },
                {
                    "id": "Tri",
                    "quantity": 2,
                    "vertices": [[0, 0], [420, 0], [180, 320]],
                },
                {"id": "Disk", "quantity": 1, "radius": 180},
            ],
        },
        # 3. Slanted 37-degree long bar (cardinal 0/90/180/270 cannot fit vertically; OBB angle needed!)
        "03_slanted_non_cardinal": {
            "L": 6000,
            "W": 1500,
            "pieces": [
                {"id": "Bar37", "quantity": 2, "vertices": make_rotated_rect(1450, 280, 37.0)},
                {"id": "Plug", "quantity": 1, "radius": 160},
            ],
        },
        # 4. High-vertex (120 vertices) concave gear/star + circle (tests speed & exactness)
        "04_high_vertex_120": {
            "L": 6000,
            "W": 1500,
            "pieces": [
                {"id": "Star120", "quantity": 2, "vertices": make_star_polygon(60, 420.0, 290.0)},
                {"id": "CoreDisk", "quantity": 1, "radius": 190},
            ],
        },
        # 5. Garment-like trouser/sleeve kit (6 types, 10 pieces/kit, irregular concave)
        "05_garment_like_kit": {
            "L": 6000,
            "W": 1500,
            "pieces": [
                {
                    "id": "FrontLegL",
                    "quantity": 1,
                    "vertices": [[0, 0], [1050, 20], [1080, 260], [620, 310], [260, 350], [0, 290]],
                },
                {
                    "id": "BackLegL",
                    "quantity": 1,
                    "vertices": [[0, 0], [1080, 10], [1120, 300], [680, 340], [300, 420], [40, 380], [0, 240]],
                },
                {
                    "id": "Waistband",
                    "quantity": 2,
                    "vertices": [[0, 0], [820, 0], [820, 95], [0, 95]],
                },
                {
                    "id": "Pocket",
                    "quantity": 2,
                    "vertices": [[0, 0], [240, 0], [270, 180], [135, 290], [0, 210]],
                },
                {
                    "id": "CollarCurve",
                    "quantity": 2,
                    "vertices": [[0, 0], [380, 0], [410, 110], [210, 70], [20, 115]],
                },
                {"id": "Button", "quantity": 2, "radius": 65},
            ],
        },
    }


def run_negative_verifier_parity(tmp: Path) -> None:
    prob_dict = {
        "L": 6000,
        "W": 1500,
        "pieces": [
            {"id": "C1", "quantity": 2, "radius": 100},
        ],
    }
    in_path = tmp / "neg_in.json"
    in_path.write_text(json.dumps(prob_dict), encoding="utf-8")
    ref_prob = parse_ref(in_path.read_bytes())

    neg_outputs = {
        "gap_0.99mm_invalid": {
            "placements": [
                {"set_id": 1, "piece_id": "C1", "center": [200.0, 200.0]},
                {"set_id": 1, "piece_id": "C1", "center": [400.99, 200.0]},
            ]
        },
        "gap_1.005mm_valid": {
            "placements": [
                {"set_id": 1, "piece_id": "C1", "center": [200.0, 200.0]},
                {"set_id": 1, "piece_id": "C1", "center": [401.005, 200.0]},
            ]
        },
        "wall_outside_invalid": {
            "placements": [
                {"set_id": 1, "piece_id": "C1", "center": [99.9, 200.0]},
                {"set_id": 1, "piece_id": "C1", "center": [400.0, 200.0]},
            ]
        },
        "incomplete_kit_invalid": {
            "placements": [
                {"set_id": 1, "piece_id": "C1", "center": [200.0, 200.0]},
            ]
        },
    }

    print("\n=== Negative & Boundary Verifier Parity ===")
    for name, out_obj in neg_outputs.items():
        out_path = tmp / f"{name}.json"
        raw = json.dumps(out_obj).encode("utf-8")
        out_path.write_bytes(raw)

        ref_res = verify_ref(ref_prob, raw)
        proc = subprocess.run([str(EXE), "--verify", str(in_path), str(out_path)],
                              capture_output=True, text=True)
        cpp_res = json.loads(proc.stdout)
        ref_ok = (ref_res.verdict == "VALID")
        cpp_ok = bool(cpp_res["valid"])
        assert ref_ok == cpp_ok, f"Parity mismatch on {name}: ref={ref_res.verdict} cpp={cpp_res}"
        print(f"  [PASS] {name:24s} | ref={ref_res.verdict:7s} | cpp_valid={str(cpp_ok):5s} ({cpp_res['elapsed_ms']:.2f} ms)")


def main() -> int:
    assert EXE.is_file(), f"Missing executable {EXE}"
    cases = build_test_cases()
    svg_dir = ROOT / "previews"
    svg_dir.mkdir(exist_ok=True)

    print("=== End-to-End Solver + Exact Reference Verifier Parity (time=5s per case) ===")
    with tempfile.TemporaryDirectory() as td:
        tmp = Path(td)
        for name, prob_dict in cases.items():
            in_path = tmp / f"{name}.json"
            out_path = tmp / f"{name}_out.json"
            svg_path = svg_dir / f"{name}.svg"
            raw_in = json.dumps(prob_dict).encode("utf-8")
            in_path.write_bytes(raw_in)

            t0 = perf_counter()
            proc = subprocess.run(
                [str(EXE), str(in_path), "--time", "5.0", "--seed", "42",
                 "--out", str(out_path), "--svg", str(svg_path)],
                capture_output=True, text=True,
            )
            dt = perf_counter() - t0
            assert proc.returncode == 0, f"Solver failed on {name}: {proc.stderr}"

            raw_out = out_path.read_bytes()
            ref_prob = parse_ref(raw_in)
            t_v0 = perf_counter()
            ref_res = verify_ref(ref_prob, raw_out)
            t_ref_ms = (perf_counter() - t_v0) * 1000.0

            v_proc = subprocess.run([str(EXE), "--verify", str(in_path), str(out_path)],
                                    capture_output=True, text=True)
            cpp_res = json.loads(v_proc.stdout)

            assert ref_res.verdict == "VALID", f"Reference verifier REJECTED {name}: {ref_res.diagnostic}"
            assert cpp_res["valid"] is True and cpp_res["n"] == ref_res.n, (
                f"C++ verifier mismatch on {name}: {cpp_res} vs {ref_res}"
            )
            wa_m2 = float(ref_res.wa_interval[0]) / 1e6
            util = 100.0 * (1.0 - wa_m2 / 9.0)
            print(
                f"  [PASS] {name:24s} | n={ref_res.n:2d} | util={util:5.1f}% | WA={wa_m2:.3f} m2 "
                f"| solve={dt:.2f}s | ref_verify={t_ref_ms:6.1f}ms vs cpp_verify={cpp_res['elapsed_ms']:.2f}ms"
            )

        run_negative_verifier_parity(tmp)

    print("\nALL TESTS PASSED WITH 100% EXACT VERIFIER PARITY!")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
