# A2.1 · Kiểm định và admission

Worker Packing có thể gửi một đề xuất đã chuyển đổi về coordinator. Worker ghi trạng thái `projected`, số bộ được công nhận bằng 0 và digest của byte đề xuất. Coordinator kiểm action ID, problem digest, kích thước, digest và quota. Python verifier R0.7 chạy trong Job riêng. Trước khi cập nhật incumbent, coordinator đối chiếu lại token, deadline hành động và deadline phát output. Benchmark giữ kiểm định ngoài độc lập. [Kiến trúc và profiling](EXECUTION_ARCHITECTURE_AUDIT.md)

## B1 · Một lần kiểm định so với hai lần

Hai arm dùng chung native Cardinal-Direct trong coordinator Packing-only, cùng seed, ngân sách 30 giây, physical P slot và memory cap trong từng block. Đối chứng gọi verifier ở adapter và sau đó ở coordinator. Arm parent chỉ gọi ở coordinator. Đây là phép thử trong kiến trúc coordinator.

| Admission | Kết quả hợp lệ | Tổng bộ | Tổng WA (m²) | Số lần verifier | Tổng wall của verifier (s) | Timeout verifier |
|---|---:|---:|---:|---:|---:|---:|
| Adapter + coordinator | 12/12 | 71 | 82,386992 | 173 | 241,445 | 18 |
| Chỉ coordinator | 12/12 | 83 | 78,008332 | 130 | 208,577 | 46 |

Parent thắng/hòa/thua **9/3/0**. Số lần gọi verifier giảm 43 và tổng wall verifier giảm 13,6%. Số native action tăng từ 90 lên 131, khiến đối chứng thu 83 đề xuất qua verifier adapter còn parent nhận 130 đề xuất chưa kiểm. Timeout tăng và tập đề xuất thay đổi. Trung vị wall cả lượt là 25,379 giây ở adapter và 25,304 ở parent. Kết quả cho thấy giá trị của admission một lần dưới chuẩn này, với tail latency cần xử lý riêng. Commit checkpoint của pha này là `28d54a3`; kiểm tra deadline ngay lúc commit được bổ sung ở `6d68e6d`. Số liệu cũ giữ theo checkout đã đo.

## B1 · Dự phòng theo kích thước và censoring

Shape reserve ước lượng từ số placement, vertex, placement đa giác và kích thước candidate. Các lần timeout đóng góp cận dưới thời gian, có phần dự phòng bổ sung. Chính sách chỉ nới reserve trong giới hạn allowance, giữ một cửa sổ native còn hữu dụng. Cùng lịch quota và engine giúp phân biệt thay đổi reserve.

| Arm standalone | Kết quả hợp lệ | Số bộ | WA (m²) | Timeout verifier |
|---|---:|---:|---:|---:|
| Cardinal-Direct A1 đã khóa | 12/12 | 202 | 37,103156 | 14 |
| Wrapper, reserve tĩnh | 12/12 | 204 | 36,050297 | 12 |
| Wrapper, adaptive A1 | 12/12 | 202 | 36,870236 | 12 |
| Wrapper, adaptive shape | 12/12 | 203 | 36,638508 | 13 |
| Wrapper, cache instance và reserve tĩnh | 12/12 | 205 | 36,506813 | 16 |

Reserve tĩnh có tổng WA thấp nhất trong pha này. Adaptive shape hòa tám block với reserve tĩnh, thắng hai và thua hai. Cả hai reserve thích nghi giữ vai trò nghiên cứu. Timeout chỉ ghi mất cơ hội admission; layout cụ thể cần kiểm định lại để xác định nó hợp lệ. Hậu kiểm có nhãn riêng, gồm sáu snapshot lịch sử tương ứng 12 hành động đã timeout. [Phân rã A0–A1](../../V061/A0-A1/BOTTLENECK_DECOMPOSITION.md)

Trong 46 timeout coordinator của arm parent, cả 46 đề xuất có byte digest khác nhau. Mẫu hậu kiểm năm đề xuất theo các mốc quota và ngân sách cutoff xác nhận **5/5** hợp lệ tại đúng quota. Hậu kiểm dùng lại đúng byte proposal trong ledger. Số lượt hợp lệ còn lại chưa xác định. Điểm B1 giữ theo deadline ban đầu.

## Phạm vi triển khai

Admission dùng Python exact reference. Native verifier đang ở replay và shadow. In-search projection, production admission, benchmark final recheck và retrospective diagnosis có bốn đầu ra riêng. Bước tiếp theo là đo một lần admission gồm cả cache/oracle, lần miss vì deadline, và kết quả WA ghép cặp trên các action lớn. [Native parity](NATIVE_VERIFIER_PARITY.md)
