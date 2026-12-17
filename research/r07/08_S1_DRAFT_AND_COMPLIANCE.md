# 08 — S1 dự thảo nội dung (chưa nộp)
Mục đích chuẩn bị đăng ký song song R07, không dự đoán kết quả thi. Đây là nội dung A2/B1–B6, chưa điền thông tin cá nhân, chưa chuyển vào Word chính thức hoặc đăng ký. Nguồn là đề, mẫu S1 & thể lệ bản đã nhận; lịch/điều kiện có thể đổi, kiểm BTC trước nộp.
## A1–A2
Tên nhóm: [chủ dự án xác nhận].
Tên VN đề xuất: **AdaGraph-Nest: Hệ thống tối ưu sơ đồ cắt vải theo bộ rập dựa trên hình học tính toán và điều phối tìm kiếm thích nghi**.
English: **AdaGraph-Nest: Geometry-Aware Adaptive Optimization for Complete-Kit Irregular Nesting**.
A3/A5: chủ dự án điền nhóm trưởng/thành viên theo mẫu; không đoán tên, MSSV, email.
## B1. Tổng quan tình hình nghiên cứu
Bài toán xếp mảnh rập bất quy tắc liên quan hình học tính toán, tối ưu tổ hợp/xoay liên tục. Các tiếp cận No-Fit Polygon/Bottom-Left Fill tìm vị trí tiếp xúc; Dotted-Board và mô hình xung đột tối ưu miền vị trí hữu hạn; tối ưu liên tục/lai khai thác góc quay và cải thiện sơ đồ bằng dịch chuyển, xoay, nén [1–5]. Những cách tiếp cận có trade-off độ phủ miền liên tục, chi phí va chạm và khả năng tìm nghiệm trong hạn thời gian. Điều phối toán tử thích nghi đã được nghiên cứu cho các bài toán tối ưu khác [6], cần kiểm chứng riêng cho đề này.
Đề thi tối đa số bộ rập hoàn chỉnh, đúng số lượng từng loại, khe cắt và tọa độ gốc. Sơ đồ diện tích lấp đầy cao nhưng thiếu một loại có thể có ít bộ. Vì vậy điều phối theo đích số bộ, tái sử dụng trạng thái và cải thiện nghiệm mà vẫn bảo toàn tính hợp lệ là trọng tâm. Chưa khảo sát hệ thống văn liệu trong nước để so sánh mức độ quốc gia; không bịa công trình hoặc tuyên bố chưa ai nghiên cứu.
## B2. Ý tưởng, tính cấp thiết/tính mới
Đề xuất hệ thống nhiều chiến lược tìm kiếm dùng chung mô hình hình học và bộ kiểm định độc lập. Lựa chọn/kết hợp dựng tiếp xúc, mẫu ghép mềm, giải toàn cục, nén dải, sửa theo xung đột/quota. Nhắm số bộ thay vì chỉ tăng diện tích lấp đầy. Lưu/chuyển trạng thái khi tăng đích, thử sửa hoặc giải mới theo ngân sách. Đồ thị/luồng đánh giá khả năng hoàn thiện trong miền hữu hạn; bộ điều phối thích nghi lựa chọn theo trạng thái và chi phí, không yêu cầu học bắt buộc. Đóng góp dự kiến là tích hợp mục tiêu bộ rập, reuse, kiểm định và lựa chọn có đối chứng, không tuyên bố NFP/flow/motif/LNS/portfolio tự thân mới.
Giá trị kỳ vọng là tăng bộ trên một tấm, giảm vải dư, sơ đồ kiểm chứng được, hỗ trợ người vận hành xem số bộ/lỗi. Chưa đo tiết kiệm sản xuất hay bộ test chính thức, cần thực nghiệm.
## B3. Kết quả sơ khởi
12 đầu vào huấn luyện khám phá: P0 portfolio 193 bộ, P1 B1 208, graph-style repair và extra strip retry đều 209. Tổng WA ~35.9201,30.3697,29.8511,30.0893 m² tương ứng (cộng qua 12 test). Chưa ngang ngân sách đầu cuối; chênh giữa hai nhánh phụ thuộc ca; không tuyên bố graph thắng, R07 đã thực hiện hay nghiệm tối ưu. R06 kiểm 12 JSON trùng nội dung nguồn, 34 chứng cứ không thể đưa nguyên bố trí vượt khổ vào tấm chỉ bằng dời/xoay chung, không bác đích số bộ. Đây là cơ sở câu hỏi nghiên cứu, không thành tích cuối.
## B4. Tài liệu tham khảo đã trích (kế thừa register, bibliographic kiểm trước nộp)
1. Dowsland, Vaid & Dowsland (2002), An algorithm for polygon placement using a bottom-left strategy, European Journal of Operational Research. DOI 10.1016/S0377-2217(02)00131-5 (summary).
2. Toledo, Carravilla, Ribeiro, Oliveira & Gomes (2013), The Dotted-Board Model: A new MIP model for nesting irregular shapes, International Journal of Production Economics. DOI 10.1016/j.ijpe.2013.04.009 (abstract và đối chiếu văn liệu).
3. Gomes & Oliveira (2006), Solving Irregular Strip Packing problems by hybridising simulated annealing and linear programming, European Journal of Operational Research. DOI 10.1016/j.ejor.2004.09.008 (separation LP).
4. da Fonseca & Gérard (2024), Shadoks Approach to Knapsack Polygonal Packing, SoCG. DOI 10.4230/LIPIcs.SoCG.2024.84 (graph/quota, integer translations).
5. Gardeyn, Vanden Berghe & Wauters, Decoupling Geometry from Optimization in 2D Irregular Cutting and Packing Problems, arXiv:2508.08341 (2025 accepted manuscript). DOI 10.1287/ijoc.2024.1025 (tách geometry/optimization).
6. Reijnen, Zhang, Lau & Bukhsh (2024), Online Control of Adaptive Large Neighborhood Search Using Deep Reinforcement Learning, ICAPS (operator control, bài toán khác).
Register R03 chi tiết; GeoNest chỉ secondary/abstract, không trích numerical claim. Thêm nguồn trong nước nếu khảo sát xác thực, không tự bịa.
## B5.1 Mục tiêu
Solver từ JSON gốc, tìm nhiều bộ hoàn chỉnh trong ngân sách đề, bảo toàn khe dao, biên, xoay/dời và output JSON. Đánh giá so với bộ giải mạnh cùng điều kiện hợp lệ, WA, thời gian, tài nguyên. Định lượng reuse/graph/pattern/adaptive tùy bằng chứng, không bắt mọi thành phần thắng.
## B5.2 Nội dung
1. Chuẩn hóa dữ liệu, polygon/circle, geometry filter, reference verifier và checker parity.
2. Xây chiến lược tìm nghiệm theo bộ: contact/motif, direct/strip/continuous, local/finite graph/quota, reuse. So standalone với tích hợp.
3. Điều phối thích nghi & hiệu năng: static/rule/learned tùy bằng chứng, masks, deadline, CPU/RAM, kiểm nghiệm trễ.
4. Thực nghiệm và sản phẩm: dataset đề/synthetic hợp lệ, dev/heldout, ngang ngân sách, ghi lỗi; viewer sơ đồ, số bộ, WA và trạng thái kiểm định, demo.
## B6. Sản phẩm dự kiến
01 hệ thống solver AdaGraph-Nest offline, nhận JSON và xuất JSON tọa độ theo đề; 01 công cụ hiển thị/kiểm tra phân tích sơ đồ; 01 bộ tài liệu cài đặt, thuật toán, báo cáo thực nghiệm, khai báo nguồn. AI thích nghi là hướng nghiên cứu tùy kết quả, chưa huấn luyện model. Phát triển thêm cuối theo yêu cầu công bố sau.
## Compliance & registration
Bản thể lệ đã nhận: đăng ký 20/12/2026 23:59 VN, kiểm lại BTC. Điều 9 mã trước cuộc thi có điều kiện công khai/khai báo, final repo mới và mã trong thời gian thi, kế thừa + phát triển; cần BTC làm rõ cách áp dụng vòng loại/reuse. Điều 10 AI phát triển được phép với khai báo tên/phạm vi/mục đích; đội hiểu code. Điều 11 dữ liệu/giấy phép; 12 hồ sơ/slide/demo; 15/16 jury score khác WA; 22 quyền bên thứ ba; 32 vi phạm. Tóm tắt văn bản đã cung cấp, không tư vấn pháp lý hoặc xác nhận hiện hành. 
Hỏi BTC: (1) nguyên external solver core được không, khai báo/preexisting/final repo? (2) checker, invocation/caps/threads, sink, invalid-set/test, tie? (3) data/license/quyền phân phối binary/mô hình offline? (4) hồ sơ S1, deadline mới? (5) yêu cầu thêm final/phần tự làm? 
Inventory dependency URL/tag/license/usage/modifications/declarations, AI usage register thiết kế/phản biện/code/test, initial/final commit provenance & hashes. Không khai sai code viết tay. Chưa đăng ký/nộp/chốt thông tin.
