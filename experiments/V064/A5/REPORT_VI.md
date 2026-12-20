# ADA-DO-04 · AdaGraph-Nest v0.6.4

## Checkpoint D0–D3

Đã hoàn thành và đối chiếu **610 lượt hợp lệ**. Hai vòng D0 gồm 40 lượt. D1 gồm 330 action có source và seed ghép cặp. D2 gồm 240 lượt fresh 30 giây. Bộ regression Windows tại `ff3b158` báo **822 đạt, 58 skip**. Bốn test retention bổ sung đạt riêng và công cụ đọc lại đủ 330 lượt D1.

- Lỗi pin DLL ở D0 khiến hybrid-fit fallback sang Python reference. Sau sửa và điều chỉnh reserve, Team-native đi từ 0 lên 82 bộ trên cùng panel bốn input. Hậu kiểm bốn proposal cũ giữ nguyên điểm gốc. [Hồi quy deadline](DEADLINE_CLEANUP_REGRESSION.md)
- Kernel v4 của Khoa cải thiện 1,540713 m² WA so với Team-native cũ ở D2. NestCore của Phát có 24/24 lượt hợp lệ ở D2. [Các backend thành viên](TEAM_NATIVE_EXPANSION.md) · [Kết quả 30 giây](COMPONENT_ABLATION.md)
- Team warm tăng quota ở 10/30 block, so với 6/30 của Team cold. Direct cũng thành công ở đúng 10 block đó. D4 đạt 0/30 và quota frontier đạt 2/30 trong panel conditioned. [Can thiệp plateau](STAGNATION_ESCAPE_RESULTS.md)
- P3 và P4 hòa các anchor ở D2 với 500 bộ và WA 47,221610 m². Cả hai chỉ dispatch direct trong panel này. P5 đạt 492 bộ. P6 giữ fallback tĩnh. [Decision policy](DECISION_POLICY_EVALUATION.md)

D3 hoàn thành **320/320 lượt hợp lệ**. Parent hybrid-fit dẫn đầu với 1.207 bộ và WA 120,922323 m². Direct reliable kém đúng một bộ. P3 đạt 1.203 bộ, toàn bộ đến từ Direct. Team improved thắng Parent một block và kém hơn về tổng WA. [Kết quả D3](INTEGRATED_120S_RESULTS.md)

D4 replay dùng một P-core và giữ hai input lỗi deadline lịch sử với seed gốc. Chốt ứng viên A6 dựa trên kết quả D3 cùng D4. Công bố checkpoint này cho review trước khi cập nhật `main`.

[Ledger D0–D2](EXPERIMENT_LEDGER/results.csv) · [Build provenance](BUILD_PROVENANCE.json) · [Cách chạy](ADAPTIVE_PORTFOLIO_DESIGN.md) · [Kế hoạch A6](A6_QUALIFICATION_PLAN.md)
