# 01 — Bài toán và mục tiêu

AdaGraph-Nest phục vụ IT Hackathon 2026. Mục tiêu là tối đa số bộ hoàn chỉnh (complete kits) trên tấm có kích thước 6000 × 1500 mm.

## Hợp đồng cục bộ R0.7

- Đa giác đơn (có thể lõm) hoặc đĩa; mỗi loại i có quota q_i.
- Xoay liên tục theo đề, không phản chiếu, không scale. Một recipe cardinal chỉ là giới hạn search, không giới hạn bài toán.
- Mỗi mảnh nằm trong tấm; khoảng cách danh nghĩa giữa các mảnh tối thiểu 1 mm. Dung sai mô hình cục bộ 10^-6 mm; parity BTC chưa xác nhận.
- Với k bộ, mỗi loại có chính xác k*q_i bản sao. Không nộp bộ thiếu.
- Input JSON có L, W, pieces; mỗi type có id, quantity và vertices hoặc radius. Output R0.7 có placements; từng placement có set_id, piece_id và vertices hoặc center.
- Output hình thật phải giữ thứ tự đỉnh; stdout sạch, không kèm log.
- 120 giây là ngân sách ngoài judge-like hiện dùng, không chia 120 giây riêng cho từng engine.

Ví dụ: nếu một bộ gồm 2A + 1B, bố cục có 5A + 2B chỉ cho phép 2 bộ hoàn chỉnh sau khi bỏ phần dư. Không cần đặt các mảnh cùng bộ cạnh nhau.

## Điểm số

A_kit = sum(q_i * a_i). WA = 9.000.000 - k*A_kit (mm²), tương đương 9 - k*A_kit/1.000.000 (m²). Trên một input, nhiều bộ hơn có WA thấp hơn. Trên nhiều input, tổng WA mới là objective chung vì diện tích mỗi bộ khác nhau.

Trong harness, lỗi terminal bị tính WA cả tấm. Không đánh đồng nghiệm rỗng hợp lệ với điểm tốt. Tốc độ dùng để phân tích và tie-break theo quy định cần xác nhận.

## Mô hình và nguồn

[Normative math/geometry](../research/r07/02_MATH_GEOMETRY_VERIFIER.md), [R0.7 blueprint](../research/r07/00_READ_FIRST.md). Dataset gốc: https://github.com/miqua2308/ITHackathon. Quyền dùng backend, checker chính thức và quy định thực thi vẫn cần BTC xác nhận.
