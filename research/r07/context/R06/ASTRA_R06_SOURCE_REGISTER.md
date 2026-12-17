# Sổ nguồn R0.6 · A, B và C

**Mốc đối chiếu 17/12/2026.** Các mã A1–A5, M1, S1–S15 thuộc A mới. B1–B9 thuộc B mới. C1–C7 là đối chiếu vòng C. Mã B1 trong cột nguồn khác nhánh tìm kiếm lịch sử. “Đọc” dưới đây chỉ phần nêu cụ thể. Nguồn bên thứ ba mô tả thiết kế hoặc kết quả của tác giả, không xác nhận kết quả trên đề thi. Với A/B giữ dấu vết theo sổ đã lập ở từng vòng, hạ mức nguồn khi không đủ căn cứ về toàn văn. Những liên kết chỉ xuất hiện trong thư mục tài liệu cũ không tự động trở thành nguồn đã đọc của R0.6.

## 1. Hiện vật và thứ tự ưu tiên

| Gói đầu vào | SHA-256 | Phạm vi |
|---|---|---|
| `A_NEUTRAL_CONTEXT.zip` | `0e03052de6012df5df475744b0c49cd0108363c653398f345f2d0e67904c6777` | 9 mục trong manifest. Đề, thể lệ, mẫu S1 và yêu cầu nghiên cứu |
| `B_DESIGN_AND_EVIDENCE.zip` | `78196808956897b354c95207888fa5b0bf6368132143cc579d49a59f280c16b3` | 278 mục. Thiết kế, mã P0/P1 và hồ sơ lịch sử |
| `C_PRIOR_REVIEWS_AND_FULL_HISTORY.zip` | `d986eea48064a6fcb2aa4a8e363250c948ae8994b8adb6811a156a647665e7bb` | 38 mục. Lịch sử ý kiến, thiết kế ban đầu và kiểm toán cũ |

Kiểm SHA-256 trên toàn bộ mục có tên trong ba `FILE_MANIFEST_SHA256.tsv`. Phép kiểm chứng minh khớp dữ liệu đóng gói. Không chứng minh thứ tự tư duy của người viết, phiên bản đã chạy, độ đúng nội dung hay việc một PDF được đọc đủ. Trong ZIP bàn giao, `SHA256SUMS.txt` kiểm các đầu ra. Các gói đầu vào ở ngoài ZIP bàn giao.

### 1.1. Tài liệu BTC và yêu cầu người dùng

| Định vị từ gốc A | Phạm vi sử dụng | Dấu vết |
|---|---|---|
| `00_READ_FIRST.md`, `01_USER_CONTEXT_AND_REVIEW_CHARTER.md` và `02_INDEPENDENT_REVIEW_TASK.md` | Phạm vi từng vòng, sáu nguyên tắc, không dùng giả định về máy, không xác nhận tình trạng đăng ký hiện thời | Chỉ dẫn người dùng, không phải luật BTC |
| `official/original/02 - Đề thi IT Hackathon 2026.docx` | Đoạn 15–24, 26–49, 50–83 và 84–105 theo thứ tự đoạn XML gồm đoạn trống. Đối chiếu `official/extracted_text/02 - Đề thi IT Hackathon 2026.txt` | `511ef0f3e1c1ec8619829656599d02dca25207329b795cc5e7af36cc8b0645e0` |
| `official/original/The_le_cuoc_thi_IT_Hackathon_2026.docx` | Điều 5–12, 15–16, 19–23, 32–36 và bảng. Đối chiếu bản trích cùng tên dưới `official/extracted_text/` | `70df02357140a55676b7565fc13c2180ec1f6d278243a908908b3ea56b082d8a` |
| `official/original/01 - Hồ sơ đăng ký IT Hackathon.doc` | Mẫu S1 phần A, B1–B6 và văn bản trích. Không điền hay gửi | `ae7994f2601931d81ee16c2e9b5d937bbfa48edf87fb5a71c772ad0fd6cc1697` |

Ba hash văn bản khớp Sol chéo §1. Đây là nguồn quy định chính của đánh giá. Nội dung đầu vào chưa giải quyết chênh giữa trừ bộ và phạt cả test, thang WA và điểm giám khảo, lịch nộp và thời điểm khóa mã. Không suy ra các bản này là phiên bản cuối hiện hành. Hướng dẫn liên hệ, đăng ký và kho đường dẫn xem ở A/01.

