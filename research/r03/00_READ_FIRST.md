# AdaGraph-Nest · R0.3 — Khảo sát chuyên sâu cơ chế và không gian thiết kế

**17/12/2026 | Design exploration (khảo sát thiết kế), bản nghiên cứu nội bộ | Không thực nghiệm solver mới.**

## Định vị

R0.1–R0.2 đã xây dựng mô hình bài toán, khảo sát các họ thuật toán và đưa ra thiết kế lai. Astra phản biện độc lập qua ba giai đoạn; Sol đối chiếu bằng chứng và luật thi. R0.3 tiếp tục mở rộng không gian giải pháp theo yêu cầu của người dùng, trước khi hội tụ kiến trúc R0.4. Không dùng thời hạn đăng ký làm lý do loại các hướng nghiên cứu. Tuy nhiên, định mức xử lý **120 giây/test** trong đề vẫn là một ràng buộc khoa học của bài toán. Đây không phải dự đoán tốc độ làm việc của đội.

Mục tiêu: tìm cơ chế thực sự có thể cải thiện số bộ đầy đủ (complete-kit count), xác định phần có tiền lệ, giả thuyết riêng, giao diện chung, điều kiện thất bại và phép đối chứng. Không xây thêm prototype nhỏ chỉ để tuyên bố tiến độ; không chạy solver, không chốt ngôn ngữ/engine, không chọn module từ một ca thắng. Các paper dưới đây được khảo sát có định hướng, không phải tổng quan hệ thống toàn bộ văn liệu.

## Kết quả quan trọng

1. **Mục tiêu nguyên bộ đã có tiền lệ gần.** Chen & Zhang (2016) xét lợi ích theo nhóm vật phẩm trong knapsack trừu tượng. ElShishtawy, Bennell & Sinha tại EURO 2025 trình bày xếp nguyên cụm chi tiết may mặc vào nhiều miền vải tái chế, với ràng buộc không phân mảnh. Công trình thứ hai mới có abstract hội nghị; phải tìm bản đầy đủ. Không nhận là bài toán nguyên bộ đầu tiên. Hợp đồng một tấm chữ nhật, tỉ lệ số lượng q_i, tự do xoay, khe 1 mm và hạn thời gian của đề vẫn là đối tượng cần tối ưu riêng.
2. **Đồ thị ứng viên là prior art mạnh.** Dotted-Board (2013), clique covering MIP (2017), Shadoks (2024), DB-PBBC (10/2026), Mosaic (preprint 10/2026) đã dùng các quan hệ xung đột để tối ưu. Hai công trình gần nhất chỉ ra hai hướng cạnh tranh: bỏ preprocessing clique bằng duyệt cây kiểm tra sớm, hoặc tăng hiệu quả preprocessing bằng phân mảnh hình học và tái sử dụng tile. Đều rời rạc hóa vị trí, không chứng minh tối ưu liên tục trên đề.
3. **Hai lực kéo có thể phối hợp.** Chủ động xây thế xếp có khả năng tiếp tục hoàn thành bộ (construction/pattern); phục hồi bộ thiếu bằng đánh giá khả năng trả lại vật cản (graph/search). Không ép mọi ca phải dùng repair. Cả hai phải vượt đối chứng mạnh có cùng ngân sách.
4. **Giả thuyết nổi bật của R0.3:** thay đếm số vị trí trống theo loại bằng một mô hình cạnh tranh các vị trí khả thi. Xây các clique rời nhau trong đồ thị xung đột vị trí, sau đó dùng max-flow/min-cut để nhận diện thiếu năng lực đáp ứng quota của *tập ứng viên hữu hạn*. Kết quả là cận thư giãn hoặc tín hiệu chọn hành động, không phải chứng nhận vô nghiệm của bài toán liên tục. Tính đúng của lập luận có thể chứng minh trong phạm vi đã nêu; nó liên hệ với b-matching/partition matroid và all-different filtering đã có từ lâu. Tác dụng của việc đưa tín hiệu đó vào construction–repair–controller và mức mới chưa được kiểm chứng.
5. **Góc xoay và HPC:** cận độ dịch chuyển do thay đổi góc cho phép lọc/chia miền ứng viên có kiểm soát; geometry cache theo loại và góc tương đối, AABB/hull/proxy bên trong–bên ngoài và truy vấn không gian có thể giảm chi phí. Không dùng hình xấp xỉ thay checker; không giả định SIMD/GPU luôn có lợi.
6. **Adaptive Intelligence:** controller nên dự báo khả năng hoàn thành bộ trong ngân sách thời gian còn lại, không học điểm số thay thế một cách mù quáng. DR-ALNS, Run2Survive và anytime portfolios là tiền lệ; bắt đầu từ đối chứng rule/static, rồi mới kiểm tra mô hình học nếu có dữ liệu phù hợp.

