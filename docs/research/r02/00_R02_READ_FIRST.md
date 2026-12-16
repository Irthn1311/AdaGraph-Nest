# AdaGraph-Nest — R0.2 Deep Literature Review & Specification Audit
**Ngày:** 17/12/2026 · **Trạng thái:** hồ sơ thiết kế, không triển khai/thực nghiệm solver mới.

R0.2 kế thừa Research Foundation v0.1 (commit 2c492518ad5365497c1a214d7e643d3e66828c94). Khi có mâu thuẫn, thông tin được xác minh trong R0.2 ưu tiên hơn giả định tại R0.1. Không sửa hay xoá bằng chứng lịch sử.

## Phát hiện thay đổi thiết kế
1. Đọc được nội dung Đề thi chính thức do người dùng cung cấp. Khóa mục tiêu WA, 120s, input/output, rigid transform, circle, gap, không flip, không truy cập mạng khi chạy, tổng điểm và quy tắc không dùng bố cục dựng sẵn. Vẫn thiếu nội dung file Thể lệ (403) và executable checker, cách đo thời gian/hardware, quyền dùng external solver/model chưa được xác nhận.
2. PackingSolver là baseline đặc biệt gần: có fixed-bin feasibility, knapsack, polygon/circle, spacing, rotation, periodic blocks gồm mixed types, maximal spaces, local separation, automatic algorithm selection. Đây là khả năng được tài liệu mô tả, chưa chạy bản hiện hành, không suy là đáp ứng checker. Không mặc định Sparrow là solver duy nhất.
3. GeoNest đi xa hơn một blocker graph đơn giản: compiled candidate neighborhoods có target–pocket/blocker, multiple admission, fixed-item repair, archive, mask, GNN/PPO và ablation. Không tuyên bố graph repair, multi-item admission, learning selector là mới. Full PDF không lấy được; đọc abstract và các đoạn trích tóm lược chỉ mục toàn văn có vị trí, không gọi là đã đọc toàn văn.
4. Shadoks (CG:SHOP 2024) có graph-based slates, IP, fill/dig và local replacement; motif và repair đã có trước.
5. Policy học sâu nhìn thấy hình học không tự động vượt heuristic khi tăng số mảnh. PoT thử nghiệm P4/P8 trong bài toán khác, chi phí huấn luyện báo cáo lớn. Không chọn GNN/RL cho MVP thi khi chưa có bằng chứng.
6. Đề xuất trọng tâm: target k complete kits + demand vector + near-feasible portfolio + certified incumbent + time-aware allocation. Đối chứng đúng nhất là k cố định trên cả Sparrow và PackingSolver; thêm time, generic LNS, failure-aware single, joint và soft motif. Không claim novelty hay gain.

## Hồ sơ R0.2
| File | Công dụng |
|---|---|
| [01_OFFICIAL_SPEC_AUDIT.md](01_OFFICIAL_SPEC_AUDIT.md) | Luật xác minh được, validator/format, các blocker |
| [02_DEEP_PAPER_NOTES.md](02_DEEP_PAPER_NOTES.md) | Phân tích sâu nguồn chính theo cơ chế, phạm vi đọc và chuyển giao |
| [03_PRIOR_ART_AND_BASELINE_MATRIX.md](03_PRIOR_ART_AND_BASELINE_MATRIX.md) | Ma trận đối thủ/capability và các claim cần loại |
| [04_REVISED_RESEARCH_DESIGN.md](04_REVISED_RESEARCH_DESIGN.md) | Thiết kế C v0.2 dưới góc nhìn complete-set |
| [05_FALSIFICATION_AND_HANDOFF.md](05_FALSIFICATION_AND_HANDOFF.md) | Protocol kiểm chứng, quyết định, bàn giao |
| [06_SOURCE_REGISTER.md](06_SOURCE_REGISTER.md) | Nguồn gốc, phạm vi truy xuất và việc đọc còn thiếu |

## Ranh giới
- R0.2 không chứng minh hiệu năng. Không benchmark P0/P1 lại, không train model, không đo thời gian máy người dùng.
- C v0.2 là thiết kế dự thảo bổ sung cho v0.1; R0.3 review tổng thể và xác nhận constraint là bước kế tiếp, không phải mở một chuỗi prototype nhỏ.
- Chỉ công bố ghi chú do chúng ta viết, không sao chép full paper, file luật hay dữ liệu BTC.
