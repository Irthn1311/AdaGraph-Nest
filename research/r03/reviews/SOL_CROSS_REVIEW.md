# AdaGraph-Nest — R0.3 | Phản biện chéo Sol–Astra và quyết định đề xuất
**17/12/2026 · Private decision memo · Chưa triển khai, chưa chạy benchmark mới**

## 0. Phán quyết
Chấp nhận phần lớn định hướng sau phản biện độc lập, nhưng không khóa sớm một engine và không đánh đồng hệ thống nền có interface mở với việc chạy nhiều bộ giải đồng thời. Ưu tiên dự thi đúng hạn và đúng luật, chuẩn bị S1; giữ AdaGraph-Nest là dự án một hệ thống tối ưu số bộ hoàn chỉnh có cơ chế đảm bảo nghiệm, bộ giải chính có thể thay thế và nhánh cứu nghiệm có điều kiện. Không cam kết GNN/RL, đồ thị toàn tấm, joint IP, motif phức tạp hoặc router học. Không tuyên bố hiệu quả, mới học thuật hay khả năng thắng giải trước kiểm chứng. Tên repo không cần đổi. Đây là đề xuất cho người dùng duyệt, chưa sửa GitHub.

## 1. Nguồn và phạm vi
- ASTRA_ABC_REVIEW_FOR_SOL.zip: kiểm đủ sáu file bằng SHA256SUMS.txt, A/B/C + registry + CSV 47 lượt + R0.2 registry. Astra tự báo cáo A được chốt trước B, B trước C; không thể chứng minh độc lập quá trình nội bộ bằng mã băm, nhưng có hồ sơ rõ ràng, các sửa ý kiến có chứng cứ.
- R0.2 commit e31e01402c52209417ff91f0fcf3331467c462a7; lịch sử P0/P1 tại workspace. Không chạy solver, checker, unit test, benchmark hoặc thay đổi code. Mọi phép tính bổ sung là audit bản ghi hoặc mô tả dữ liệu.
- Người dùng gửi 3 văn bản: 01 - Hồ sơ đăng ký IT Hackathon.doc (SHA256 ae7994f2601931d81ee16c2e9b5d937bbfa48edf87fb5a71c772ad0fd6cc1697), 02 - Đề thi IT Hackathon 2026.docx (511ef0f3e1c1ec8619829656599d02dca25207329b795cc5e7af36cc8b0645e0), The_le_cuoc_thi_IT_Hackathon_2026.docx (70df02357140a55676b7565fc13c2180ec1f6d278243a908908b3ea56b082d8a). Đã trích xuất văn bản và bảng; DOC cũ convert sang text. Điều 8 cũng được đối chiếu bản xem trực tuyến. Không phát tán file gốc.
- Đọc lại mã PackingSolver master tại đúng blob Astra dẫn: src/irregular/direct_trigonometry/separator.hpp (e3b7a6a0b2cc4c97a4ff5afbf84b9751a8ab990d), separator.cpp (34d07c42d32d69af36aa04822b9fe788304eed1c), src/irregular/local_search.cpp (e3018bb692547c73e4e7b19e0d96726e01e7c76b), optimize.cpp (8798781deba50ea2c81413cc1d160db8dc6a19c1). Code-level capability không chứng minh binary, performance, mode compatibility hoặc quyền dùng.
- GeoNest và PoT: chưa kiểm lại toàn văn; giữ mức bằng chứng đúng như registry A/B/C. Không dùng indexed abstracts để xác lập chi tiết multi-admission hoặc kết quả ablation.

