# Replay một P-core

Sau khi C3 đóng, `v063_followup.py` chọn hai ca theo chênh WA ghép cặp trước A1 của challenger có tổng WA thấp nhất. Một ca lấy chênh thuận lợi nhất và một ca lấy chênh bất lợi nhất. Cả hai được chạy fresh 120 giây với seed đầu tiên của C3, một worker và một logical CPU trên một P-core. A1, hybrid pair, hybrid-fit và challenger đã chọn giữ nguyên code C3. Hai cấu hình giống nhau chỉ chạy một lần.

Một block riêng so `team-native` với A1 ở ca team có mức thắng WA lớn nhất trong C2. Phép thử này tăng ngân sách từ screen lên fresh 120 giây. Giữ tách kết quả theo ca được chọn khỏi panel 32 ca. `team-native` được build trước, cấu hình một thread và kiểm bằng cùng oracle ngoài.

Đo wall và CPU của invocation, time-to-best đã admit, thời gian còn lại sau gain cuối, tổng quota, WA, verifier wall/CPU và trạng thái cleanup. Các arm A3 có cùng cờ phase profiling ở C4. A1 luôn chạy từ checkout đóng băng. Epoch C3 throughput và epoch C4 một core giữ riêng. [Chạy lại và đọc chỉ mục](EXPERIMENT_LEDGER/README.md)

## Hai ca chọn từ C3

C4 khóa `set_000130.json`, `set_000019.json` và seed `306331`. Cả 8 lượt qua oracle ngoài.

| Arm | set_000130 · bộ / WA m² / time-to-best | set_000019 · bộ / WA m² / time-to-best |
|---|---:|---:|
| Cardinal-Direct A1 | 20 / 4.802535 / 116,482 s | 20 / 1.902627 / 102,774 s |
| Parent hybrid | 37 / 1.234689 / 55,694 s | 20 / 1.902627 / 15,767 s |
| Parent hybrid-fit | 37 / 1.234689 / 48,615 s | 20 / 1.902627 / 12,479 s |
| Hybrid warm-angle | 37 / 1.234689 / 48,817 s | 20 / 1.902627 / 13,003 s |

Các arm dùng hybrid đạt cùng WA 3,137316 m² và 57 bộ. A1 đạt WA 6,705161 m² và 40 bộ. Parent hybrid-fit đạt cùng quota sớm hơn parent hybrid ở cả hai ca. Một ca tăng quota và một ca giữ nguyên quota giúp tách thay đổi chất lượng khỏi thời điểm tìm được nghiệm. [Điểm từng lượt](EXPERIMENT_LEDGER/results.csv)

| Arm | Số lượt verify | Timeout verify | Wall verify trung vị | CPU verify trung vị | Fit/wall trung vị |
|---|---:|---:|---:|---:|---:|
| Cardinal-Direct A1 | 29 | 13 | 6,310 s | 6,031 s | — |
| Parent hybrid | 13 | 0 | 2,036 s | 1,797 s | 1,165 s |
| Parent hybrid-fit | 13 | 0 | 1,172 s | 1,000 s | 0,293 s |
| Hybrid warm-angle | 13 | 0 | 1,209 s | 0,969 s | 0,308 s |

Trong C4, mỗi lượt hoàn tất của ba arm hybrid có receipt ghi variant thực theo đúng cấu hình được yêu cầu. Fit/wall của parent hybrid-fit vẫn cao hơn trung vị sweep/cặp 0,206 giây. Chênh lệch giữa parent hybrid và parent hybrid-fit dùng cùng coordinator trên hai ca đã chọn.

## Replay nhánh thành viên

Trên `set_000326.json` với seed `306331`, Cardinal-Direct đạt 16 bộ và WA 5,668506 m². `team-native` xuất nghiệm rỗng hợp lệ, WA 9,000000 m². Hai candidate của arm thành viên đi đến verifier nhưng cả hai Job hết lease trước khi có token. Cleanup ngoài đạt ở cả hai arm. [Đóng góp thành viên](TEAM_BRANCH_REVIEW.md)

### Đối chứng bổ sung của admission

Sau hậu kiểm, khóa ba lượt fresh 120 giây trên cùng input, seed `306331` và một P-core. Hai arm team dùng cùng executable C++, lịch phân bổ thời gian và hợp đồng output. Arm hybrid-fit chọn verifier đã qualification qua một cờ tùy chọn.

| Arm | Bộ | WA m² | Wall tới khi trả |
|---|---:|---:|---:|
| Cardinal-Direct A1 | 15 | 5.876724 | 118,677 s |
| Team native với reference | 0 | 9.000000 | 118,959 s |
| Team native với hybrid-fit | 31 | 2.545230 | 101,961 s |

Hai lượt xác minh của arm team reference tiếp tục hết lease. Arm hybrid-fit admit sau lần xác minh 1,736 giây và oracle Python kiểm đúng byte cuối trong 16,844 giây theo ngân sách recheck riêng. Cả ba Job ngoài đạt deadline và xác nhận cleanup. Đây là một ca chọn trước để đối chứng nút thắt admission. [Cấu hình](EXPERIMENT_LEDGER/benchmark-recipes.json) · [Ledger với nhãn `c4-team-admission`](EXPERIMENT_LEDGER/results.csv)
