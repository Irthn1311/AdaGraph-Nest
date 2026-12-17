# Điều lệ nghiên cứu và tái sử dụng

## 1. Nguyên tắc của chủ dự án (R0.4)
1. **Bác bỏ một giả thuyết không đồng nghĩa với bác bỏ toàn bộ hướng nghiên cứu.**
2. Tính mới không nhất thiết đòi hỏi mọi thành phần của thuật toán đều chưa từng xuất hiện.
3. Khi tìm được một đối chứng mạnh hơn, hãy xem xét tận dụng nó, thay vì chỉ xem nó là lý do dừng nghiên cứu.
4. Luôn định kỳ quay lại thiết kế ban đầu để xem chúng ta có vô tình bỏ sót thành phần nào không.
5. Phân biệt giai đoạn khám phá, kiểm chứng và công bố. Không lấy toàn bộ tiêu chuẩn công bố áp đặt ngay từ giai đoạn khám phá.
6. Không cố cứu một thuật toán bằng mọi giá, nhưng cũng không từ bỏ khi bằng chứng chưa đủ để bác bỏ nó.

Đây là các nguyên tắc của dự án, áp dụng cho mọi R0.x, thiết kế implementation và prompt giao cho coding agent sau này. Không dùng chúng để hạ chuẩn hợp lệ, che kết quả âm hay bỏ qua đối chứng.

## 2. Ràng buộc mục tiêu đúng cấp
- Cấp 0: hợp lệ về hình học, số lượng bộ, schema input/output, tài nguyên, thời hạn và quy định.
- Cấp 1: số bộ hoàn chỉnh n; với mỗi instance cố định, giảm WA tương đương tăng n. So sánh qua nhiều instance theo cách tính WA chính thức, không chỉ tổng n.
- Cấp 2: thời gian theo luật tie-break, khả năng đáp ứng ổn định; giá trị thực tiễn.
- Cấp 3: điểm kỹ thuật và AI, tính sáng tạo của giải pháp, sản phẩm/demo, khả năng giải thích.
- Cấp 4: câu hỏi khoa học phụ: cơ chế nào đóng góp, kết quả có chuyển miền, có thể tái lập hay không. Không biến cấp này thành điều kiện loại bỏ sớm ở cấp 1.

Nguồn: thể lệ Điều 15, đề thi và phụ lục chấm điểm trong bộ tài liệu cung cấp 17-12-2026. Điểm: sáng tạo 20, kỹ thuật/AI 25, khả thi/giá trị 20, sản phẩm/demo 15, thuyết trình/phản biện 10, AI trách nhiệm/tuân thủ 10. **Không có tiêu chí yêu cầu mỗi thành phần phải độc lập hoàn toàn về novelty.** Vẫn cần trung thực về đóng góp.

## 3. Tận dụng prior art có hệ thống
| Quan sát | Cách xử lý thay vì chỉ bác bỏ |
|---|---|
| Đối chứng mạnh hơn ở cùng ngân sách | Đưa thành engine chính hoặc incumbent provider, đo phần giá trị cộng thêm của engine cũ. |
| Một kỹ thuật đã có công bố | Tái sử dụng nếu phù hợp; ghi nguồn, tái hiện semantics, license, khả năng tích hợp. Không gắn nhãn phát minh. |
| Cơ chế standalone kém | Kiểm tra hiệu quả tại đúng trạng thái: khởi tạo, khi thiếu quota, khi bế tắc, khi cần chứng nhận. |
| Tương tác giữa hai cơ chế âm | Tách hiệu ứng do chi phí, representation, pool hay chính giả thuyết. Thử tách lane hoặc chuyển điều kiện kích hoạt. |
| Nghiệm tốt nhưng tốn thời gian | Giữ làm offline reference, tìm cơ chế chọn gọi, reuse state, phiên bản giới hạn ngân sách. |
| Bằng chứng hình học sai | Khóa đường xuất nghiệm; sửa kernel hoặc chứng minh lại. Không nới invariant vì lợi ích điểm. |