## 2. Sửa lại chiến lược cuộc thi từ nguồn trực tiếp
Đề thi vòng loại: tối đa số bộ hợp lệ trên 6000×1500 mm, tổng WA=9e6−nA_set, tối đa 120s/test theo phần chấm, xoay tùy ý không lật, khe 1 mm giữa vật, tường được chạm, đa giác và đĩa. Test lỗi/quá hạn WA=9e6; mô tả checker còn nói bỏ riêng bộ lỗi; áp bảo thủ, hỏi BTC. Dùng thư viện hình học được phép; không network khi chạy, không test identity → layout dựng sẵn. Checker được đề nói công bố trên web; chưa có bản kiểm thử/parity. Bên cạnh điểm kỹ thuật, thể lệ Điều 15 chấm 20 sáng tạo, 25 kỹ thuật/AI, 20 khả thi/giá trị, 15 sản phẩm/demo, 10 trình bày/phản biện, 10 AI trách nhiệm/tuân thủ; Điều 16 tiêu chí hòa khác đề. Không thấy phép quy đổi giữa hai thang.

| Mốc dự kiến Điều 8 | Công việc |
|---|---|
| 20/12 23:59 VN | Hết đăng ký trực tuyến; S1 proposal theo Điều 7; phải hỏi chính xác sản phẩm/tệp sơ loại cần nộp. |
| 21/12 | Chấm sơ bộ, tối đa 10 đội. |
| 22/12 | Công bố danh sách. |
| 26/12 08:00 | Khai mạc và công bố đề chung kết. |
| 26/12 09:00–27/12 11:00 | Thi phát triển thêm (dự kiến). |
| 27/12 trước 11:15 | Nộp hồ sơ Điều 12 (dự kiến), repo, README, slide ≤12 trang, video ≤3 phút. |
| 27/12 13:00 | Pitch 5 phút + phản biện 3 phút theo Điều 12. |
| 27/12 14:30 | Trao giải. |
Lịch có thể thay đổi. Điều 6 đội 3–5 thành viên, 1 trưởng đội; điều kiện Điều 5. Không tự điền thông tin người dùng hoặc đăng ký.

Điều 9 có hai điều kiện đồng thời: kế thừa sản phẩm vòng loại và phát triển thêm trong 24+ giờ, repo mới sau công bố đề + cấp quyền đọc BTC, khuyến nghị commit mỗi 2 giờ; mã của đội đã có trước phải công khai trước khai mạc và khai đầy đủ, **phần đó không tính điểm sáng tạo/kỹ thuật**. Thư viện/framework/mô hình/API công khai và OSS đúng license được phép nhưng cần BTC xác nhận việc tích hợp bộ giải hoàn chỉnh/đóng gói binary và cách phân định phần kế thừa. Điều 10 cho AI hỗ trợ phát triển có kê khai tên/phạm vi/mục đích; đội phải hiểu và chịu trách nhiệm, không đưa dữ liệu bí mật/PII người khác vào AI ngoài khi chưa được phép. Điều 22 khai nguồn và giấy phép. Không tự suy rằng dùng AI runtime bắt buộc. Hồ sơ phải trung thực về Sol/Astra, Codex nếu dùng và code có sẵn. Không nhờ người ngoài viết code. Người dùng cần liên hệ BTC, không gửi thay.

Mẫu S1 cụ thể A1 tên nhóm, A2 tên Việt/Anh, A3/A5 thông tin nhóm; B1 tổng quan trong/ngoài nước, B2 ý tưởng/cấp thiết/tính mới, B3 sơ khởi, B4 nguồn tham khảo thật đã trích, B5 mục tiêu/nội dung/phương pháp, B6 sản phẩm. Tài liệu chính thức và S1 đều nhấn chất lượng sản phẩm vòng loại; không giả định chỉ cần nộp ý tưởng hoặc chỉ cần solver chạy. Ưu tiên proposal + xác nhận hồ sơ thực tế ngay, không làm thêm vòng review dài.

