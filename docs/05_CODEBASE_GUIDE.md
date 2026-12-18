# 05 — Bản đồ mã nguồn

Code đã tích hợp nằm trong [src/adagraph_nest/r07/](../src/adagraph_nest/r07/). Root package ngoài r07 chứa prototype P2 cũ; đừng dùng CLI cũ để đánh giá A0–A1.

| File / module | Vai trò |
|---|---|
| [problem.py](../src/adagraph_nest/r07/problem.py) | Canonical parser, pose, placement, serialization, WA interval |
| [verifier.py](../src/adagraph_nest/r07/verifier.py) | Independent reference geometry verifier |
| [isolated_verify.py](../src/adagraph_nest/r07/isolated_verify.py) | Cô lập verifier, token/byte identity |
| [search_geometry.py](../src/adagraph_nest/r07/search_geometry.py) | Geometry services cho search |
| [bounds.py](../src/adagraph_nest/r07/bounds.py), v05_bounds.py, v06_bounds.py | Area và cận chứng nhận |
| [construction.py](../src/adagraph_nest/r07/construction.py) | D0/D1 construction |
| [native_engines.py](../src/adagraph_nest/r07/native_engines.py), packing_direct.py, strip_crop.py | D2/D3 native adapter / certificate |
| [repair.py](../src/adagraph_nest/r07/repair.py), finite.py, graph_profiles.py | D4/D5 repair và finite graph |
| [continuous.py](../src/adagraph_nest/r07/continuous.py), d6_ils.py, d6_grid.py | D6 search variants |
| [state.py](../src/adagraph_nest/r07/state.py), transfer.py, target_schedule.py | State/source/target |
| [supervisor.py](../src/adagraph_nest/r07/supervisor.py), runner.py, runtime_budget.py | Deadline, parent admission, Job Object |
| [engine_worker.py](../src/adagraph_nest/r07/engine_worker.py), solve.py | Worker và solver orchestration |
| [adaptive.py](../src/adagraph_nest/r07/adaptive.py), learning.py, v06_adaptive.py | E0–E4 và policy experiments |
| [v06_packing.py](../src/adagraph_nest/r07/v06_packing.py), v061_adaptive.py, v061_factorial.py | Standalone quota scan và A1 mechanism |
| [v06_dual.py](../src/adagraph_nest/r07/v06_dual.py), v06_dual_packing.py | Dual-Core experiments |
| [benchmark.py](../src/adagraph_nest/r07/benchmark.py), v06_parallel.py, v06_host.py | Harness và parallel profiles |
| v05_bks.py, v06_registry.py | BKS và registry nghiên cứu, không dùng lookup lúc solve |

## Test và script

- [tests/r07/](../tests/r07/): test theo module, boundary checks, native probes, integration.
- [scripts/r07/](../scripts/r07/): campaign generation, data provenance, profiling, native build, reporting.
- [scripts/r07/v061_warm/](../scripts/r07/v061_warm/): C++ movable warm start PoC, CMake, fixture và aggregate.
- [scripts/r07/v061_measure.py](../scripts/r07/v061_measure.py): manifest/score/selection A1.
- [experiments/V061/A0-A1/](../experiments/V061/A0-A1/): bằng chứng công khai A0–A1; private manifests/receipts không mặc định có trong clone.

## Trước khi sửa

Tìm test tương ứng, đọc schema và source. Kiểm tra flag bằng --help của chính commit đang chạy. Tên module không đủ để kết luận engine nào thực sự tạo solution. Không đổi public interface hoặc checker semantics âm thầm.
