# ADA-DO-03 · A3.0 · Cập nhật nút thắt A1–A2

**Giữ Cardinal-Direct A1 làm đối chứng frozen cho fresh 120 giây.** Trong B2, A1 có 482 bộ và WA 45.819171 m². Near-bound mất một bộ trên `set_000382.json`, còn near-bound + cache mất hai bộ trên `set_000326.json`. Hai arm A2 hòa A1 ở tất cả block còn lại. Hướng A3 có bằng chứng trực tiếp nhất là giảm chi phí admission. Hướng A4 có tín hiệu chất lượng từ warm persistent và cần đối chứng với dùng phần thời gian còn lại cho Cardinal-Direct. [Kết quả A2](../../V062/A2/REPORT_VI.md) · [Ledger từng input](../../V062/A2/EXPERIMENT_LEDGER/results.csv)

## Đối chiếu archive

Đã đối chiếu lại 216 lượt A1 thuộc đúng pool 44 ca và toàn bộ 308 lượt A2 đã công bố. Kiểm manifest, lịch, checkpoint SQLite đọc-only, final JSONL và attempt JSONL. Cả 522 lượt valid (216 A1, 306 A2) có staged input, stdout, candidate và token reference khớp byte, cùng gain chain khớp output cuối. Hai lượt A2 còn lại giữ status và WA phạt 9 m². Pha fixed-target `factorial12` của A1 có 60 lượt trên mười ca ngoài pool 44. Các pin ledger của pha đó đã được kiểm khi xác định exposure. [Chỉ mục A1](../../V061/A0-A1/EXPERIMENT_LEDGER/evidence-index.json) · [Chỉ mục A2](../../V062/A2/EXPERIMENT_LEDGER/evidence-index.json) · [Reader đối chiếu](../../../scripts/r07/v062_evidence.py)

- **A1 fresh 120 / 300 giây.** Cùng 12 ca và seed 106101, Cardinal-Direct đạt 246 → 254 bộ và WA 24.672231 → 22.263272 m² giữa hai lượt khởi chạy độc lập. Fresh 300 thắng 4 và hòa 8 theo số bộ. Hai ca có gain đã xác nhận sau giây 120 trong lượt dài là `set_000755.json` (27 → 30 trong trace) và `set_000855.json` (9 → 10). Tổng 250 bộ tại giây 120 của trace 300 là quan sát quỹ đạo. Fresh 120 của chính hai ca này đạt 25 và 9 bộ. [A1 headroom](../../V061/A0-A1/EXPERIMENT_LEDGER/headroom.json) · [Fresh 120](../../V061/A0-A1/EXPERIMENT_LEDGER/horizon120.json) · [Fresh 300](../../V061/A0-A1/EXPERIMENT_LEDGER/horizon300.json)
- **B1 fresh 30 giây.** Parent-only trong cùng coordinator tăng 71 → 83 bộ, WA giảm 82.386992 → 78.008332 m² (5.31%, 9 thắng, 3 hòa). So sánh góc và quota là một tranche khác. Trong tranche đó, A1 đạt 206 bộ, wrapper cardinal 199, adaptive angle 202, near-bound 204, jump/backfill 171 và linear 128. Tranche reserve chọn reserve tĩnh theo WA. Cả ba tranche đều dùng 12 ca đã đo A1 và giữ cặp ghép trong từng tranche. [Admission và reserve](../../V062/A2/VERIFIER_OPTIMIZATION.md) · [Góc và quota](../../V062/A2/ADAPTIVE_ORIENTATION_RESULTS.md)
- **B2 fresh 120 giây.** 24 ca, seed 206211. Các arm cùng physical P mask trong mỗi block. Có 119/120 lượt valid. Bốn đối chứng so với A1 lần lượt đạt thắng/hòa/thua 0/23/1 (near-bound), 0/23/1 (near-bound + cache), 0/11/13 (v0.5), 0/9/15 (v0.6). Sáu block đi qua thời điểm tạm dừng và tiếp tục. Dùng timing khi so trong cùng profile và giữ yếu tố tải/epoch khi diễn giải. [Thiết kế B2](../../V062/A2/INTEGRATION_ABLATION.md)
- **B3 và B4.** B3 là bảy arm fresh 120 giây trên bốn ca E-core, seed 206217. B4 là fresh 120 giây một P-core trên hai ca cùng seed 206217. Ở B4, A1 và near-bound cùng đạt 29 bộ, 4.066140 m². Trung vị time-to-best là 59.303 s đối với A1 và 61.775 s đối với near-bound. Hai ca lần lượt là `set_000095.json` (21/21) và `set_000583.json` (8/8). Giữ profile B3, B4 và B2 riêng. [B3](../../V062/A2/WARM_START_RESULTS.md) · [B4](../../V062/A2/INTEGRATION_ABLATION.md)

