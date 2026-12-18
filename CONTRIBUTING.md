# Đóng góp vào AdaGraph-Nest

## Quy trình Git

- main: checkpoint tích hợp được maintainer duyệt và tài liệu onboarding hiện tại.
- research/*: chiến dịch nghiên cứu / implementation / evidence đã hoặc đang phát triển.
- docs/*: tài liệu. Có thể đặt feature/<lane> hay fix/<lane> cho công việc riêng.
- Tag public-v0.* và commit checkpoint: lịch sử, không force-push / xóa / đổi tag.

```bash
git fetch origin
git switch main
git pull --ff-only origin main
git switch -c feature/<lane>
```

Thay <lane> bằng tên công việc thực tế. Không chạy các lệnh này trực tiếp trong worktree đang có campaign active. Nếu dùng cùng máy, tạo git worktree riêng để không đổi branch của phiên đang chạy.

## Trước khi gửi PR

1. Nêu giả thuyết, phạm vi module, baseline và metric.
2. Thay đổi nhỏ có thể review; ghi dependency/version/license mới.
3. Thêm test unit, fixtures biên và regression phù hợp.
4. Nếu có performance claim: kèm matched evidence, cấu hình và thất bại.
5. Cập nhật tài liệu trạng thái, nêu rõ giới hạn.
6. PR vào nhánh tích hợp do controller chỉ định. Không tự merge main nếu chưa duyệt.

## Chất lượng code

- Giữ schema/ABI và backward compatibility khi có thể; thay contract phải version hóa.
- C++: rõ ownership/lifetime, RAII, kiểm tra overflow, resource guards và error paths.
- Python: tách controller và hot loops, không tăng overhead vô ích.
- Independent verifier không phụ thuộc logic đúng/sai của engine tạo nghiệm.
- native binary và raw evidence ở workspace private, lưu hash/provenance trong repo theo quy định.

Xem [Team workflow](docs/10_TEAM_WORKFLOW.md) và [Experiment guide](docs/07_EXPERIMENT_GUIDE.md).