## 3. Kiểm toán độc lập của Sol đối với Astra C
Đã tự ghép 47 raw strong, attempts, meta aug theo instance/name. Kết quả khớp:
| Dải nguồn so với b cuối B1 | Số dải | Dải vào fill | Số fill | giây fill ghi nhận | tăng bộ |
|---|---:|---:|---:|---:|---:|
| Đạt đúng b | 9 | 9 | 19 | 36.212498499 | 0 |
| Thất bại ở b+1 | 30 | 2 | 3 | 4.513009782 | 1 |
| Đạt dưới b | 4 | 0 | 0 | 0 | 0 |
| Thất bại ở b hoặc b+2 | 4 | 0 | 0 | 0 | 0 |
Tổng 22 fill, 743632 tư thế, trong đó 588666 tư thế từ dải b. 36.2125/40.7255 = 88.9% thời gian fill, **không phải** 88.9% total runtime hoặc phần tiết kiệm đảm bảo. Mọi 34 raw thất bại có x-span>6000; 13 raw full_valid span≤6000. Không chứng minh hình học đầy đủ, chỉ kiểm cực trị.

Ca 017: raw_02 dịch x theo origin meta, so key (piece_id, ordered vertices), bỏ set_id. Graph, single, joint đều giữ 371/377 tư thế. Sáu tư thế bị thay gồm 5 ngoài cửa sổ (piece2×3, piece6×1, piece0×1) và 1 piece9 trong cửa sổ. Có dời mảnh thực tế, chưa chứng minh vật cản duy nhất hay dời là cần thiết. Single/Joint cùng 13 bộ, cùng seed diagnostic, direct dừng thiếu hai. Không gọi single là tối đa 1 blocker; single = một admission, code cho tối đa 2 blockers. Ca extra thắng 002. Không tìm thấy raw probe riêng 017 seed555 3s ~5997.49 trong lịch sử cung cấp; giữ lời kể là unverified, không dùng claim.

P0/portfolio 193 → B1 208 → G/E 209. WA G 29.851061 m², E 30.089326 m² trong 12 train. G hơn 0.238265 m² nhưng 1W/10T/1L; bỏ 017 đảo dấu. B1 là lai P0+Sparrow (không gọi pure Sparrow), thời gian không cân bằng, 5 con E timeout vẫn có incumbent. 18 test cục bộ, không checker BTC. Không sửa số liệu đã báo, sửa diễn giải.

Biên P1: extrema y thấp nhất 0.539675 mm, trên 0.540105 mm, phù hợp mô hình double offset trong Astra. Đây là mất miền tìm kiếm, không phải đã xác lập nguyên nhân thua hay output sai. Test chạm hai tường và kích thước vừa khít trước chọn backend. Công thức bù từ A/B chỉ là mô hình lý tưởng, kiểm bản thật trước áp dụng.

Kiểm mã PackingSolver: separator.hpp ghi explicit discrete rotations & không spatial index bên trong nhánh direct trigonometry; separator.cpp có xử lý circle native; local_search.cpp nhận initial_solution ở feasibility; optimizer auto chọn periodic theo copies/area và chế độ. Khác engine, khác điều kiện. Không yêu cầu thuật toán phải duyệt mọi góc liên tục: góc rời rạc vẫn hợp lệ, nhưng hạn chế miền tìm kiếm, cần báo và có comparator có tinh chỉnh góc. Không kết luận PackingSolver chắc thắng trước đo. Warm start cùng k có thể giúp tiếp tục nhưng không phải resume state đầy đủ; không đưa thẳng b cho b+1.