### 1.2. Giả thuyết thiết kế và hồ sơ thực chạy

Các đường dẫn dưới tính từ gốc B. Dùng `00_READ_FIRST.md`, `01_CONTENT_AND_EVIDENCE_MAP.md`, `02_REVIEW_TASK.md` và `03_HISTORICAL_EVIDENCE_MAP.md` để phân loại nguồn. Từng phát hiện có vị trí hẹp hơn trong `ASTRA_R06_B_FINDINGS.csv`.

| Nguồn | Phạm vi và giới hạn |
|---|---|
| `design/r03/00…08`, `CLAIM_LEDGER.csv` | Khảo sát cận, hình học, mẫu, D4/D5, graph, chính sách. Đặc biệt 01 §2, 04 C2–C4 và 05 E2–E4. Sổ nguồn 08 là đầu mối lịch sử |
| `design/r04/00…08`, `MODULE_REGISTRY.csv`, `HYPOTHESIS_LEDGER.csv` | Hợp đồng 03, điều phối 04–05, phương án 06, đăng ký rủi ro và 23 trách nhiệm, H1–H9 |
| `design/r05/00…10`, `MECHANISM_MATRIX.csv` | Mô hình 01, hình học 02, xây 03, D2/D3/D6 ở 04, D4/D5 và C1–C3 ở 05, E/F ở 06, vòng đời và cấu hình 07, tài nguyên và ca thử 08, đối chiếu nguồn 09 và diễn giải 10. Toàn bộ là thiết kế |
| `historical/AUDIT_LIMITATIONS.md`, `PILOT_INPUT_PROVENANCE.tsv`, `pilot_inputs/set_*.json`, `P0/data_manifest.json` | Định danh nguồn 12 đầu vào. Giá trị JSON khớp, khác byte bản cục bộ. Không xác nhận máy thực thi ngày trước |
| `historical/P0/` | `geometry.py:28–41,74–114`, `solver.py:20–112`, `benchmark.py:8–16`, `sparrow_adapter.py:1–39`, `test_geometry.py`, `tests.log`, `run.log`, `results/metrics.csv` và JSON. 24 dòng, lỗi lược đồ, chi phí ngoài khoảng đo, lưu ý sửa iterator |
| `historical/P1/` | Mã cùng tên P0, `requirements.txt`, `strong.py:10–95`, `augment.py:26–53,68–212`, `ablation.py:12–39`, `summarize.py:9–27`, `test_augment.py`, `tests_p1.log`. Kiểm đường gọi đúng với nhãn, chi phí, giới hạn trần và chọn sau thắng |
| `historical/P1/{strong_run,aug_run,control_run}.log` và `{p0_metrics,p1_metrics}.csv`, `p1_summary.json` | 36 dòng log P1, kết quả đối chứng, thời gian và số bộ. Đối chiếu tệp tổng hợp `audit_metrics_only.py` và `metric_reaggregation.json` ở gốc B như tài liệu, không chạy lại mã gói |
| `historical/P1/strong_results/*/{meta,attempts,raw_*,incumbent}.json` | 47 dải, thời điểm $b_j$, đầu ra giữ lại và tọa độ. Hậu kiểm C dùng tất cả 47 tệp raw |
| `historical/P1/aug_results/*/{meta,harvest,graph}.json` và `control_results/*/{meta,extra_raw,extra_solution,single,joint}.json` nếu có | Gắn từng lượt `fill`, đối chứng E và năm timeout. Đặc biệt 017, 002, 399, 083, 512, 645. Phép đo hậu kỳ B dùng GEOS 3.13.1 cùng họ nhân hình học với pilot. Chưa có đối chiếu checker BTC |

### 1.3. Hồ sơ lịch sử được mở sau A/B

Tất cả đường dẫn dưới tính từ gốc C. Nguồn ý kiến không thay thế kết quả cũ hoặc tài liệu BTC.

