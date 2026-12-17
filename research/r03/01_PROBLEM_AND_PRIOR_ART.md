# 01 — Điểm neo bài toán và đối chiếu nghiên cứu gần

## 1. Bài toán xác định bằng quota, không phải diện tích từng mảnh

Tấm S có L=6000, W=1500 mm. Với m loại mảnh, mỗi bộ cần q_i bản sao loại i, hình gốc P_i (đa giác hoặc đĩa tròn); a_i là diện tích của hình gốc. Một tư thế là phép xoay và tịnh tiến giữ hướng, không được phản chiếu. Các hình phải nằm trong tấm, mọi cặp cách nhau ít nhất 1 mm; tường được chạm. Đề chính thức nêu tolerance ε=10^-6 mm cho các phép kiểm đã quy định. Đa giác đầu ra được khớp rigid transform (biến đổi cứng) về đỉnh gốc trước kiểm vị trí và khe. Ưu tiên giữ biên an toàn có kiểm soát, không tự áp thêm khe tường. Một bộ tối đa 30 loại, tổng tối đa 40 mảnh. Không có ràng buộc các mảnh cùng set_id nằm gần nhau.

Với một **tập các mảnh cùng khả thi về hình học**, c_i là số bản sao hợp lệ loại i. Số bộ tối đa có thể trích ra:

    b(c) = min_i floor(c_i / q_i).
    A_kit = Σ_i q_i a_i.
    WA = L W - b A_kit.

Suy ra xóa các mảnh dư không làm giảm b và không gây va chạm mới. Có thể gán set_id sau khi lấy đúng b q_i mảnh mỗi loại. Điều này không áp dụng trực tiếp cho tập còn overlap: c_i trên working state (trạng thái tìm kiếm) chỉ là tentative count (đếm tạm).

Ví dụ q=(2,1,1), c=(6,2,3) có b=2. Thêm mảnh loại 1 không cho thêm điểm; thêm đúng một mảnh loại 2 cho b=3. Với target k=3, d=(0,1,0). Nếu giải phóng một vật cản loại 3 đang cần, d mới thành (0,1,1) trừ khi đã đặt lại. Vì thế việc chèn mảnh không độc lập với việc phục hồi mảnh bị đẩy đi.

### Phân tầng chứng nhận
- Certified incumbent (nghiệm khả thi tốt nhất được kiểm): original geometry, byte JSON hợp lệ, số bộ được chứng nhận bằng validator nội bộ; chính thức vẫn do checker BTC.
- Working layout (bố trí đang tìm): có thể thiếu quota, dư, hoặc đang va chạm; phân loại rõ.
- Finite candidate pool (tập tư thế hữu hạn): tối ưu/tính cận trong pool không chứng minh điều gì về nghiệm ở ngoài pool.
- Feasibility F(k) theo mục tiêu k bộ là đơn điệu: nghiệm k suy ra nghiệm k-1. Heuristic thất bại chỉ là UNKNOWN, không được biến thành infeasible để binary search loại k lớn hơn.
- Giới hạn 120 s/test, offline, tie WA <0,01 mm² rồi runtime. Chưa có checker chính thức hoặc xác nhận cách tính tài nguyên. Ghi A_kit, WA mm², set count và thời gian; không thay bằng occupancy từng mảnh.

## 2. Những gì đã biết từ P0/P1 — không biến pilot thành kết luận

Đây là kết quả HISTORICAL từ 12 mẫu train tái sử dụng. Không có chạy mới.

| Nhánh lịch sử | Tổng số bộ |
|---|---:|
| P0 greedy | 184 |
| P0 portfolio | 193 |
| B1 = P0 + Sparrow | 208 |
| G = B1 + graph augmentation | 209 |
| E = B1 + thời gian tìm thêm bằng Sparrow | 209 |

G có WA tổng 29,851061 m², E 30,089326 m², khác 0,238265 m²; 1 thắng/10 hòa/1 thua. Bỏ ca 017 làm dấu khác biệt đảo chiều. Thời gian không cân bằng; 5 lần E child timeout vẫn giữ incumbent. Kết luận: có động cơ tìm hiểu repair nhưng chưa chứng minh vượt tăng search budget. Ca 017 đạt 13 bộ cả bằng single admission và joint admission; single có thể giải phóng tối đa 2 blockers. Không đủ bằng chứng rằng joint là thiết yếu, cũng không đủ bằng chứng loại graph.

Kiểm toán 47 raw strong: 9 raw đã fit b cuối tạo 19/22 fill calls, 36,2125 s (88,9% **thời gian fill** chứ không phải toàn solver). Một lưu ý quan trọng: b cuối là nhãn hồi cứu, không có tại thời điểm quyết định. Phải dùng b contemporaneous; việc lọc raw đủ b không đồng nghĩa loại mọi tác vụ từ b (có thể xây thêm nguyên bộ).

Hai biên y kiểm toán nhỏ nhất ≈0,54 mm, cho thấy có khả năng backend nới khe ở tường không đúng bài toán. Chỉ khẳng định miền tìm kiếm có biên dư ở các raw đã quan sát, chưa có bằng chứng gain khi sửa. Cần kiểm đúng binary, frame, transform và round-trip. Không lấy ảnh hoặc mô tả API thay phép kiểm.

Cận nửa khe đã kiểm toán toán học trong memo Sol: dùng r=g/2, chu vi convex hull p_i, tổng A'=Σ q_i(a_i+r p_i+πr²). Cận U_H=floor((LW+2r(L+W)+πr²)/A'). Đây là cận lý tưởng bảo thủ nhờ area offset và disjoint interiors. Với checker tolerance cần nới tấm và điều chỉnh r, tính cận làm tròn theo chiều an toàn. 4/12 hạ cận trên một bộ, chưa ca nào incumbent G chạm cận mới. Không tuyên bố tăng tốc.