### Phát hiện mới: cận diện tích nới nửa khe
Astra A §3.1 cung cấp cận rẻ có chứng minh: với r=g/2, a_i diện tích gốc, p_i chu vi convex hull, A=∑q_i a_i, D=∑q_i(a_i+r p_i+πr²), U_H=floor((LW+2r(L+W)+πr²)/D). Đúng dưới điều kiện miền compact liên thông và luật lý tưởng. Vì giãn mỗi mảnh nửa khe không giao phần trong; tấm cũng giãn. Không thay p_i bằng chu vi lõm. Nếu muốn cận checker thay L,W bằng L+2eps,W+2eps và r=(g-eps)/2, làm tròn bảo thủ; chưa dùng dừng cứng.
Sol tự tính chỉ trên 12 input lịch sử, hull monotone chain và diện tích shoelace, f64 để chẩn đoán, không phải cận đã làm tròn bảo thủ:
| instance | floor(U0) | floor(UH) |
|---|---:|---:|
| 000000 | 35 | 35 |
| 000001 | 28 | 27 |
| 000002 | 32 | 31 |
| 000017 | 17 | 17 |
| 000083 | 10 | 10 |
| 000154 | 22 | 22 |
| 000250 | 42 | 41 |
| 000399 | 16 | 16 |
| 000512 | 9 | 9 |
| 000645 | 30 | 29 |
| 000800 | 17 | 17 |
| 000999 | 24 | 24 |
4/12 giảm một bộ cận, tổng 282 xuống 278; G=209 vẫn chưa chạm cận trên bất kỳ ca nào. Cận giúp giảm target vô ích, chưa chứng minh tiết kiệm thời gian hay khoảng tối ưu thật. Đây chỉ là audit toán học input, không benchmark.

## 4. Sol phản biện Astra và điều chỉnh R0.3
1. Đồng ý kiến trúc đường chạy gọn, một engine chính chọn offline. **Không khóa kiến trúc về chính một engine**: giữ SearchAdapter và CommonPose/Validator/Budget, giao diện thay thế. Không cài/chạy đồng thời nhiều solver nếu chưa đo. Nếu sau G2 có lợi thế chéo đáng kể, thí nghiệm portfolio 2 engine đồng chi phí là hợp lệ; phải chứng minh hơn từng engine được cấp toàn hạn, không dùng oracle hậu nghiệm làm điểm. F/S/D1 cạnh tranh thật.
2. Không loại mọi nguồn dải b khỏi mọi hành động. Dải đủ bq không thể trim nâng b và cần tối thiểu Q mảnh để thêm một bộ, nhưng có thể là điểm xuất phát tốt cho xây bổ sung trọn bộ, donor poses hoặc tái khởi tạo. Tách "rescue dải b+1" và "construct from b", cả hai phải trả phí. Nhãn b cuối là hậu nghiệm, không dùng ở runtime. Đếm funnel và lý do bị loại; không quy 28 dải bỏ cho một bộ lọc.
3. Khoảng thiếu ít chưa đủ. 399 thiếu ít/diện tích nhỏ hơn 017 nhưng không tăng b; thước đo đề xuất mới: khả năng **hoàn trả** vật cản sau admission, candidate availability theo loại, cạnh tranh cùng hốc và chi phí. Quan hệ cục bộ (pose→blocker) cần khi sửa; không bắt buộc graph global, joint. Chỉ thử nghiệm khi trạng thái có cơ hội do engine sinh ra. Qua exact finite pool không chứng minh b+1 vô nghiệm.
4. Đưa builder tiếp xúc đa giác (D1) lên đối thủ bắt buộc, không chỉ P0 AABB fallback. Giữ cơ chế pattern một/hai bộ đơn giản như một đối chứng tùy tài nguyên; không dồn nghiên cứu motif phức tạp vào G0. Nguyên nhân: dữ liệu có rất nhiều bản sao, pattern có thể tạo lợi khác chủ động, không nhất thiết chờ repair thắng. Chưa có bằng chứng chọn pattern là hướng chủ đạo.
5. Đồng ý cần sửa validator/deadline/parity trước xếp hạng; bổ sung cost-aware bounded generation, fail-closed, không tạo trước UQ copies với input rất nhỏ. Nghiệm b=0 là an toàn, không chứng minh tối ưu.
6. Ngưỡng Astra 0.10 điểm phần trăm (9000 mm²/test trung bình) là heuristic bảo trì, không phải luật/tác động tối thiểu độc quyền. Chốt trước mở holdout sau khi biết phân bố dev và deadline; đánh giá hiệu ứng, dấu theo họ, seed, số test lỗi, CPU/RAM và thời gian hòa. Không ép điều kiện nhân quả phương pháp từ 12 pilot. Không trì hoãn sửa bug vì không đạt ngưỡng.

