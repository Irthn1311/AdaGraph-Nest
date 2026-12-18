# A2 · Phép so giữa các thành phần

## Thiết kế

| Pha | Dữ liệu và nguồn | Các đối chiếu chính | Ngân sách và profile |
|---|---|---|---|
| B0 | Fixture tổng hợp và byte đã lưu của development | Native shadow vs Python verifier; D6 native vs Python batch; scope của Windows Job | Replay ngắn và microbenchmark trên E-core |
| B1 | 12 ca A1 đã tiếp xúc | Một lần admission; reserve tĩnh, A1, shape; cache; góc và lịch target tách riêng | 30 giây, cùng physical P slot trong block |
| B2 | 24 ca development theo 10 strata, gồm 16 chưa dùng trong các lượt A1 đã lập chỉ mục | Quota Ladder v0.5, Packing v0.6, Cardinal-Direct A1, near-bound, near-bound + cache | Fresh 120 giây, seed 206211, tối đa sáu P worker |
| B3 | Bốn ca development tự tạo incumbent và các snapshot A1 đối chứng riêng | Cold, full movable, selective, destroy, restart, persistent; targeted frontier repair | 120 giây anytime trên tối đa bốn E worker. Replay snapshot có ngân sách riêng trên E-core |
| B4 | Hai ca thuộc nhóm mới của B2, seed 206217 | Cardinal-Direct A1 và challenger chọn từ B1 | Fresh 120 giây, một worker, một P mask |

Đọc kết quả khớp theo case, seed và budget. B2 giữ nguyên sáu mask P-core khi tiếp tục từ checkpoint. B3 chạy trong một profile E-core riêng để rút ngắn lịch. Hai profile có CPU mask riêng và dùng chung nền tảng bộ nhớ, nhiệt và I/O, nên chỉ so thời gian trong từng profile. B4 đo riêng với một worker sau khi cả hai profile nhả máy. Các phép đo conditioned nhận source đã xác minh như điều kiện đầu vào, trong khi anytime tự tạo source.

## Tín hiệu B1 và tương tác sẽ kiểm

- Parent-only tăng chất lượng khi thay thế duplicate verification trong coordinator Packing-only. Hai arm coordinator có quota schedule khác standalone Cardinal-Direct, nên không thể quy lợi thế đó thành mức cải thiện trước đối chứng A1.
- Reserve thích nghi chuyển thời gian khỏi native và không giảm verifier timeout trên mẫu. Lịch near-bound hoạt động riêng và vì vậy chuyển sang B2 với reserve tĩnh.
- Cache instance mang lại byte đầu vào native giống hệt và lợi ích microbenchmark. B2 giữ một arm near-bound thuần và một arm với cache để kiểm thay đổi đủ hệ thống.
- Native verifier chỉ chạy shadow; timing có ý nghĩa trong stage verifier. D6 batch và repair vẫn đứng ở thí nghiệm riêng để tránh suy từ kernel sang WA.

[Admission và reserve](VERIFIER_OPTIMIZATION.md) · [Miền góc và quota](ADAPTIVE_ORIENTATION_RESULTS.md) · [Native verifier](NATIVE_VERIFIER_PERFORMANCE.md)
