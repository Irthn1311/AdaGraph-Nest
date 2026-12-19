# 03 — Kiến trúc hệ thống

## Pipeline hiện tại

```mermaid
flowchart TD
  I[Input JSON] --> P[Canonical problem and bounds]
  P --> S[Target manager and supervisor]
  E[Static or adaptive policy] --> S
  S --> D[Independent candidate engines D0 through D6]
  D --> T[Candidate conversion and serialization]
  T --> V[Independent R0.7 verifier]
  V -->|Valid exact bytes before deadline| B[Verified incumbent]
  V -->|Reject unknown or timeout| S
  B --> S
  B --> O[Final output bytes]
```

Một parent có quyền cập nhật incumbent; các worker tạo proposal. Trong các standalone native recipe, một loop target/verification tương đương điều phối tìm kiếm. Incumbent không giảm số bộ; search workspace có thể tạm thời không khả thi nhưng không được xuất như nghiệm hợp lệ.

### Lõi đang quan sát được

- PackingSolver C++ + exact-quota ladder/scan, ứng viên v0.6.1 Cardinal-Direct.
- Python D0–D6 điều tra construction, motif, graph repair và continuous search.
- Sparrow/Spyrrow Rust là backend đối chứng strip.
- Python reference verifier độc lập, Job Object và benchmark phân tách correctness / performance.
- E0–E4 là ứng viên policy, chưa có lợi ích học end-to-end được xác nhận.

### Định hướng A2/Native-first (chưa xác nhận triển khai hoàn chỉnh)

```mermaid
flowchart TD
  P[Python research and intelligence] --> A[Native API or isolated executable]
  A --> C[C++ Packing and search kernels]
  A --> G[Geometry graph and repair kernels]
  C --> V[Independent accelerated verification candidate]
  G --> V
  R[Python reference verifier and parity tests] --> V
  V --> B[Verified exact-byte incumbent]
```

Các engine dùng những mức chia sẻ đã có receipt kiểm chứng. `v063_hybrid` giữ incumbent đúng byte, chuyển được source token sang movable warm và để worker repair dựng trạng thái của nó. Native verifier opt-in trong admission giữ exact fallback. Oracle Python vẫn là external recheck của harness. [Bộ điều phối A4](../experiments/V063/A3-A4/HYBRID_COORDINATOR_DESIGN.md)

[Thiết kế gốc](../research/r07/01_ARCHITECTURE_AND_DATAFLOW.md) · [State/supervisor](../research/r07/03_STATE_TARGET_AND_SUPERVISOR.md) · [Native warm start](../experiments/V061/A0-A1/WARM_START_FEASIBILITY.md)