### B2 theo exposure và strata

Các ô là số bộ / tổng endpoint trên WA (m²). Tổng theo từng nhóm được tính trước khi làm tròn từ fraction trong ledger. Nhóm “ngoài A1” chỉ nói về các lượt A1 đã lập chỉ mục. [Tổng hợp A2](../../V062/A2/EXPERIMENT_LEDGER/grouped-results.json)

| Nhóm | Ca | A1 | Near-bound | Near-bound + cache | v0.5 ladder | v0.6 Packing |
|---|---:|---:|---:|---:|---:|---:|
| Toàn B2 | 24 | 482 / 45.819171 | 481 / 46.023524 | 480 / 46.235608 | 423 / 62.484170 | 397 / 71.290527 |
| Đã đo A1 dài | 8 | 170 / 15.685909 | 169 / 15.890262 | 170 / 15.685909 | 142 / 25.195257 | 136 / 26.551801 |
| Ngoài A1 đã lập chỉ mục | 16 | 312 / 30.133263 | 312 / 30.133263 | 310 / 30.549699 | 281 / 37.288913 | 261 / 44.738726 |

| Diện tích kit / độ phức tạp | Ca | A1 bộ / WA | Trung vị U − n A1 | Near-bound ΔWA | Near-bound + cache ΔWA |
|---|---:|---:|---:|---:|---:|
| Q1 / cao | 3 | 98 / 6.145775 | 9 | 0 | +0.416437 |
| Q1 / thấp | 3 | 93 / 5.338216 | 6 | +0.204353 | 0 |
| Q2 / cao | 3 | 65 / 5.500913 | 5 | 0 | 0 |
| Q2 / thấp | 3 | 70 / 5.488781 | 5 | 0 | 0 |
| Q3 / cao | 2 | 34 / 3.754140 | 3.5 | 0 | 0 |
| Q3 / thấp | 2 | 32 / 4.268291 | 4.5 | 0 | 0 |
| Q4 / cao | 2 | 24 / 4.330787 | 3 | 0 | 0 |
| Q4 / thấp | 2 | 30 / 3.441752 | 3 | 0 | 0 |
| Q5 / cao | 2 | 17 / 4.036800 | 1.5 | 0 | 0 |
| Q5 / thấp | 2 | 19 / 3.513716 | 2 | 0 | 0 |

### B3 ở từng input

| Input | A1 | Cold | Full | Selective | Destroy | Restart | Persistent |
|---|---:|---:|---:|---:|---:|---:|---:|
| `set_000326.json` | 26 | 24 | 30 | 28 | 28 | 29 | 30 |
| `set_000592.json` | 25 | 25 | 24 | 25 | 25 | 24 | 25 |
| `set_000755.json` | 20 | 18 | exit 2 | 21 | 21 | 22 | 21 |
| `set_000782.json` | 29 | 29 | 28 | 29 | 29 | 28 | 28 |
| Tổng bộ | 100 | 96 | 82 | 103 | 103 | 103 | 104 |
| Tổng WA (m²) | 11.387587 | 12.268618 | 15.742297 | 10.738854 | 10.738854 | 10.839984 | 10.575330 |

Persistent thắng/hòa/thua 2/1/1 so với A1 cùng B3. B2 từng đạt 33 bộ trên `set_000326.json` với seed và profile khác. Lỗi exit 2 của full movable trên `set_000755.json` giữ điểm 0 bộ và 9 m² dù stdout có incumbent 10 bộ. [Warm anytime và receipt cleanup](../../V062/A2/WARM_START_RESULTS.md)