| Đường dẫn | Nội dung sử dụng |
|---|---|
| `00_READ_FIRST.md`, `01_FINAL_ADJUDICATION_TASK.md` | Trình tự đóng gói, cột bắt buộc, phạm vi phán quyết |
| `initial_design/00_READ_FIRST.md`, `03_COMPETING_ARCHITECTURES.md`, `06_HYPOTHESES.md` và `07_UNIFIED_ALGORITHM.md` §§1–8 | R0.1 xây từ mẫu hoặc toàn cục, mẫu mềm, chọn theo hợp vật cản, nén, thưởng theo chuỗi, điều kiện bác |
| `initial_design/r02/02_DEEP_PAPER_NOTES.md`, `03_PRIOR_ART_AND_BASELINE_MATRIX.md`, `04_REVISED_RESEARCH_DESIGN.md` §§1–8, `05_FALSIFICATION_AND_HANDOFF.md` | Giới hạn truy cập paper trước, đối chứng B0–B4, hai loại graph, H1–H4 và cách xác nhận |
| `previous_astra/ASTRA_A_INDEPENDENT_POSITION.md` §§1,3.1,6, `ASTRA_B_EVIDENCE_REVIEW.md` §§1–5,8 và `ASTRA_C_FINAL_ADJUDICATION.md` §§1,3–10 | Lập trường cũ, lý do đổi, ngưỡng bảo trì, cận, 017, lịch G0–G5, giới hạn của single và các đính chính |
| `previous_astra/ASTRA_C_RAW_AUDIT.csv` và `ASTRA_SOURCE_REGISTRY.md` | Đối chiếu 47 dòng theo hai khóa, truy lại ví dụ giày và định vị GeoNest. `SOL_R02_SOURCE_REGISTER.md` trùng byte `initial_design/r02/06_SOURCE_REGISTER.md` |
| `previous_sol/01_PROJECT_TIMELINE.md`, `02_SOL_CURRENT_POSITION.md`, `AdaGraph-Nest_R03_Sol_Cross_Review_and_Contest_Decision_2026-12-17.md` §§0–7 | Tách thời điểm trước/sau phản biện của Sol, so hash ba văn bản, lời kể probe, dải b và b+1, kiến trúc, S1 |
| `previous_sol/historical_reports/P1_REPORT.md` §§2–6, `DESIGN_P1.md` | Kết luận pilot ban đầu, nguồn adapter và đề xuất P2. `SOURCE_AUDIT_P0.md` trùng byte `DESIGN_P1.md`. Hai tên không tạo hai chứng cứ độc lập |

## 2. Đối chiếu web ở C

