# 02 — Cơ sở lý thuyết

## Từ packing sang exact-quota feasibility

Thay vì tối đa profit tùy ý, chọn target k và tìm bố cục đủ k*q_i từng loại. Khi có nghiệm hợp lệ ở k, có thể bỏ nguyên bộ để đạt target thấp hơn. Điều ngược lại không đúng; search miss ở k không chứng minh không thể đạt k hoặc cao hơn.

## Geometry

- Pose (tư thế hình): tịnh tiến và xoay cứng, không phản xạ.
- AABB: hộp bao song song trục; lọc nhanh cặp xa (broadphase), không đủ để xác nhận cặp sát nhau.
- Narrowphase: giao, chứa, khoảng cách chính xác giữa hình thật.
- No-Fit Polygon: biểu diễn miền tịnh tiến gây va chạm khi góc cố định; phải xử lý concavity và clearance đúng.
- Cận area và cận hình học: giới hạn số bộ có bằng chứng; không dùng cận của miền góc hẹp để loại miền continuous.
- Fraction/interval trong verifier tham chiếu giúp kiểm số học ở biên, chi phí có thể cao.

## Search

- Beam search giữ một số node tiềm năng theo score, có thể bỏ nhánh tốt.
- Overlap minimization tìm trạng thái có loss nhỏ rồi repair thành feasible; trạng thái gần feasible không phải nghiệm hợp lệ.
- Iterated Local Search (ILS) perturb/reoptimize để vượt local optimum.
- Large Neighborhood Search (LNS) thay đổi nhóm lớn: destroy và repair; có thể khai thác D4/D5/D6.
- Warm start movable dùng pose cũ như điểm xuất phát, được phép di chuyển; fixed lock khác bản chất.
- Finite graph mô hình hóa xung đột của vị trí ứng viên và nhu cầu quota; UNSAT chỉ là trong miền đã xét.

## Decision intelligence

E0–E4 lựa chọn action từ menu theo feature, lợi ích, chi phí và horizon. Học xác suất tăng bộ không đồng nghĩa solver tự chứng minh khả thi. Đo coverage, censoring, fallback, gain thực; không mặc định policy học tốt hơn static.

## Nguồn để đọc sâu

- [Ma trận paper A1](../experiments/V061/A0-A1/LITERATURE_MECHANISM_MATRIX.md).
- [PackingSolver internals](https://fontanf.github.io/packingsolver/internals/irregular.html), [upstream pin](https://github.com/fontanf/packingsolver/tree/43062ab1acda30b605fb406e0318a6a2eee1dbb0).
- [Gardeyn et al., Sparrow](https://arxiv.org/abs/2509.13329).
- [Umetani et al., guided local search](https://doi.org/10.1111/j.1475-3995.2009.00707.x).
- [Bennell & Oliveira, Geometry of nesting](https://doi.org/10.1016/j.ejor.2006.11.038).

Kết quả literature về strip length/bin count không tự động tương đương objective complete-kit.