## 3. Các nguồn gần từ R0.3 làm thay đổi cách định vị

| Nguồn | Điểm đã đối chiếu | Khác đề / ý nghĩa |
|---|---|---|
| [S01] Chen & Zhang, STACS 2016 | Giá trị gắn với cả nhóm; tất cả vật phẩm của nhóm phải được chọn | Knapsack trọng lượng, nhiều túi, không hình học 2D. "Lợi ích nguyên nhóm" có tiền lệ |
| [S02] ElShishtawy et al., EURO 2025 | Abstract: cụm chi tiết may mặc không phân mảnh; chọn bin/cluster bằng LP, đặt hình và tối ưu lại | Nhiều tấm vải bất quy tắc + strip dự phòng; chưa có bài đầy đủ. Nguồn gần về cấu trúc nguyên bộ, không suy thuật toán cụ thể hay điểm |
| [S03] Xu et al., 2020; [S04] cut scheduling 2007 | Planning số lượng và nhu cầu quần áo ở mức order/lay | Khác bố trí từng pose trên một tấm |
| [S05] Nielsen et al. 2007/technical report | Xếp chu kỳ cho tập shapes; nới vách giả giữa chu kỳ | Không độc quyền motif, tính lại biên cho tấm hữu hạn |
| [S06] Del Valle et al. 2012 | NFP, GRASP, ghép vào hộp rồi xếp, column generation cho cutting stock | Tách mẫu và master demand có tiền lệ; không phải chứng minh mật độ tốt trên tấm này |
| [S07] Toledo et al. 2013, [S08] Rodrigues & Toledo 2017 | Biến theo loại/vị trí trên lưới; gom các cặp xung đột bằng clique constraints | Hữu hạn; đặt theo lưới, overhead dựng model |
| [S09] Delorme & Oliveira, preprint 10/2026 | Mosaic: phân vùng hình học theo tập ứng viên phủ, clique, tile 1×1 tái sử dụng | Dotted-board, giới hạn thời gian thực nghiệm chính 3600 s không gồm preprocessing; không dùng số đó dự báo 120s |
| [S10] Lastra-Díaz & Ortuño, 10/2026 | DB-PBBC: branch-and-bound-and-check, dùng inverse conflict graph, forward-checking; đối chiếu cả model-build, nhận hạn chế heuristic khả thi ở ca lớn | Chính xác trên lưới hữu hạn, kể cả biến thể góc rời rạc; có thể chuyển giao pruning nhỏ |
| [S11] Shadoks 2024 | Các pose là đỉnh, xung đột hình học và quota tạo ràng buộc; fill/dig | Chỉ tịnh tiến nguyên, objective tổng value |
| [S12] Wang et al. 2026 | Abstract: LNS nhiều bin, ghép best-fit + round robin, cấu hình từ initial solution, overlap minimization trong bin | Góc giới hạn, số bin là objective; chưa đọc đầy đủ operators |
| [S13] Gomes & Oliveira 2006 | SA + LP tách va chạm và compaction; có biến slack | Phương pháp khai thác quan hệ NFP ở cấu hình cục bộ, không giải toàn miền xoay tự do |
| [S20] Reijnen et al. 2024; [S21] Schede & Tierney 2026 | Control operator, severity và acceptance; portfolio cho cutoff | Điều phối solver có tiền lệ, cần đo khả năng transfer |
| [S32] Fomin et al. 2026; [S33] Régin 1994 | Stable sets với partition matroid, lọc all-different bằng matching | Mô hình quota/slot-relaxation có nền tảng đã biết; đánh giá transfer, không claim max-flow mới |
| [S27] GeoNest 2026 | Abstract trực tiếp: target thất bại, pocket, pose giải thích, blocker và fixed-item repair chọn bằng graph policy | Container tròn, lợi ích area, chi tiết GNN/multi-admission từ chỉ mục chưa xem PDF gốc; không lấy gain công bố làm đối chứng của ta |

## 4. Định vị vấn đề khoa học

Bài toán của dự án có tổ hợp ràng buộc cụ thể; không đủ để claim "lần đầu có complete-kit nesting", "lần đầu ghép graph và tối ưu hình học", "lần đầu học chọn thuật toán" hoặc "lần đầu khai thác motif". Những nhận định này bị prior art trực tiếp/gián tiếp thách thức.

Câu hỏi nghiên cứu **HYPOTHESIS**: khi chuyển từ lợi ích theo mảnh sang lợi ích không cộng được của bộ đầy đủ, có thể dùng tín hiệu năng lực đáp ứng quota và cạnh tranh vị trí để cải thiện đồng thời tạo bố trí, sửa thiếu bộ, phân bổ thời gian hay không? Tách tác dụng của hình học, dữ liệu, candidate generator và quyết định chiến lược. Đo so với các engine mạnh và phiên bản đã có quota, không đặt baseline không hiểu đề.

R0.3 mở rộng G2/G3 trong memo cross review thay vì phủ định Astra: giữ mọi hướng có giả thuyết đo được, xác định khi nào thực sự dùng. Một đối chứng phi đồ thị thắng là kết quả có giá trị, kể cả khi thay đổi tên module. Không cần chốt một engine tại giai đoạn khảo sát. Điều kiện bản dự thi và phần phát triển tại chung kết cần làm rõ với BTC; giữ source, license và kê khai AI minh bạch.
