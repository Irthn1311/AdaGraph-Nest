# Từ bố cục wire đến trạng thái sửa

| Trạng thái | Hợp đồng |
|---|---|
| Verified wire | Parent đã admit đúng byte và quota. Worker nhận bản sao và ràng buộc với problem digest. |
| Mutable seed | Pose dùng đỉnh đầu làm gốc và phương quay lấy từ rigid fit mọi đỉnh. Worker giữ cận sai số wire→fit và fit→pose. Disk giữ frame tâm. |
| Working layout | Có thể dịch tường, chiếu cặp gần ngưỡng, bỏ mảnh hoặc thử cluster. Kiểm bằng cùng predicate strict của search. |
| Proposal | Có đủ quota đích. Chỉ tăng incumbent sau khi verifier độc lập kiểm chính byte đã serialize trong lease. |

Warm dùng source token đã biết để xác thực nên tránh lượt kiểm định nguồn lặp lại trong anytime. Geometry repair chuyển bố cục bằng fit đúng frame, chẩn đoán tường và gap có enclosure, sau đó áp các dịch chuyển nhỏ có giới hạn. Một tập pose chỉ vào seed strict sau khi các predicate strict chấp nhận, hoặc sau khi bỏ nhiều nhất hai mảnh theo cạnh xung đột. Mức bỏ được trừ khỏi allowance thay mảnh của bài toán repair hữu hạn.

## Replay ba snapshot đã thất bại ở A2

Chạy lại `set_000592.json`, `set_000359.json` và `set_000855.json` từ đúng byte nguồn A1 của lượt 7, 9 và 12. D4/D5 giữ seed lịch sử `106101`, quota `k+1` và ngân sách ngoài 12 giây. Replay dùng E-core `0x1000` và giữ riêng timing A2 `0x80000`.

| Kiểm tra | Quan sát |
|---|---:|
| Round-trip đủ quota nguồn, qua oracle | 3/3 |
| D4/D5 với pool frontier đạt qua import và vào graph | 6/6 |
| D4/D5 blocker-guided qua import | 6/6 |
| Hết thời gian ở graph (frontier và blocker) | 8/12 |
| Pool thiếu quota hoặc hữu hạn đã duyệt hết | 4/12 |
| Proposal next-kit qua oracle ở replay này | 0/12 |

Vì vậy, chẩn đoán ở ba snapshot đổi từ `reference_not_clean` sang chi phí dựng graph và khả năng cung cấp quota của pool. Kết luận áp dụng cho phạm vi replay. [Cơ chế geometry](GEOMETRY_MECHANISM_SURVEY.md) · [Chi tiết từng replay](EXPERIMENT_LEDGER/diagnostics.json)