## 5. Kiến trúc đề xuất (một hệ thống, không phải đa tác tử)
- OriginalGeometry / InputContract: polygon/circle, id, q, bản gốc tách approximation, transform có inverse. SafeBounds (diện tích + tùy chọn nửa khe bảo thủ).
- BaselineBuilder D0 hộp rẻ → D1 tiếp xúc & xen kẽ bộ; mỗi tăng n được verify. Fallback thực sự chạy độc lập.
- Target and Budget Manager: n certified, exact k, thời gian tuyệt đối; thử k=b+1, jump khi b thấp, heuristic failures UNKNOWN; không phát việc không ngắt sát hạn. Đồng hồ cuối luồng, reserve đo thực tế.
- SearchAdapter::solve(problem,k,start,seed,until) -> FULL / OVERSIZE / VALID_PARTIAL / COLLIDING_WORKING / TIMEOUT / ERROR; provenance, backend frame, elapsed, capability flags. F PackingSolver, S Sparrow và D1 đo riêng. Lúc phát hành một engine đã chọn, fallback, compatibility rule nếu cần. Chỉ dùng backend có license/rule phù hợp.
- Optional Rescue: xác nhận cả working subset (trim đúng không chứng minh surplus đúng), rank window có cơ hội, direct → resample/backtrack → single admission release ≤2 blockers + reinsert. Đo cost trả mảnh; dùng transaction, không đụng certified incumbent. Tắt nếu nền không sinh near-feasible states hoặc repair không thắng continued/restart.
- Verify/Commit: parse đúng byte JSON đã dựng, schema strict, fit rigid original shape, circle analytic, gap/tường, set multiplicity, fail closed; replace snapshot only if valid and b improves. Có thể giữ nhiều layout cùng b cho search nhưng không làm giảm output safety. Official checker authoritative. 
- Trace: manifest fixed, separate runs; no stale glob, exact deadline and threads/cores, stage time, state origin, candidate cause, reinsertion, valid output, result WA. Không lưu precomputed test solution để submit.
- Product layer: visualization SVG from final JSON (không phải output chấm), summary b/WA/runtime/gap verdict, explain selected mechanism, demo runner. Core offline; UI optional, không ăn budget judge.

### Quyết định
KEEP: objective, target, fallback, geometry validator, watchdog, interfaces, strong baselines, evidence. MODIFY: P0 thành D1, Sparrow offset, extraction/rank, single rescue, log. DEFER: patterns advanced, joint/IP/global graph, ALNS/bandit, native performance và SIMD tới sau khi profile; DROP from initial contest runtime: deep GNN/RL, LLM/multi-agent inference, default 7-action learned router, mandatory dual graph. Có thể bật lại khi bằng chứng new holdout. Không tuyên bố nghiên cứu mới vì có graph.
  