## Bản đồ tài liệu

| File | Vai trò |
|---|---|
| 01_PROBLEM_AND_PRIOR_ART.md | Hợp đồng bài toán, hậu kiểm P0/P1, các nguồn gần mới và giới hạn claim |
| 02_A_GEOMETRY_F_HPC.md | Trục A và F: hình học, cận góc, dữ liệu, chi phí, kiểm tra |
| 03_B_CONSTRUCTION_PATTERNS.md | Trục B: xây dựng, mẫu lặp, quota, frontier và cạnh tranh |
| 04_C_GRAPH_D_OPTIMIZATION.md | Trục C và D: đồ thị trạng thái, đếm blocker, max-flow, tìm kiếm/tái bố trí |
| 05_E_ADAPTIVE_INTELLIGENCE.md | Trục E: bài toán quyết định, tín hiệu, học và ngân sách |
| 06_INTERACTION_AND_ARCHITECTURE_OPTIONS.md | Ma trận đủ 15 cặp, các tổ hợp lớn cạnh tranh và điểm chung |
| 07_EVIDENCE_PLAN_AND_REGISTRATION.md | Các phép kiểm tiền kiến trúc, protocol trên PC, liên kết với S1 |
| 08_SOURCE_REGISTER.md | Danh mục nguồn, phạm vi truy xuất, truy vấn và khoảng trống |
| CLAIM_LEDGER.csv | Luận điểm chủ đạo, nguồn và mức kiểm chứng |

Đọc 01 trước, rồi 02–05 theo quan tâm. 06–07 là đầu vào cho R0.4. R0.3 thu được giả thuyết và phương án, không phải một thiết kế đã được duyệt. Mã nguồn P0/P1, main và các nhánh R0.1/R0.2 không thay đổi. Nhà phát triển chưa chuyển sang môi trường PC; GitHub Actions chỉ có thể xác nhận được các điều nó thực sự kiểm thử. Không phát hành công khai bản ý tưởng này nếu chưa thống nhất về thời điểm công bố trước cuộc thi.

## Phân loại mức căn cứ

- **SOURCE_CHECKED**: đối chiếu đoạn nguồn trực tiếp; có phạm vi trong register.
- **ABSTRACT_ONLY**: chỉ abstract/preview, không đủ cho chi tiết cơ chế chưa được nhìn thấy.
- **DERIVED**: lập luận toán học của nhóm, có giả thiết và phạm vi.
- **HYPOTHESIS**: phương án cần falsification (kiểm chứng bác bỏ) trên PC.
- **HISTORICAL**: số liệu từ pilot đã kiểm toán; không phải kết quả vòng này.
- **NOT_RUN / UNVERIFIED**: chưa thực hiện/chưa truy cập được nguồn; không được coi như thất bại thuật toán.

Nguồn nội bộ đã dùng: R0.1/R0.2 source snapshots; bản Astra A/B/C & source registry; memo Sol Cross Review 17/12/2026; văn bản đề/thể lệ do người dùng cung cấp. Không đưa tệp BTC, ZIP Astra, dữ liệu train hay mã bên thứ ba vào bản nghiên cứu.