## Bảy nguyên nhân và phép thử A3–A4

| Nguyên nhân | Dữ liệu quan sát và mức kết luận | Phép thử hoặc cơ chế tiếp theo |
|---|---|---|
| 1. Hình học gần giới hạn | 0/24 A1 B2 đạt U chứng nhận. Trung vị gap 4, khoảng 1–11. `set_000915.json` ở 9/10 và có bảy lần thử k=10 sau gain cuối, đều không có certificate layout. Q5 cao có trung vị gap 1.5, Q1 cao là 9. Kết luận hiện tại là headroom theo cận. [Cận và B2](../../V062/A2/INTEGRATION_ABLATION.md) | A3.4 đo vùng trống, khoảng hở cục bộ, IFP và fit từng type trên snapshot. A4.2 lấy ca gần cận làm đối chứng khó, thử k+1 giữ cùng source và ngân sách. C5 thăm dò thời điểm gain tiếp theo bằng fresh 300 giây. Giữ U trừ khi có chứng minh hợp lệ. |
| 2. Plateau hoặc cực trị cục bộ | A1 B2 có trung vị 1.161 s tới gain đầu, 39.388 s tới best, 78.352 s từ best tới lúc trả về. 15/24 plateau cuối ≥60 s và 9/24 ≥90 s. Có lặp target tại incumbent cuối trên 22/24. `set_000545.json` giữ 15 bộ trong 105.59 s sau gain cuối, thử k=16 bảy lần và k=17 một lần. `set_000498.json` có cấu trúc tương tự, giữ 12 bộ trong 102.53 s. B3 persistent thắng 2/4 so với A1, có một ca giảm. [B2 trace](../../V062/A2/EXPERIMENT_LEDGER/README.md) · [Warm](../../V062/A2/PERSISTENT_SEARCH_RESULTS.md) | A3.4 xuất vùng trống liên thông, contact graph và blockers. A4.1 thử full/selective/perturbed/destroy/restart/persistent, A4.2 so displacement và remove/reinsert với tiếp tục Cardinal-Direct cùng allowance. A4.3 so trigger theo số miss và thời gian từ gain cuối trong C2. |
| 3. Quota jump không phù hợp | A1 B2 có 100 gain trên 131 action nhảy hơn một bộ và 41 trên 199 action k+1. Near-bound có 97/118 và 51/211. Đây là tần suất do policy chọn action ở các trạng thái khác nhau. B1 linear và jump/backfill có WA 59.632379 và 45.627221 m² so với wrapper cardinal 37.846883. B2 near-bound mất một bộ duy nhất ở `set_000382.json`. [Đối chiếu target](../../V062/A2/ADAPTIVE_ORIENTATION_RESULTS.md) | A4.3 thử k+1 và jump/backfill trong cùng wrapper và ngân sách sau incumbent đã commit. Ghi gap ở dispatch, thành công lần đầu, chi phí lỡ target và lần trở về k+1. Ưu tiên đối chứng frozen A1 và giữ seed lặp cho ca regression. |
| 4. Miền góc hạn chế | Fixture thanh 6060 × 40 mm và hai đĩa không vừa bằng cardinal. Native cardinal trả empty valid; miền rời rạc tại 11.204437° trả một bộ độc lập hợp lệ. A1 30 giây cardinal-direct thắng continuous-direct 8/12 và geometry-discrete-direct 7/12. B1 adaptive thắng/hòa/thua 3/7/2 trước wrapper cardinal; chỉ ghi một lần mở rộng sau miss. [Witness native và B1](../../V062/A2/ADAPTIVE_ORIENTATION_RESULTS.md) | A3.4 dùng kiểm span và góc tiếp xúc để đề xuất widening. A4.3 so cardinal-first với widening có điều kiện, giữ target và verifier. Lưu số action thực sự đổi góc, retained pose và valid gain. |
| 5. Recipe native lặp miss | Trong 330 action A1 B2 có 141 commit, 156 `certificate_rejected`, 32 `verifier_failure` và một `action_timeout`. 156/156 nhãn `certificate_rejected` giữ `backend-result.json` là JSON `null`; receipt conversion ghi lỗi `NoneType`. Hai biến thể A2 tương ứng có 149/149 và 151/151 null trong nhóm nhãn ấy. Trung vị action A1 bị gắn nhãn này là 11.288 s (bao gồm vòng đời action). [Trace và nguồn receipt](../../V062/A2/EXPERIMENT_LEDGER/evidence-index.json) · [Adapter](../../../src/adagraph_nest/r07/v06_packing.py) | A4.1 tách native chưa có certificate, certificate có bytes nhưng hỏng schema/quota, hết lease và output valid. Gắn stage/seed/góc/target và dùng cold vs warm hoặc restart theo cùng block. A4.3 dùng tín hiệu phân biệt nguyên nhân khi đổi operator. |
| 6. Representation hoặc frame | Trên hai snapshot thật của A1, 0/12 lượt D4/D5/D6 sinh next-kit qua verifier ở 6 s. Bốn D4/D5 frontier báo `reference_not_clean` sau khi tạo pool 1,680 hoặc 689 pose. Ở 12 s, cả sáu arm strict-trim trên ba ca dừng ở cap hai pose, 0/12 tổng lượt có proposal. Fixture tổng hợp cho thấy frontier có thể tăng 2 → 3 bộ. Warm insertion ban đầu thất bại 4/4 vì full quota ở một type; chừa một slot mỗi type cho kết quả 6/6 gồm control. [Repair](../../V062/A2/STAGNATION_REPAIR_RESULTS.md) · [Warm insertion](../../V062/A2/WARM_START_RESULTS.md) | A3.3 đối chiếu wire, mutable seed và near-feasible với rotation/translation, round-trip, fit residual, gap interval và độ bất định. Dùng ba donor đúng byte ở C1. Phân loại import, search, reject và admitted gain riêng. Sau đó A4.2 mới lượng hóa lợi ích operator trên source thật. |
| 7. Verification, startup và cleanup | A0/A1: 124/244 cutoff ở worker verifier. 120 action có hai verifier lấy trung vị 4.546 s; median/p95 selection → native start 0.239/0.284 s. Native return → worker verification là 0.105 s trung vị, gồm đọc, chuyển certificate và staging; thiếu bộ đếm riêng cho conversion. Parent-only B1 giảm 173 → 130 lần gọi, wall cộng dồn 241.445 → 208.577 s và tăng timeout 18 → 46; 5/5 cutoff được chọn đã verified hậu kiểm. Trong B2 cả ba arm A1/near/cache có 32 action timeout verifier mỗi arm, cleanup tất cả. A1 có 32 token rỗng. Hai arm A2 để lại tổng ba token có bytes trong các lượt timeout. B2 và B3 mỗi pha có một lỗi terminal. [A0/A1 timing](../../V061/A0-A1/BOTTLENECK_DECOMPOSITION.md) · [B1 cutoff](../../V062/A2/VERIFIER_OPTIMIZATION.md) | A3.1 so A1 ref/hybrid cùng recipe và parent-only ref/hybrid trong cùng coordinator, final recheck vẫn là reference. A3.2 đo fit/wall và marshaling từng stage. A4.3 ghi candidate trước cutoff, trạng thái Job/cleanup, CPU/RAM và late token; giữ riêng clocks worker, solver và independent recheck. |

