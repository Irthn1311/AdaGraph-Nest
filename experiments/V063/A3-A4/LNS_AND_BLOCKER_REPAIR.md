# LNS và blocker repair

Ba nhánh thử cùng một layout đã verify và cùng allowance. Cardinal-Direct tiếp tục tìm ở `k+1`. Native warm thay seed hoặc giữ separator giữa slice. D4/D5/D6 nhập layout và thử reinsert, dịch cụm, chọn blocker hoặc mở miền góc. Chất lượng cuối được tính theo quota đã qua independent verification.

## Chi phí đã quan sát

- Epoch replay E-core cho thấy reconciliation đã đưa cả 12 lượt D4/D5 từ nguồn hợp lệ vào bước pool hoặc graph. Cấu hình frontier hết thời gian dựng graph trên cả sáu lượt. Blocker-guided có hai lượt hết thời gian và bốn lượt kết thúc vì quota pool hoặc duyệt hết pool. Đây là tín hiệu về representability và chi phí graph trên ba snapshot.
- Trong C1 16 giây ở những lượt đã dispatch, D4/D5 dựng được seed strict ở 20/20 và 18/18. 13 lượt hết pool hữu hạn và 25 lượt thiếu quota ở pool đã lấy mẫu. D6 tạo proposal `k+1` hợp lệ hai lần trên source 5 kit của `set_000855.json`. Cardinal-Direct cũng đạt 6 kit ở hai seed đó.
- Trong panel archive E-core, D4 và D5 thực thi đủ 16 action mỗi arm. D4 có 13 search miss và 3 timeout, D5 có 12 search miss và 4 timeout. D6 có 16 timeout. Cả ba đạt 0/16 đích. Cardinal-Direct và warm blocker đều đạt 2/16 trên hai seed của `set_000755.json`. [Ablation](COMPONENT_ABLATION.md)
- Pool blocker giữ core cố định. Một số pose quanh vùng trống được đặt vào nhóm có thể di chuyển. Probe nào chỉ đụng một hoặc hai hộp sẽ bỏ phiếu cho blocker. Chọn nhóm thiên về ít mảnh để giới hạn độ lớn graph. Place cuối phải qua predicate strict và verifier.
- C++ warm blocker xây probe rồi trả bài toán chèn lại cho native separator. Receipt ghi số pose được bỏ, preinsert và giữ từ nguồn, thời gian dựng template, mỗi slice, proposal và admission. Hai cơ chế blocker có không gian tìm kiếm khác nhau, nên bảng đếm cũng tách chúng.
- C3 hybrid warm-angle có 63 action warm blocker, gồm 55 timeout native và tám lượt thiếu proposal. Cùng arm tìm thêm một bộ qua mở góc trên `set_000232.json` ở seed `306331`. Con số này xác định lợi ích của action đã sinh gain trong trace và phạm vi còn yếu của blocker tại lịch cấp thời gian hiện tại. [C3](INTEGRATED_120S_RESULTS.md)

## Phạm vi kết luận

`sampled_pool_lacks_quota` và `exhausted_pool` chỉ áp dụng cho pool đã sinh. `graph` deadline chỉ cho biết bước xử lý chưa xong. Khi không sinh proposal, ưu tiên xác định loại chi tiết thiếu ứng viên và chi phí test core trước khi tăng số lượng candidate. Các ca có layout chặt có thể cần dịch vùng lớn hơn hoặc thêm góc. [Chứng cứ reconciliation](GEOMETRY_STATE_RECONCILIATION.md) · [Ablation theo cùng nguồn](COMPONENT_ABLATION.md)