## 6. Kế hoạch quyết định và S1
**Ngay**: hỏi BTC 4 câu dưới; chốt đăng ký/đội; tạo proposal theo S1 từ research và pilot hiện có, trung thực. Trong 3–4 ngày tới không mở vòng survey đại trà nữa, không chạy benchmark lớn khi người dùng chưa chuyển PC. Nếu đã có PC, làm compatibility/validity và trình diễn tối thiểu, ưu tiên chất lượng sản phẩm vòng loại theo yêu cầu thật. Kê khai mốc Git, AI, OSS/P0/P1; phân biệt phần mới chung kết công bố sau.
- B1 tổng quan: tutorial geometry/NFP, GLS/Sparrow, Jagua, PackingSolver/mixed periodic, GeoNest abstract với giới hạn truy xuất; bổ sung nguồn trong nước nếu tìm được, không bịa.
- B2 tính mới đề xuất: maximum complete kits + conditional recovery and reinsertability under deadline; khác objective và adaptation, không tuyên bố novelty đã được chứng minh. Đặt vấn đề bỏ phí thời gian vào trạng thái không gần đủ, chi phí trả lại mảnh. Nếu reviewer/bằng chứng bác bỏ, vẫn giữ phương án solver đúng luật.
- B3 sơ khởi: 12 train P0 184–193, B1 208, G/E 209, WA/các caveat, một ví dụ 017 single và joint; no official checker/parity, no superiority claim, 88.9% fill diagnostic.
- B4 trích nguồn thực sự dùng, author/year/version/URL, tách docs kỹ thuật.
- B5: G0 pháp lý/thể lệ và dữ liệu; G1 kiểm correctness backend; G2 so các engine; G3 rescue causal; G4 locked evaluation/product. Có đường bỏ module nếu không giúp đạt điểm.
- B6: solver offline JSON, bộ kiểm cục bộ + kiểm parity khi có, visualizer và báo cáo đánh giá, mã nguồn/README; prototype và mục tiêu khác nhau.

### Khi sang PC (không được tự khởi chạy ngay)
G1: wall touch, 1mm gap ±eps, tròn mixed, reflection/vertex count, nonfinite bool, concave containment, serialize/readback, error and cancel, official parity; version/threads hardware. G2: 20–30 dev family group, match time 15/30 then 120s survivors. D1 vs F fixed-tấm vs S corrected strip; shared fallback, full deadline; label modes and licensing. G3: same snapshots, continued/restart/from b/direct/resample/backtrack/single, same total resource; measure prevalence of repairable state, attempted repair, success and cost. Do not run joint only on winner. G4: heldout family, no tune, 50–100×3 seeds if feasible; two arms full 120 seconds = 10–20h serial, only if schedule allows; if not, declare screening only, choose budget before outcome, no guarantee. G5: research extensions and final-round requirement after announced. Testing cannot outrun rules. 

### Câu hỏi BTC (gợi ý gửi, chưa gửi)
1. Trước 20/12 đội cần nộp chỉ S1 + đăng ký hay thêm repo/demo/executable? Sơ loại đánh giá WA hay chất lượng đề cương/sản phẩm, cách kết hợp WA với Điều 15?
2. Trong vòng sơ loại/chung kết được dùng bộ tối ưu open source hoàn chỉnh (Sparrow/PackingSolver), wrapper, binary hoặc chỉnh code đến đâu? Cách áp dụng Điều 9 cho dự án đã làm vòng sơ loại và phần phát triển thêm; yêu cầu bằng chứng công khai, license và khai AI cụ thể?
3. Checker bản chính thức, API/giao thức, invalid mất bộ hay cả test, set_id, epsilon/JSON/rounding? Cách lấy checker offline?
4. 120 giây wall clock/CPU, có tính startup/IO/subprocess, tổng runtime hòa, resource RAM/CPU/threads/GPU/OS? Đóng gói dependency offline và subprocess được phép?

## 7. Giới hạn và bước phê duyệt
Chưa xác lập technical rank, novelty, performance 120s, full dataset distribution, official checker parity, hardware, rules giải thích external code và submission cụ thể; chưa sao chép official dataset/file gốc vào public repo, chưa làm benchmark mới. Nguồn GeoNest/PoT chưa đọc full, không nhận claim chi tiết. Sol đề xuất kiến trúc gọn, giữ API mở và tách product/contest vs research; user có quyền quyết định. Bước tiếp theo thực tế: xác nhận người dùng đã đăng ký/đội thi chưa, chốt S1 và roadmap trước hạn, rồi chuyển PC làm G1–G2. Không push repo, không nộp hồ sơ tự động.