Trong A2, narrowphase chiếm 74–82% ở sáu layout reference. Trên mười replay khác, C++ filter chứng nhận 6,050/6,051 cặp. Speedup trung vị ứng với candidate là 4.98× và fresh process là 4.20×. Fit và wall là stage hybrid lớn nhất (trung vị 928.4 ms); toàn gap stage là 149.8 ms. Các số này đến từ replay, còn B2 admission dùng reference. A3.1 cần giữ full-result parity và exact fallback rồi đo WA, valid cutoff, số action và deadline bằng cặp ghép. A3.2 cần đo lại toàn verifier sau khi chỉnh fit/wall. [Profile exact](../../V062/A2/EXECUTION_ARCHITECTURE_AUDIT.md) · [Parity](../../V062/A2/NATIVE_VERIFIER_PARITY.md) · [Hiệu năng replay](../../V062/A2/NATIVE_VERIFIER_PERFORMANCE.md)

Conditioned warm đạt 8/8 target development với từng arm. Full giữ 1,254/1,270 pose khi khởi tạo; cold/full có median dispatch-to-verify 6.682/6.198 s. Chi phí dựng lại pose trong B3 anytime vào khoảng 0.954–1.032 s mỗi action có source. Cache native template giảm median parse 59.0 → 15.7 ms và giảm toàn batch khoảng 0.8%. Ở B3, persistent qua nhiều slice ở 22/65 action và restart ở 17/63. D6 native AABB nhanh 7.20× trên 796 cặp, với 0/6 next-kit proposal qua verifier trong phép replay hành động. A4 ưu tiên đo operator ở cùng snapshot, gồm cả chi phí import và đối chứng dùng tiếp search, rồi mới so anytime. [Warm](../../V062/A2/WARM_START_RESULTS.md) · [Persistence](../../V062/A2/PERSISTENT_SEARCH_RESULTS.md) · [D6](../../V062/A2/KERNEL_ACCELERATION_RESULTS.md)

