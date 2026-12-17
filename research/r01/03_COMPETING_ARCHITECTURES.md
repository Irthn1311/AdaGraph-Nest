# 03 — Cạnh tranh giữa các kiến trúc

| Họ / arm | Cơ chế | Điểm mạnh | Điểm yếu trong bài thi | Vai trò |
|---|---|---|---|---|
| B0 MaxRects/greedy | AABB, nhiều ordering | incumbent nhanh | lãng phí khoảng rỗng lõm | fallback |
| B0+ contact builder | NFP/contact hoặc sampling + kiểm khoảng cách | tận dụng hình thật, warm start | chất lượng nhạy order | đối chứng motif |
| B1 adapted Sparrow | n*q, variable-strip/global separation | baseline toàn cục mạnh | không trực tiếp khai thác deficit/set; overhead, f32/gap adapter | baseline bắt buộc nếu được phép |
| B1F fixed-sheet separation | n+1 target trong C, va chạm cho phép khi search | không phí công minimize dư chiều dài | cần API/pin hoặc backend native | đối chứng chính sau kiểm source |
| B2 repeated pattern | pair/cluster/lattice | reuse shape, scale theo type | rigid motif có thể khóa solution, boundary loss | hypothesis H2 |
| B3 repair | direct, single ejection, joint-LNS | cứu layout thiếu ít | nhiều pose, bẫy cục bộ, overhead graph | hypothesis H1 |
| B4 exact small | finite pose conflict + CP/MIP | local oracle/consistency | không phủ continuum | chọn lọc, không lõi |
| B5 learned policy | GNN, transformer, RL, imitation | prior ghép/góc/chọn neighborhood | generalization/training và inference | chỉ sau signal |
| B6 full hybrid | shared state + budgeted portfolio | dùng arm phù hợp pha | engineering overhead, credit assignment | ứng viên cuối |

## Ba thiết kế cần so sánh
**A — Global-first.** Dùng solver global tạo n tốt, sau đó thử n+1 từ incumbent hoặc layout oversize, repair nếu gần khả thi. Ưu: giảm rủi ro mất chất lượng do heuristic khởi tạo; dễ so thêm thời gian global. Nhược: không khai thác repeated motif sớm, nhiều cuộc gọi solver có thể tốn startup.

**B — Pattern-first.** Tạo catalogue motif nhiều type từ geometry, mở rộng theo demand; đặt motif linh hoạt, phá motif khi cần. Sau đó global separation để làm mịn và repair phần dư. Ưu: có thể tiết kiệm rất nhiều cho instance có số bản sao/type cao. Nhược: pattern có thể không phù hợp biên, mix demand hoặc xoay tự do; không được làm hard constraint.

**C — Joint multi-scale search (đề xuất v0.1).** Một incumbent store, pool proposal, geometry contract và controller. A và B trở thành các operator trong cùng solver; dùng global làm backbone và motif/repair như tùy chọn. Không chạy mọi arm mọi lúc; cheap signal chọn arm và fallback. Nếu một arm không có marginal utility thì bỏ, không giữ chỉ vì kiến trúc đẹp. Đây là thiết kế mở, chưa phải kết luận C thắng A/B.

## Adapter ngoài không phải đóng góp duy nhất
Nếu Sparrow/Jagua được cho phép, pin đúng version, không tái tạo một solver mạnh từ đầu vô ích; nghiên cứu mục tiêu đúng hơn, warm start, motif, targeted repair và điều phối. Nếu cấm: tự hiện thực baseline bằng geometry kernel được phép, AABB/signed penalty, local search + construction. Không coi hai engine khác bản/precision là cùng một baseline. Lợi ích của optimizer phải tách riêng lợi ích tốc độ kernel.
## Quyết định thử
So A/B/C dưới cùng deadline, compute, seed schedule; mỗi arm chạy trên cùng dữ liệu. Kiểm graph chỉ khi B1F/direct/single và random neighborhood đều có đối chứng. Nếu C không thắng baseline mạnh trên held-out, thi bằng phương án đơn giản tốt nhất, giữ hypothesis cho nghiên cứu dài hạn. Không so sánh con số paper vì khác mục tiêu và giới hạn thời gian.
