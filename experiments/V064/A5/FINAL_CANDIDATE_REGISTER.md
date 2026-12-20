# D5 · Danh mục ứng viên A6

Xét arm có kết quả dương, hợp lệ ở mọi lượt D3 và không có penalty ở các replay D4 của arm. Xếp theo tổng WA của toàn panel D3. Khi WA hòa chính xác, giữ ưu tiên đối chứng V063.

| Vai trò | Arm | Bộ | WA m² |
|---|---|---:|---:|
| Primary | parent-hybrid-fit | 1207 | 120,922323 |
| Fallback | direct-reliable | 1206 | 121,169735 |

Hai cấu hình hòa trên cả bốn ca controlled và hai ca replay lỗi. Trên bốn ca controlled, P0 có median wall 114,068 giây so với 117,564 giây của Parent. Đây là hiệu ứng end-to-end theo đúng recipe gồm cả phần thời gian dự phòng. D3 giữ ưu tiên Parent do hơn một bộ với điều kiện terminal giống nhau. Fallback là cấu hình có thể chạy độc lập trong qualification A6.

Giữ backend, artifact checksum, outer 120 giây, cap bộ nhớ và R0.7 output contract theo recipe. [Pin ứng viên theo arm](EXPERIMENT_LEDGER/candidate-recipes.json) · [Toàn bộ recipe](EXPERIMENT_LEDGER/benchmark-recipes.json) · [Qualification](A6_QUALIFICATION_PLAN.md)