## Cohort đã khóa và exposure

[CASE_REGISTRY.json](CASE_REGISTRY.json) ghi danh sách tên file chính thức, lý do C1/C4/C5, strata, exposure và danh sách giao nhau. Exposure trong bảng chỉ xét A1 fresh 120 và A2 B2 theo archive. Một số ca có kết quả lịch sử trước đó hoặc đã dùng cho replay chẩn đoán.

| Cohort | Ca | Strata | A1 và B2 | Chỉ A1 | Chỉ B2 | Ngoài A1/B2 |
|---|---:|---:|---:|---:|---:|---:|
| Pool development | 44 | 10 | 8 | 4 | 16 | 16 |
| C1 · diagnostic/conditioned | 15 | 9 | 7 | 0 | 8 | 0 |
| C2 · component ablation | 20 | 10 | 1 | 0 | 10 | 9 |
| C3 · integrated fresh 120 | 32 | 10 | 4 | 3 | 9 | 16 |

- **C1** cố định bốn ca warm B3, ba ca strict repair (có một ca trùng), hai ca regression B2 và một ca cutoff B1 bổ sung. Sáu slot còn lại dựa trên plateau, gap, số pose, số vertex theo bội số và ca gần cận trong B2. Case đã lấy ở slot trước được bỏ qua ở bước chọn tiếp theo. Khi bằng metric dùng thứ tự tên file.
- **C2** lấy hai ca mỗi stratum. Mỗi stratum có một B2 anchor và ưu tiên một ca ngoài B2 ở slot còn lại. Cả hai slot thuộc B2 tại Q2/cao và Q4/thấp vì pool không có ca ngoài B2 ở hai stratum này. Stage đầu 30 s, component đủ tiềm năng chạy fresh 120 s và finalist chạy ít nhất hai seed khi phù hợp.
- **C3** dành ba ca mỗi stratum, thêm một ở mỗi stratum có nhiều ca nhất (Q1/cao và Q1/thấp). Xếp ưu tiên thấp exposure indexed, rồi giảm trùng C1/C2 trong nhóm đồng hạng. Có 14 ca ngoài cả C1 lẫn C2. C1∩C2 = 6, C1∩C3 = 5, C2∩C3 = 15, cả ba = 2. C3 giữ frozen A1, cùng seed và outer 120 s, profile, và reference recheck cho mọi arm. Dùng ít nhất hai seed cho finalist. C1–C3 đều là development.
- **C4** đề xuất bảy ca để tách timing bằng một worker/P-core. **C5** đề xuất sáu ca fresh 300 s để tìm headroom. Controller có thể cập nhật hai panel chẩn đoán này khi có kết quả mới. Holdout giữ niêm phong.

### Đọc lại input và source local

Từ worktree có archive gốc, script dùng tên official và tự ghi checksum. `refs` lấy đúng final attempt kể cả retry, đối chiếu stdout với candidate và token, rồi ghi đường dẫn tương đối theo workspace. Mỗi `cases["set_XXXXXX.json"]` có `input`, `input_sha256`, `problem_digest`, `sources` và `preferred_source_index`. Có thể thêm `--cohort C1` để chỉ lấy các ca của C1. [Script](../../../scripts/r07/v063_select_cases.py)