| Mã | Định vị và mức đọc | Dùng cho quyết định |
|---|---|---|
| C1 | [PackingSolver irregular](https://fontanf.github.io/packingsolver/irregular.html), mục tiêu, Discrete item rotations, Item-item spacing, Item-bin spacing | Tài liệu ghi `allowed_rotations` với start/end/mirror theo độ. Nếu bỏ trường thì không xoay. Tách trường khe cặp và biên. Không xác nhận cấu hình kết hợp trong binary. Trang [direct trigonometry](https://fontanf.github.io/packingsolver/internals/irregular/local_search_direct_trigonometry.html) không mở lại được ở C, giữ bằng chứng A/B có giới hạn |
| C2 | [spyrrow 0.10.0 API](https://spyrrow.readthedocs.io/en/latest/api.html), `solve(initial_solution)`, `to_sparrow_json_str`, cấu hình | Kiểm nhu cầu đầy đủ, chiều dài, hợp lệ và cảnh báo đổi cấu hình khi xuất. Nối thêm một bộ rồi nén là đề xuất của C, chưa chạy |
| C3 | Aguilar-Tortosa và cộng sự, [Nesting Process Automation in the Footwear Industry](https://doi.org/10.3390/app15010320), [bản nhà xuất bản](https://www.mdpi.com/2076-3417/15/1/320), §4.1, hình 14–15 và Bảng 1 | Hình 14 có 18 bộ ở cả hai cách, số mảnh dư khác nhau. Văn bản quanh hình 15 ghi 15, chú thích và ô tương ứng cho thủ công và Jaya trong Bảng 1 ghi 14. Không dùng ca đó suy hơn kém. Bài cắt da không kiểm đúng luật thi |
| C4 | Roberto và cộng sự, [Random-key optimization for 2D irregular packing with reusable area evaluation](https://doi.org/10.1111/itor.70246), [PDF](https://optimization-online.org/wp-content/uploads/2026/07/Int-Trans-Operational-Res-2026-Roberto-Random%E2%80%90key-optimization-for-2D-irregular-packing-with-reusable-area-evaluation.pdf), §5.1–5.1.1 | Dùng mô tả bộ giải mã chọn quy tắc và góc trên thứ tự cố định để thiết kế đối chứng D0. Không ngoại suy kết quả hay chi phí |
| C5 | Wang, Xu, Yang, [Large neighborhood search for the two-dimensional irregular bin packing problem](https://doi.org/10.1016/j.ejor.2026.06.039), [trang nhà xuất bản](https://www.sciencedirect.com/science/article/abs/pii/S0377221726005941), Highlights và Abstract | Nhiễu động vùng lớn và tách gán thùng khỏi xếp một thùng. Khác mục tiêu và miền góc. Chưa đọc toàn văn |
| C6 | Du và cộng sự, [GeoNest](https://arxiv.org/abs/2609.38863). [Bản diễn giải Bảng 4 trong chỉ mục](https://aixiv.openai.com/2609.38863/snippet-239-265), [tóm tắt được viết lại](https://aixiv.openai.com/2609.38863/extended-abstract), đoạn chỉ mục 151–157 về biểu diễn | **Nguồn thứ cấp**. Bảng diễn giải khớp các mức ở A về Generic, Random, Score và GNN. Không truy cập trực tiếp lại được abstract, PDF, HTML v1/v2 của arXiv. Không xác nhận toàn văn hay sự tương đương của thao tác nhận nhóm. Chỉ dùng làm động cơ tách sinh và chọn hành động |
| C7 | [Demo](https://it-hackathon-2026.vercel.app/), [đề](https://docs.google.com/document/d/1njmnKPSuhtUYkZwaulVTtCOkXdtalkSG/edit), [thể lệ](https://docs.google.com/document/d/1jIezSsPTNhp5ivj2uzhcDu2BRN-9w39J/edit) | Không lấy lại nội dung trực tuyến bằng công cụ tìm ở C. Căn cứ bản trong A, không khẳng định có hay không có thay đổi. Không gửi biểu mẫu, không dùng giao diện nộp |

**Dấu vết sàng lọc.** Kết quả tìm thêm chỉ hiện nhan đề, tóm tắt hoặc trích đoạn cho [lát cắt đứng](https://www.sciencedirect.com/science/article/pii/S0377221723006148), [góc giới hạn](https://www.sciencedirect.com/science/article/pii/S0305054823002629), [tổng quan mô hình](https://www.sciencedirect.com/science/article/pii/S0377221719303820) và [biến thể 3D](https://lirias.kuleuven.be/retrieve/bc42d3e8-2d52-49da-bb6f-5b1a0dcb71d4). Không dùng làm bằng chứng hiệu năng. Chỉ mục GeoNest còn trả các phần giới thiệu, kết luận và thông tin tác giả. Đây là nhiều trích đoạn cùng nguồn.

## 3. Sổ truy cập đã ghi ở A

Bảng sau kế thừa định vị của A §9. Khi không lưu được bản gốc, xem phạm vi đọc là ghi nhận của vòng A, không phải xác minh lại trong C. Với các hàng chỉ định vị arXiv, đặc biệt S11, S13, S15, không dùng kết quả định lượng để chốt cấu hình khi chưa có toàn văn có thể kiểm tra. S13 chịu đính chính C6.


| Mã và tài liệu | Phần đã đọc | Phạm vi dùng và giới hạn |
|---|---|---|
| A1 · `02 - Đề thi IT Hackathon 2026.docx` trong A | Nội dung gốc, đoạn 15–24, 26–49, 50–83, 84–105 | Đề, ví dụ, hình học, dữ liệu, cách chấm. Có mâu thuẫn về xử lý vi phạm |
| A2 · `The_le_cuoc_thi_IT_Hackathon_2026.docx` trong A | Văn bản và bảng, trọng tâm Điều 5–12, 15–16, 19–23, 32–36 | Rubric, lịch dự kiến và nghĩa vụ. Không xác minh đây là bản ký mới nhất |
| A3 · `01 - Hồ sơ đăng ký IT Hackathon.doc` | Văn bản gốc mẫu S1, đối chiếu trích xuất A1–A5 và B1–B6 | Tên đề tài và sản phẩm ví dụ không bắt buộc một thuật toán |
| A4 · [Demo HCMIU](https://it-hackathon-2026.vercel.app/) và [README huấn luyện](https://github.com/miqua2308/ITHackathon/blob/main/README.md) | Giao diện và Quy tắc trang 2, 5, 6, 7. README Overview, Contents | Xác nhận giải thích mép, khe, đầu ra. Không thử nộp, không đọc mã checker, không kiểm kê tập train |
| A5 · [Thư mục tài liệu](https://drive.google.com/drive/folders/1qbiFZDVQR2JTLp1Ldg--HhynToMFABuj) và [fanpage Điều 36](https://www.facebook.com/cseiu.info) | Không lấy được bản cập nhật qua tra cứu | Không khẳng định không có đính chính. Liên hệ trong Điều 36 là ityouthunion@iuyouth.edu.vn |
| M1 · Chambolle, Lussardi, Villa, [Anisotropic Tubular Neighborhoods of Sets](https://cvgmt.sns.it/media/doc/paper/4397/CLV2020-final.pdf) | Abstract, mở đầu, đoạn công thức coarea trong phần kiến thức nền | Cơ sở tích phân theo lớp khoảng cách. Cận bộ ở §2.2 do tôi suy ra |
| S1 · Gardeyn, Vanden Berghe, Wauters, [An open-source heuristic to reboot 2D nesting research](https://arxiv.org/pdf/2509.13329) | PDF, thuật toán 1–13 ở các phần đánh giá va chạm, di chuyển, tách, thăm dò và nén, §§10–12 | Đại diện va chạm, điều chỉnh trọng số, vừa khít, mẫu lặp. Phần lớn thí nghiệm mặc định 20 phút, khác bài thi |
| S2 · [Sparrow](https://github.com/JeroenGar/sparrow), [Cargo.toml](https://github.com/JeroenGar/sparrow/blob/main/Cargo.toml), [jagua-rs](https://github.com/JeroenGar/jagua-rs), [Decoupling Geometry from Optimization in 2D Irregular Cutting and Packing Problems](https://arxiv.org/pdf/2508.08341) | README, khai báo phụ thuộc, giấy phép ghi trên trang, đoạn truy vấn quadtree trong PDF | Đối chiếu kiến trúc, phiên bản và bộ đặt LBF. Chưa kiểm bản build |
| S3 · jagua-rs [import](https://github.com/JeroenGar/jagua-rs/blob/main/jagua-rs/src/io/import.rs), [kiểu ngoài](https://github.com/JeroenGar/jagua-rs/blob/main/jagua-rs/src/io/ext_repr.rs), [đọc dải](https://github.com/JeroenGar/jagua-rs/blob/main/jagua-rs/src/probs/spp/io/import.rs), [Strip](https://github.com/JeroenGar/jagua-rs/blob/main/jagua-rs/src/probs/spp/entities/strip.rs) | Mã các trường hình, biến đổi, `with_min_item_separation`, `import_instance`, `TryFrom<Strip>` | Suy ra ảnh hưởng tới biên và số học của mã đã xem. Chưa kiểm sai số offset thực tế |
| S4 · [PackingSolver](https://github.com/fontanf/packingsolver), [irregular solver](https://fontanf.github.io/packingsolver/irregular.html) | README, phạm vi tính năng, kiểu hình, rotation, spacing và certificate | Chứng cứ về định dạng và khả năng khai báo. Cần xác nhận theo động cơ |
| S5 · [Tree search](https://fontanf.github.io/packingsolver/internals/irregular/tree_search.html), [Periodic packings](https://fontanf.github.io/packingsolver/internals/irregular/tree_search_periodic_packing.html), [Direct trigonometry](https://fontanf.github.io/packingsolver/internals/irregular/local_search_direct_trigonometry.html) | Nhánh tìm, hướng, khối lặp, rotations, poles. Đọc thêm mã [local_search.cpp](https://github.com/fontanf/packingsolver/blob/master/src/irregular/local_search.cpp) và [separator.cpp](https://github.com/fontanf/packingsolver/blob/master/src/irregular/direct_trigonometry/separator.cpp) về điều phối và danh sách hướng | Có thể cạnh tranh cả về khối lặp và sửa va chạm. Không suy chất lượng thực tế tại 120 giây |
| S6 · [Irregular algorithms](https://fontanf.github.io/packingsolver/internals/irregular.html), [Global nonlinear programming](https://fontanf.github.io/packingsolver/internals/irregular/global_nonlinear_programming.html), [Relative positions](https://fontanf.github.io/packingsolver/internals/irregular/tree_search_relative_positions.html) | Hỗ trợ, biến quay, phân tách, bài toán tuyến tính theo miền, phụ thuộc | Phạm vi chứng minh hẹp. Cần xét đúng ràng buộc, dung sai và trạng thái dừng |
| S7 · da Fonseca và Gerard, [Shadoks Approach to Knapsack Polygonal Packing](https://doi.org/10.4230/LIPIcs.SoCG.2024.84) | PDF SoCG 2024, §2, chọn tư thế, đẩy, slates, tìm cục bộ | Bài gốc dịch chuyển và tối đa tổng giá trị. Không áp trực tiếp cho nhu cầu trọn bộ |
| S8 · Peralta, Andretta, Oliveira, [Packing Circles and Irregular Polygons using Separation Lines](https://www.scitepress.org/Papers/2018/66027/66027.pdf), [DOI](https://doi.org/10.5220/0006602700710077) | PDF, đặt bài toán, phân hoạch lồi, phương trình phân tách và IPOPT | Cơ sở cho sửa đồng thời. Cố định pháp tuyến và thêm khe ở §4.2 là lựa chọn của tôi |
| S9 · Bennell và Song, [A comprehensive and robust procedure for obtaining the nofit polygon using Minkowski sums](https://doi.org/10.1016/j.cor.2006.02.026) | PDF, tóm tắt, phạm vi và phần xử lý biên trong | Hình học NFP với hõm, khe, lỗ. Không bảo đảm chất lượng tìm kiếm |
| S10 · Burke và cộng sự, [Complete and robust no-fit polygon generation for the irregular stock cutting problem](https://doi.org/10.1016/j.ejor.2006.03.011) | PDF, mô tả hình học và ca suy biến, Hình 21–22 | Hướng xây vùng cấm khác. Các trường hợp có lỗ rộng hơn đề |
| S11 · [Coordinate descent heuristics for the irregular strip packing problem of rasterized shapes](https://arxiv.org/abs/2104.04525) | A ghi nhận qua arXiv, §§2, 4–5 và mô tả double scanline | Tìm kiếm gần đúng trên raster, không thay hình học cuối |
| S12 · [A parallel branch-and-bound-and-check algorithm for nesting](https://doi.org/10.1016/j.cor.2026.107535) và [A Study in Pairwise Clustering for Bi-dimensional Irregular Strip Packing Using the Dotted Board Model](https://doi.org/10.1016/j.ifacol.2018.08.297) | Bài đầu đọc tóm tắt và phần giới thiệu hiện được. Bài sau chỉ đọc tóm tắt | Mô hình điểm rời rạc và hạn chế ghép đôi. Không ngoại suy sang tối ưu liên tục |
| S13 · Du và cộng sự, [GeoNest: Learning to Select Failure-Aware Neighborhoods for the Irregular Knapsack Problem in a Circular Container](https://arxiv.org/abs/2609.38863) | Mức hiện dùng theo C6 là bản diễn giải, tạo hành động, sửa có cố định mảnh và Bảng 4 | Tiền lệ sát về chẩn đoán thất bại và tách phần học. Dữ liệu, mục tiêu và thời gian khác |
| S14 · Xue và cộng sự, [GFPack++: Attention-Driven Gradient Fields for Optimizing 2D Irregular Packing](https://openaccess.thecvf.com/content/ICCV2025/papers/Xue_GFPack_Attention-Driven_Gradient_Fields_for_Optimizing_2D_Irregular_Packing_ICCV_2025_paper.pdf) | ICCV 2025, PDF, mô hình dải, hiệu chỉnh va chạm, Bảng 1–2 | Có dữ liệu may mặc, nhưng tiêu chí trung bình khác kiểm khe từng cặp |
| S15 · [Geometry-Aware Reinforcement Learning for 2D Irregular Nesting](https://arxiv.org/abs/2606.10611) | A ghi nhận qua arXiv, §§1, 6.1–6.2 và Appendix B về đối chứng | Bài toán bao tự do, nhóm 4 và 8 đa giác. Không kết luận chung về học tăng cường |

## 4. Sổ truy cập đã ghi ở B

Dùng các vị trí sau để truy lại phiên bản và phạm vi. Các nguồn ghi master hoặc main có thể thay đổi. Đặc biệt, tag nguồn không chứng minh binary đã dùng trong P1.

| Mã | Nguồn và phần xem | Phạm vi |
|---|---|---|
| B1 | [Kho huấn luyện BTC](https://github.com/miqua2308/ITHackathon/tree/main/train), README và 12 đường dẫn trong `historical/P0/data_manifest.json` | Đối chiếu SHA và JSON, không đọc kho dự án của đội |
| B2 | [PackingSolver irregular](https://fontanf.github.io/packingsolver/irregular.html), [tree](https://fontanf.github.io/packingsolver/internals/irregular/tree_search.html), [periodic](https://fontanf.github.io/packingsolver/internals/irregular/tree_search_periodic_packing.html), [direct trigonometry](https://fontanf.github.io/packingsolver/internals/irregular/local_search_direct_trigonometry.html), [global NLP](https://fontanf.github.io/packingsolver/internals/irregular/global_nonlinear_programming.html), [separator.cpp](https://github.com/fontanf/packingsolver/blob/master/src/irregular/direct_trigonometry/separator.cpp) | Phạm vi góc, khai báo, thuật toán, đọc mã lập hướng. Không xác nhận bản cài trên PC |
| B3 | [spyrrow v0.10.0 Cargo](https://github.com/PaulDL-RS/spyrrow/blob/v0.10.0/Cargo.toml), [lib.rs](https://github.com/PaulDL-RS/spyrrow/blob/v0.10.0/src/lib.rs), [API](https://spyrrow.readthedocs.io/en/latest/api.html), [Cargo của Sparrow theo revision](https://github.com/JeroenGar/sparrow/blob/b8ef03312b7a195895f6c5332c6674dd78420ede/Cargo.toml) | `to_ext_rotation`, `to_ext_instance`, `solve`, worker, warm start và phụ thuộc. Không có hash wheel lịch sử |
| B4 | [jagua-rs v2.0.0 importer](https://github.com/JeroenGar/jagua-rs/blob/v2.0.0/jagua-rs/src/io/import.rs), [Strip](https://github.com/JeroenGar/jagua-rs/blob/v2.0.0/jagua-rs/src/probs/spp/entities/strip.rs), [nguồn và giấy phép](https://github.com/JeroenGar/jagua-rs) | Đọc offset, Inflate và Deflate. Phép bù là hệ quả hình học lý tưởng cần thử |
| B5 | Régin, [Generalized Arc Consistency for Global Cardinality Constraint](https://aaai.org/Papers/AAAI/1996/AAAI96-031.pdf), AAAI 1996 | Bản PDF trích xuất có lỗi OCR, đọc phần flow và thành phần liên thông mạnh. Chứng minh cho mạng cụ thể được trình bày tại §5.2, khác bài all-different 1994 trong S33 |
| B6 | Du và cộng sự, [GeoNest](https://arxiv.org/abs/2609.38863) | Đính chính C6, chỉ xác nhận bản diễn giải về cách sinh hành động, so sánh thành phần trong Bảng 4. Khác thùng, mục tiêu và thời lượng |
| B7 | Chambolle, Lussardi, Villa, [Anisotropic Tubular Neighborhoods of Sets](https://cvgmt.sns.it/media/doc/paper/4397/CLV2020-final.pdf) | Phần công thức coarea và miền nở. Lập luận cận riêng cho đa giác ở §4 |
| B8 | [Run2Survive](https://arxiv.org/abs/2007.02816) | Lần đối chiếu này đọc tóm tắt về dữ liệu kiểm duyệt. Công thức của thiết kế được kiểm bằng quy tắc xác suất có điều kiện |
| B9 | [Optimizing 2D irregular packing via image processing and computational intelligence](https://pmc.ncbi.nlm.nih.gov/articles/PMC11986043/) | Đọc mô tả tương quan chéo chuẩn hóa và đặt mẫu. Chỉ là đề xuất sinh tư thế để đối chứng |

### 4.1. Định danh 12 bản huấn luyện đối chiếu ở B

Liên kết trỏ tới đường dẫn công khai. Cột bên phải là SHA-1 Git blob theo manifest đã so ở B. Không dùng nhánh main hiện thời thay định danh lịch sử.

| Đầu vào | Git blob |
|---|---|
| [train/set_000000.json](https://github.com/miqua2308/ITHackathon/blob/main/train/set_000000.json) | c86f25e368720a748bbf24e8677b822c5611d304 |
| [train/set_000001.json](https://github.com/miqua2308/ITHackathon/blob/main/train/set_000001.json) | c3c2e9de6fb9b4cb3d5f35d214af45100ccf50b5 |
| [train/set_000002.json](https://github.com/miqua2308/ITHackathon/blob/main/train/set_000002.json) | bfa89eed609139da612254943fa7b236be9b09ab |
| [train/set_000017.json](https://github.com/miqua2308/ITHackathon/blob/main/train/set_000017.json) | a0dd455d006e70cb9d70627821b37ed7bdfe51cd |
| [train/set_000083.json](https://github.com/miqua2308/ITHackathon/blob/main/train/set_000083.json) | 434cd1b544dd181ed2419cf3303aad365fc6f98d |
| [train/set_000154.json](https://github.com/miqua2308/ITHackathon/blob/main/train/set_000154.json) | 74af2ef66759a70fdf52f934254dd7e4ff11b350 |
| [train/set_000250.json](https://github.com/miqua2308/ITHackathon/blob/main/train/set_000250.json) | 85d077d76273196f1538ad4b6bbb442b37a617fa |
| [train/set_000399.json](https://github.com/miqua2308/ITHackathon/blob/main/train/set_000399.json) | 1a70790514f66bec4abd60b83876aac305f3cd11 |
| [train/set_000512.json](https://github.com/miqua2308/ITHackathon/blob/main/train/set_000512.json) | 238e6cc4e105a36a861550f22dae7c5387a4f52d |
| [train/set_000645.json](https://github.com/miqua2308/ITHackathon/blob/main/train/set_000645.json) | 7d1299a4bf56579c738789dc2c40aeb5418d74ef |
| [train/set_000800.json](https://github.com/miqua2308/ITHackathon/blob/main/train/set_000800.json) | e60c855e69846d2fecc68ad4c090faf85284062d |
| [train/set_000999.json](https://github.com/miqua2308/ITHackathon/blob/main/train/set_000999.json) | beeabf5c60cd5b5ac5f6e90074bab01fa4e5751c |

## 5. Cách kiểm độc lập bảng dẫn xuất vòng C

`ASTRA_R06_C_HISTORICAL_CROSSCHECK.csv` là bảng hậu kiểm, không ghi kết quả chạy mới. Mỗi dòng nối hai trường `instance, raw_file` tới thư mục `B/historical/P1/strong_results/<instance>/`. Số trong `raw_jj.json` là chỉ số từ 0 của mảng `attempts.json`. Tệp `meta.json` cùng thư mục cho `p0_sets` và `sets`. Bảng cũ của Astra dùng `b` theo `sets` cuối.

- `b_before_attempt_reconstructed` lấy số lớn nhất giữa `p0_sets` và những đích có `full_valid` trước chỉ số đang xét, theo logic `strong.py`. Không phải timestamp hay log trực tiếp. `b_at_harvest` là số bộ B1 trước G. Hai hiệu dùng cùng `target`. `full_valid_logged` là cờ trong pilot.
- `fill_calls_logged` đếm các phần tử `attempts` có cùng trường `raw` trong `B/historical/P1/aug_results/<instance>/meta.json`. `valid_improvements_logged` cộng cờ tăng bộ của các phần tử đó. Không dùng bảng này suy hiệu quả của một chính sách mới.
- Bốn cột chỉ số cuối trỏ vào `placements[i].vertices[j]` của raw, từ 0. Với từng hướng $(4,1),(4,-1)$ chọn hai đỉnh có tích vô hướng cực tiểu và cực đại. Chọn cặp có khoảng cách lớn hơn trong hai cặp. `excess_witness_diagonal_mm` là khoảng cách cặp đó trừ đường chéo tấm nới dung sai. Số dương có chứng cứ loại phép biến đổi cứng chung. Số không dương chỉ là phép thử chưa bác được.
- Đối chiếu riêng bình phương khoảng cách với $(6000{,}000002)^2+(1500{,}000002)^2$ bằng số thập phân đọc từ raw. Không xoay, dịch chuyển, tạo cửa sổ, sửa hay chạy lại bố trí. Không đưa dữ liệu này vào lệnh thi.

**Thứ tự tin cậy.** Phán quyết về quy định dựa vào văn bản BTC đã nhận và đính chính trực tiếp nếu có. Phán quyết về hành vi lịch sử dựa vào mã, đầu ra và log cụ thể, có giới hạn liên kết phiên bản. Phán quyết về phương pháp dựa vào chứng minh đúng phạm vi hoặc thí nghiệm đã ghi nhận. Các khuyến nghị, ngưỡng sàng lọc và thiết kế mới thuộc đánh giá của reviewer.

