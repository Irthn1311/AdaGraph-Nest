# AdaGraph-Nest P1 — strong baseline & deficit-guided repair (2026-12-17)
Proof-of-concept on 12 previously used training files, NOT a final contest submission.

## Reproduce
Python 3.12 environment, GEOS C runtime (e.g. Debian libgeos-c1), requirements.txt; actual run installed the spyrrow and shapely wheels in .deps. No GPU/Rust compiler needed. Install on a supported platform with pip, or compile upstream packages if wheels unavailable.
1. Obtain official training dataset from https://github.com/miqua2308/ITHackathon. Copy the 12 files in data_manifest.json into data/; raw inputs not redistributed.
2. Run Python entrypoints (if installed local .deps, use PYTHONPATH=.deps):
   - python -m unittest -v test_geometry test_augment
   - python benchmark.py --data data --seconds 3 --out p0_results
   - python strong.py --data data --p0 p0_results --seconds 12 --attempt 2 --out strong_results
   - python augment.py --seconds 4
   - python ablation.py
   - python summarize.py
   - python plot_case.py
Note: the historical run reused the previous P0 outputs, unlike a fresh reproduction. P0 metrics are captured in p0_metrics.csv. Search results are wall-clock dependent and may vary even with fixed seeds.

## Components
- strong.py: target k sets -> real Sparrow strip-packing; 2s inner target attempt, one worker, outer per-instance 12s nominal budget, at most five attempts, seeds 555 onward. Keep P0 fallback. Boundary shift and 1.04 mm inflated gap; final original f64 polygon coordinates, independent validation. Raw attempts saved even when too wide. For circles, use a conservative 96-gon approximation during packing and exact circle validation at output. Pure Sparrow best is reported separately if found; B1 is a hybrid baseline and target choice depends on P0. No claim of Sparrow infeasibility from failure.
- augment.py: sweep piece-fitting x-origin intervals on raw layouts. Count exact multiplicities by type, retain n complete sets, and preserve partial copies privately for next-set augmentation. Generate candidate poses from sampled contact anchors, grid, random coordinates; rotations at orthogonal and longest-edge angles. STRtree distance query finds actual blocking copies. Enumerate at most 10 candidates per missing copy for pair selection; candidate-pair distance constraint, small blocker union, ejection/reinsertion and transactional repair. Graph search is polygon-only for P1; circle cases keep harvested or baseline layout. Final output independently checked. Uses 4s search budget AFTER harvest; not a hard total runtime limit.
- ablation.py: one additional 3s Sparrow attempt (seed 559) under 4s subprocess timeout, starting from same B1 count, no warm-start. Diagnostic direct vs single-block repair vs joint repair on the winning graph window only, each cap 2s and same seed. These are comparable extra-time controls, not strictly time-matched. Record timeouts; use B1 fallback.
- geometry.py: independent GEOS C validator; count/set composition, rigid orientation not reflection, exact circle radius, polygon clearance and wall coordinates. Not the contest's official checker.
- sparrow_adapter.py is legacy P0 schema adapter, not used in actual B1. SOURCE_AUDIT_P0.md documents earlier source inspection and planned approach; P1 actually uses spyrrow 0.10.0 / Sparrow 0.3.0 with Jagua 2.0 (quadtree_depth deprecated/ignored).
- strong_results, aug_results, control_results: outputs and diagnostics, including raw proposals that may be oversize and must NOT be submitted; only incumbent.json, harvest.json, graph.json and extra_solution.json are validated output candidates.
- P1_graph_repair_case.png illustrates the 12 -> 13 set case; middle panel is an incomplete internal working layout, not a valid contest output.
- data_manifest.json contains official dataset blob IDs, not dataset bytes.

## Limits
Pilot is reused train subset, one fixed seed schedule, not held-out; no official checker parity or open-source-use rule confirmation. Geometry search is sampled and bounded, not exhaustive. B1 excludes elapsed cost of generating P0 inc; extra graph time includes sweep and local verification but excludes prior pipeline; strict 120s end-to-end timing remains to implement. Independent validator is separate from Sparrow/Jagua but not proof of official validity. Graph mode is not trained GNN/RL; no adaptive bandit implemented. No novelty or generalization claim. No third-party wheel or source redistributed; when using Sparrow (MIT), Jagua (MPL-2.0), Spyrrow, and other dependencies follow their licenses.

## Next
Verify official checker and allowed dependency use; evaluate full-budget (30/60/115s) baselines and equal-time operator variants on frozen 50+ new train instances, multiple seeds. Prefer lightweight deficit-based routing: direct insertion first, then single ejection, then pair only if single stalls; global search or compaction for substantial deficits. Pilot tuning thresholds are not yet validated. Learn routing with contextual bandit only after collecting paired operator outcomes.