```powershell
$workspace = (Resolve-Path ../..).Path
$env:PYTHONPATH = "$PWD/src"
$python = Join-Path $workspace 'environments/python-reference/.venv/Scripts/python.exe'
$registry = 'experiments/V063/A3-A4/CASE_REGISTRY.json'
& $python scripts/r07/v063_select_cases.py --workspace $workspace --output "$workspace/experiments/V063/A3-A4/private/reproduced-registry.json" freeze
& $python scripts/r07/v063_select_cases.py --workspace $workspace --output "$workspace/experiments/V063/A3-A4/private/reproduced-refs.json" refs --registry $registry
```

Map local đã đối chiếu 88 nguồn trên 44/44 tên. Ưu tiên B2 A1 fresh 120 cho 24 ca và A1 fresh 120 cũ cho bốn ca. Trong 16 ca còn lại, năm nguồn là lượt terminal lịch sử 120 s và 11 nguồn là 15 s. Trong C1 dùng đúng A1 `horizon120` run 7 trên `set_000592.json`, run 9 trên `set_000359.json` và run 12 trên `set_000855.json` khi tái lập lỗi strict repair. Nguồn `horizon300` là terminal 300 s. Dùng snapshot cho conditioned replay. Các arm fresh anytime tự tạo incumbent trong ngân sách được cấp. Map, bytes input/candidate và đường dẫn riêng nằm ngoài Git.

## Đối chiếu từng input

`U` là certified upper theo R0.7. Cột A1 là Cardinal-Direct fresh 120 / fresh 300 (seed 106101). B2 dùng fresh 120 ở seed 206211. Cột time ghi giây tới first / best / thời gian từ best tới lúc process trả về của B2 A1. BKS lần lượt là tier terminal đúng 120 / ≤120 / >120 giây từ overlay A2. Tier đúng 120 có 33/44, tier ≤120 có 44/44, tier >120 có 12/44. Dấu — thể hiện chưa có quan sát trong cột đó. [Ledger A1](../../V061/A0-A1/EXPERIMENT_LEDGER/README.md) · [Ledger A2](../../V062/A2/EXPERIMENT_LEDGER/README.md)

