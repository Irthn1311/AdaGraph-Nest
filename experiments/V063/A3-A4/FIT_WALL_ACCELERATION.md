# Tăng tốc fit và wall

`hybrid-fit` giữ bộ lọc cặp C++ của `hybrid` và tính rigid fit, residual và khoảng cách tường trên lưới mẫu số chung bằng số nguyên Python. Tọa độ nguồn đã centered được cache theo loại chi tiết trong một lần kiểm định. Covariance thực hiện bằng tích vô hướng và tích có hướng nguyên. Hai thành phần góc dùng cùng quy tắc căn nguyên và enclosure 96 bit với oracle. Phần kiểm residual và wall so sánh bằng nhân chéo trên lưới. Bản ghi nằm ngoài guard lưới chuyển về đường Fraction của reference. Disk giữ phép kiểm wall exact.

## Replay · cùng byte, 10 layout development

| Worker | Wall trung vị | Wall P95 | CPU trung vị | Fit/wall trung vị | Sweep/cặp trung vị |
|---|---:|---:|---:|---:|---:|
| Reference | 4.920 s | 11.550 s | 4.688 s | 0.713 s | 3.812 s |
| Hybrid | 1.302 s | 2.384 s | 1.172 s | 0.703 s | 0.113 s |
| Hybrid-fit | 0.764 s | 3.484 s | 0.664 s | 0.185 s | 0.109 s |

Đây là replay của worker có bật phase profiling, một triplet mỗi layout trên E-core `0x4000` trong cửa sổ C1, với thứ tự worker luân phiên theo ca. Tỉ lệ wall speedup trung vị theo cặp của hybrid-fit là 6,34× trước reference và 1,61× trước hybrid. Fit/wall vẫn chiếm 64,4% trung vị thời gian hai stage hình học, từ 87,4% ở hybrid. Tail wall cao hơn hybrid trong mẫu mười ca. Kết quả này giữ nguyên khi quyết định cần đo lại trên P-core ở C4.

Cả 10 triplet khớp đầy đủ `VerifyResult` với token lịch sử. 80 biến thể từ chính các layout này cũng khớp cả hai đường hybrid với oracle, gồm 43 `VALID` và 37 `INVALID`. Test tổng hợp bổ sung irrational fit, input ở ngoài miền lưới, tường và clearance sát ngưỡng, ABI lỗi và fallback. [Tích hợp admission](NATIVE_VERIFIER_INTEGRATION.md) · [Bằng chứng chẩn đoán](EXPERIMENT_LEDGER/diagnostics.json)

Trong C2 component trên P-core, so parent hybrid và parent hybrid-fit cho wall admission trung vị 0,820 và 0,516 giây. P95 tương ứng 1,414 và 0,805 giây. Trung vị thời điểm đạt nghiệm tốt nhất là 11,082 và 9,855 giây. Điểm cuối tăng 368 lên 369 bộ, giảm WA 0,642197 m². Đây là ablation fit/wall trong cùng coordinator và cùng horizon 30 giây. [Bảng C2](COMPONENT_ABLATION.md)

C4 trên một P-core cho cùng quota cuối ở parent hybrid và parent hybrid-fit. Thời điểm đạt quota tốt nhất giảm từ 55,694 xuống 48,615 giây trên `set_000130.json` và từ 15,767 xuống 12,479 giây trên `set_000019.json`. Đây là kết quả trên hai ca replay đã khóa. [Controlled replay](CONTROLLED_REPLAY.md)
