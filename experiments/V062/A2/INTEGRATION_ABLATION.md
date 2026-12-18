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

## B2 · 24 input, một seed

| Arm | Valid | Bộ | WA (m²) | Thắng/hòa/thua so với A1 |
|---|---:|---:|---:|---|
| Cardinal-Direct A1 | 24/24 | 482 | 45,819171 | — |
| Near-bound | 24/24 | 481 | 46,023524 | 0/23/1 |
| Near-bound + cache | 24/24 | 480 | 46,235608 | 0/23/1 |
| Quota Ladder v0.5 | 24/24 | 423 | 62,484170 | 0/11/13 |
| Packing v0.6 bound + orthogonal | 23/24 | 397 | 71,290527 | 0/9/15 |

Near-bound và near-bound + cache có WA cao hơn A1 0,446% và 0,909%. Trên 16 input mới đối với các lượt A1, near-bound hòa A1 cả về tổng 312 bộ lẫn WA 30,133263 m². Tổ hợp cache đạt 310 bộ và 30,549699 m². Trên tám ca đã đo A1 dài hạn, tổ hợp hòa A1 ở 170 bộ và 15,685909 m². Tác động đo được của cache lên WA nhỏ và thay đổi theo block; cần lặp seed để phân biệt ảnh hưởng do timing của deadline. Cache đã có byte parity trong microbenchmark.

Near-bound mất một bộ ở `set_000382.json` thuộc stratum area-q1-complexity-low. Tổ hợp mất hai bộ ở `set_000326.json` thuộc area-q1-complexity-high. Mỗi cấu hình hòa A1 trên tất cả input còn lại. Đây là hai ca ưu tiên cho phép thử lặp seed, chưa tạo bằng chứng rằng một nhóm hình học hưởng lợi.

Mười hai block khép trước lần tạm dừng theo yêu cầu, sáu block khép hoàn toàn sau khi tiếp tục và sáu block trải qua cả hai giai đoạn. `set_000382.json` nằm hoàn toàn trước lúc dừng. `set_000326.json` có hai arm A2 đo sau khi tiếp tục. CPU mask từng block và giới hạn bộ nhớ giữ nguyên. Chênh lệch timing trên block trải hai giai đoạn chỉ dùng để mô tả.

Trung vị wall của A1, near-bound và near-bound + cache lần lượt là 117,744, 117,758 và 117,763 giây. Cả ba gần dùng hết cửa sổ solve. Dữ liệu hiện tại giữ Cardinal-Direct A1 làm cấu hình tham chiếu 120 giây. Lượt B2 của v0.6 bị timeout vẫn nhận điểm phạt đầy đủ.

| Arm | Trung vị đến nghiệm đầu (s) | Trung vị đến nghiệm tốt nhất (s) | Trung vị CPU cây tiến trình (s) | Trung vị gap tới cận (bộ) |
|---|---:|---:|---:|---:|
| Cardinal-Direct A1 | 1,161 | 39,388 | 112,641 | 4 |
| Near-bound | 1,218 | 36,773 | 113,781 | 4 |
| Near-bound + cache | 1,180 | 33,603 | 113,078 | 4 |
| Quota Ladder v0.5 | 1,494 | 96,751 | 109,898 | 5 |
| Packing v0.6 bound + orthogonal | 1,435 | 76,704 | 112,422 | 5 |

Thời điểm đạt nghiệm dùng trace đã đối chiếu với token cuối, tính từ lúc khởi chạy. A2 đạt nghiệm tốt nhất của từng lượt sớm hơn về trung vị, trong khi nghiệm cuối có WA cao hơn. Không có ca B2 nào đạt cận chứng nhận. [Quỹ đạo và tổng hợp theo nhóm](EXPERIMENT_LEDGER/README.md)

## B4 · Replay một P-core

Hai ca, seed 206217 và bốn lượt độc lập 120 giây, cả bốn đều hợp lệ. A1 và near-bound cùng đạt 29 bộ và WA 4,066140 m², hòa cả hai ca. Trung vị wall là 117,717 giây cho A1 và 117,654 giây cho near-bound. Trung vị thời gian đến nghiệm tốt nhất lần lượt là 59,303 và 61,775 giây. Hai ca này cho thấy thời gian 120 giây tương đương trong phép đo cô lập. Chênh lệch về thời điểm đạt nghiệm theo chiều ngược với trung vị B2.

[Admission và reserve](VERIFIER_OPTIMIZATION.md) · [Miền góc và quota](ADAPTIVE_ORIENTATION_RESULTS.md) · [Native verifier](NATIVE_VERIFIER_PERFORMANCE.md)