| Input | U | A1 120 / 300 | B2 A1 / near / cache | B2 v0.5 / v0.6 | B2 time (s) | BKS 120 / ≤120 / >120 |
|---|---:|---:|---:|---:|---:|---:|
| `set_000019.json` | 24 | — | — | — | — | 19 / 19 / — |
| `set_000036.json` | 28 | 22 / 22 | 22 / 22 / 22 | 17 / 17 | 1.35 / 90.50 / 26.69 | 22 / 22 / 22 |
| `set_000042.json` | 42 | — | — | — | — | — / 18 / — |
| `set_000076.json` | 20 | — | — | — | — | — / 8 / — |
| `set_000092.json` | 18 | — | 15 / 15 / 15 | 14 / 14 | 1.08 / 53.29 / 64.31 | 15 / 15 / — |
| `set_000095.json` | 25 | — | 20 / 20 / 20 | 20 / 20 | 1.17 / 26.59 / 91.21 | 21 / 21 / — |
| `set_000098.json` | 35 | — | 29 / 29 / 29 | 26 / 26 | 0.90 / 40.27 / 77.46 | 29 / 29 / — |
| `set_000101.json` | 35 | 28 / 29 | — | — | — | 28 / 28 / 29 |
| `set_000128.json` | 33 | 26 / 27 | — | — | — | 26 / 26 / 27 |
| `set_000130.json` | 41 | — | — | — | — | — / 10 / — |
| `set_000147.json` | 31 | — | — | — | — | — / 10 / — |
| `set_000157.json` | 13 | — | — | — | — | — / 6 / — |
| `set_000205.json` | 23 | — | 20 / 20 / 20 | 19 / timeout | 1.24 / 78.69 / 38.97 | 20 / 20 / — |
| `set_000229.json` | 32 | — | — | — | — | — / 10 / — |
| `set_000232.json` | 14 | — | — | — | — | 12 / 12 / — |
| `set_000234.json` | 19 | — | 16 / 16 / 16 | 16 / 15 | 1.37 / 52.92 / 64.29 | 16 / 16 / — |
| `set_000241.json` | 11 | — | 9 / 9 / 9 | 9 / 9 | 1.48 / 36.87 / 80.74 | 9 / 9 / — |
| `set_000266.json` | 20 | — | — | — | — | — / 12 / — |
| `set_000326.json` | 42 | — | 33 / 33 / 31 | 24 / 23 | 1.00 / 99.77 / 18.64 | 33 / 33 / — |
| `set_000354.json` | 14 | 12 / 12 | — | — | — | 12 / 12 / 12 |
| `set_000359.json` | 22 | 17 / 17 | 17 / 17 / 17 | 17 / 17 | 1.13 / 34.13 / 83.63 | 17 / 17 / 17 |
| `set_000382.json` | 43 | 35 / 35 | 35 / 34 / 35 | 26 / 21 | 0.99 / 83.83 / 33.94 | 35 / 35 / 35 |
| `set_000409.json` | 43 | — | 38 / 38 / 38 | 25 / 25 | 0.88 / 60.91 / 56.83 | 38 / 38 / — |
| `set_000415.json` | 12 | — | — | — | — | — / 6 / — |
| `set_000437.json` | 16 | 13 / 13 | — | — | — | 13 / 13 / 13 |
| `set_000495.json` | 15 | — | — | — | — | 12 / 12 / — |
| `set_000498.json` | 16 | — | 12 / 12 / 12 | 12 / 12 | 1.45 / 15.31 / 102.53 | 12 / 12 / — |
| `set_000506.json` | 33 | — | — | — | — | 26 / 26 / — |
| `set_000545.json` | 19 | — | 15 / 15 / 15 | 15 / 15 | 0.97 / 12.15 / 105.59 | 15 / 15 / — |
| `set_000549.json` | 11 | — | — | — | — | — / 7 / — |
| `set_000563.json` | 6 | — | — | — | — | — / 4 / — |
| `set_000583.json` | 10 | — | 8 / 8 / 8 | 8 / 8 | 1.88 / 15.54 / 102.06 | 8 / 8 / — |
| `set_000592.json` | 30 | 26 / 26 | 26 / 26 / 26 | 24 / 25 | 1.09 / 99.41 / 18.42 | 26 / 26 / 26 |
| `set_000593.json` | 14 | — | 12 / 12 / 12 | 12 / 12 | 1.35 / 15.97 / 101.67 | 12 / 12 / — |
| `set_000599.json` | 18 | 15 / 15 | 15 / 15 / 15 | 14 / 14 | 1.16 / 24.84 / 92.92 | 15 / 15 / 15 |
| `set_000672.json` | 28 | — | 23 / 23 / 23 | 23 / 23 | 1.15 / 20.83 / 96.97 | 23 / 23 / — |
| `set_000682.json` | 14 | — | — | — | — | — / 9 / — |
| `set_000700.json` | 34 | — | — | — | — | 25 / 25 / — |
| `set_000726.json` | 22 | 18 / 18 | 18 / 18 / 18 | 18 / 17 | 1.30 / 38.50 / 79.25 | 18 / 18 / 18 |
| `set_000755.json` | 38 | 25 / 30 | 27 / 27 / 27 | 21 / 20 | 1.16 / 111.60 / 5.98 | 27 / 27 / 30 |
| `set_000782.json` | 34 | — | 29 / 29 / 29 | 26 / 27 | 0.87 / 26.94 / 90.82 | 29 / 29 / — |
| `set_000855.json` | 12 | 9 / 10 | 10 / 10 / 10 | 5 / 5 | 1.45 / 112.25 / 5.39 | 10 / 10 / 10 |
| `set_000896.json` | 30 | — | 24 / 24 / 24 | 23 / 23 | 1.01 / 60.42 / 57.33 | 24 / 24 / — |
| `set_000915.json` | 10 | — | 9 / 9 / 9 | 9 / 9 | 1.56 / 26.10 / 91.69 | 9 / 9 / — |
