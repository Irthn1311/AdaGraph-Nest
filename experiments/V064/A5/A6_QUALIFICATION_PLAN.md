# Qualification A6

1. Xác minh checker, orientation, clearance, quota, scale WA, cách phạt, sandbox tài nguyên, I/O, quy tắc thời gian và quyền dùng các backend với ban tổ chức. Lưu phiên bản và provenance của checker nếu được cấp. Dùng bản R0.7 hiện hành cho regression độc lập.
2. Chốt primary và fallback từ fresh 120 giây ghép cặp. Bao gồm cả failure penalty, phân bố theo seed, nhóm hình học và controlled replay. [Bảng cấu hình](FINAL_CANDIDATE_REGISTER.md)
3. Khóa commit, CLI, DLL và executable, version parser, seed, giới hạn bộ nhớ, physical core class, manifest và scoring. Kiểm reproducibility sau khi build mới trên Windows. Cấu hình offline cần giữ được incumbent và quyền fallback khi thiếu backend.
4. Chạy qualification trên holdout độc lập đã khóa, ghi complete-kit count, WA, timing, cleanup, tài nguyên, paired wins/ties/losses và phân bố theo nhóm. Holdout chỉ được mở sau khi khóa cấu hình và tiêu chí lựa chọn.
5. Thực hiện full1000 cho các cấu hình đã khóa sau qualification stage. Lịch throughput và lượt controlled phải có profile riêng. Giữ design ghép cặp và thu cả lỗi, rồi báo cáo WA tổng kèm cận chứng nhận và BKS.
6. Đóng bằng chứng với source và bảng điểm công khai theo tên input chính thức. Giữ raw input, candidate, binary hạn chế phân phối và holdout chưa công bố ở kho private. BKS phục vụ nghiên cứu.