Ba kiểu reuse: (i) **lý thuyết**: mô hình hóa, định lý, cách chọn ứng viên; (ii) **implementation**: thư viện/engine có license tương thích, version, patch và ghi nguồn; (iii) **kết quả**: warm start từ một solver trong cùng invocation, không nhúng đáp án theo test. Có thể dùng mạnh hơn làm chuẩn và làm thành phần; khi đánh giá incremental phải có chính engine mạnh ấy standalone ở cùng ngân sách.

Sparrow, PackingSolver, mô hình dotted-board, matching, clique cover, large neighborhood search (tìm kiếm lân cận lớn) là prior art theo sổ nguồn R0.3. Không mặc định tất cả package/phiên bản/backend hỗ trợ đúng đề. Chọn engine sau audit semantics, license, offline build; ưu tiên reuse đúng thay vì dựng lại vì danh nghĩa novelty.

## 4. Phân kỳ bằng chứng
| Giai đoạn | Câu hỏi | Kỷ luật tối thiểu |
|---|---|---|
| EXPLORE | Có tín hiệu đáng theo? Có counterexample? | Thử nghiệm nhanh, ghi input/config/seed/chi phí; proxy và toy được phép, ghi rõ phạm vi; không claim thắng. |
| DESIGN | Có hợp đồng và đường tích hợp rõ? | Invariant, nguồn, mô hình hóa, failure mode, giả thuyết và planned ablation. |
| PROBE | Cơ chế hoạt động trong trạng thái nào? | Cùng snapshot hoặc baseline, đối chứng mạnh, budget matched ở mức cần diễn giải; kết quả âm ghi lại. |
| VALIDATED | Kết quả đáng tin phạm vi xác định? | Kiểm độc lập, heldout, budget tương đương, nhiều seed khi stochastic, tái lập và báo chi phí. |
| Công bố/thi | Điều gì thực sự được chứng minh? | Chỉ đưa claim đã có bằng chứng đúng phạm vi, khai báo nguồn/AI; demo không thay kiểm chứng. |

Trạng thái khác: HOLD = thiếu căn cứ hoặc cần redesign, không phải thất bại vĩnh viễn; SUPERSEDED = bị thay bởi cơ chế khác trong thiết kế hiện hành, vẫn có lịch sử; REJECT_SPECIFIC = bác bỏ giả thuyết có định nghĩa; PRODUCT_DISABLED = chưa cho vào judge runtime vì guardrail, chi phí/hợp lệ; NOT_RUN = chưa thử. Không đổi NOT_RUN thành FAIL.

## 5. Quy tắc xem xét lại
Mỗi quyết định có: phạm vi, giả thuyết, bằng chứng/nguồn, lựa chọn thay thế, lý do, điều kiện mở lại. Mở lại khi đổi domain/scale/representation, phát hiện bug, có comparator mạnh hơn có thể tái sử dụng, chi phí giảm đáng kể, hoặc có evidence tương tác chưa thử. Không lặp lại một thử nghiệm chỉ để tìm seed đẹp. Định kỳ rà lại R0.1/2/3: pattern, contact, global, repair, compaction, capacity, decision/HPC vẫn còn vị trí hợp lý; xem 08.

## 6. Tuân thủ cuộc thi
Theo bản thể lệ cung cấp: đọc Điều 9 (repo và phần phát triển mới tại chung kết), Điều 10 (AI hỗ trợ), Điều 22 (nguồn và quyền sử dụng); cần xác nhận với BTC cách tính cho full external solver, artifact trước cuộc thi, invalid layout và protocol chấm. Không suy diễn rằng thư viện mã nguồn mở đồng nghĩa mọi thành phần được tính điểm sáng tạo. Lưu nhật ký:
- Nguồn, commit/version, license/notice, phần sửa đổi và phần do đội làm.
- Công cụ AI, phạm vi, mục đích sử dụng và khả năng giải thích của đội.
- Đường offline, không nhận dịch vụ ngoài lúc chấm, không precompute theo test identity.
- Repo chung kết và feature mới theo đề được công bố; việc này không yêu cầu cắt bỏ thiết kế hiện tại trước đăng ký.

Hạn đăng ký là biến kế hoạch hành chính, không phải luận cứ kỹ thuật rằng một mechanism phải bỏ. Tốc độ coding bằng AI có thể nhanh hơn; thời gian kiểm nghiệm vẫn phải đo và không thể thay bằng giả định.
