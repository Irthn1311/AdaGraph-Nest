# Replay một P-core

Sau khi C3 đóng, `v063_followup.py` chọn hai ca theo chênh WA ghép cặp trước A1 của challenger có tổng WA thấp nhất. Một ca lấy chênh thuận lợi nhất và một ca lấy chênh bất lợi nhất. Cả hai được chạy fresh 120 giây với seed đầu tiên của C3, một worker và một logical CPU trên một P-core. A1, hybrid pair, hybrid-fit và challenger đã chọn giữ nguyên code C3. Hai cấu hình giống nhau chỉ chạy một lần.

Một block riêng so `team-native` với A1 ở ca team có mức thắng WA lớn nhất trong C2. Phép thử này tăng ngân sách từ screen lên fresh 120 giây. Giữ tách kết quả theo ca được chọn khỏi panel 32 ca. `team-native` được build trước, cấu hình một thread và kiểm bằng cùng oracle ngoài.

Đo wall và CPU của invocation, time-to-best đã admit, thời gian còn lại sau gain cuối, tổng quota, WA, verifier wall/CPU và trạng thái cleanup. Các arm A3 có cùng cờ phase profiling ở C4. A1 luôn chạy từ checkout đóng băng. Epoch C3 throughput và epoch C4 một core giữ riêng. [Chạy lại và đọc chỉ mục](EXPERIMENT_LEDGER/README.md)
