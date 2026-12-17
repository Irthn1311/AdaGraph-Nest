# ASTRA · Danh mục nguồn và giới hạn kiểm chứng

**Ngày đối chiếu 17/12/2026 · Phụ lục đọc cùng ASTRA_C_FINAL_ADJUDICATION.md**

Danh mục này ghi những nguồn dùng để ra quyết định C. Nguồn đã đọc ở A hoặc B được ghi rõ thay vì tính thêm lần xác nhận. A §6–7 và B §9 giữ danh mục rộng hơn. Tệp `SOL_R02_SOURCE_REGISTER.md` là bản sao nguyên byte của R0.2/06 trong ZIP C, giữ nguyên các nhận định của Sol. Các nguồn Sol liệt kê không mặc nhiên là nguồn Astra đã đọc.

## 1. Hồ sơ BTC

| ID | Nguồn và phiên bản | Đã đọc và giới hạn |
|---|---|---|
| T1 | [Đề IT Hackathon](https://docs.google.com/document/d/1njmnKPSuhtUYkZwaulVTtCOkXdtalkSG/edit), đề 02/12, sửa 08/12/2026, MD5 `341edebe3e7c5b436236fe2f8900302a` | A đọc văn bản trích xuất cùng ví dụ. C đối chiếu A với R0.2/01 về WA, khe, hình khớp, 120 giây và đoạn xử lý vi phạm. Chính sách mất bộ hay mất test còn vướng. |
| T2 | [Thể lệ](https://docs.google.com/document/d/1jIezSsPTNhp5ivj2uzhcDu2BRN-9w39J/edit), sửa 15/12/2026, MD5 metadata `4197d481e4b729db2c45a3709f6d6e83` | A xem trực tiếp các đoạn Điều 2–4, 7–12, 15–16, 22–23 dù tải tệp bị 403. Đối chiếu lịch dự kiến, AI, mã sẵn, bảng BGK. Chưa đọc hết các điều hoặc có giải thích riêng của BTC. |
| T3 | [Demo của BTC](https://it-hackathon-2026.vercel.app/) | A xem giao diện và phần quy tắc đầu ra. Không nộp. Chưa kiểm lại hiện tượng đổi nhãn Sol mô tả ở P0. |
| T4 | [Train README](https://github.com/miqua2308/ITHackathon/blob/main/README.md), blob `4d0fe7ca0628980a23f79cbd2d4a7fb0258586c7` | A đọc README, B kiểm nhận dạng 12 blob với manifest. Không kiểm kê 1.000 tệp. Phạm vi nêu ở README không ràng buộc test ẩn. |

## 2. Chứng cứ tại chỗ

| ID | Tệp trong bản giao | Công dụng |
|---|---|---|
| H1 | ZIP C, `00_READ_FIRST.md`, `01_PROJECT_TIMELINE.md`, `02_SOL_CURRENT_POSITION.md`, `03_ADJUDICATION_AND_DELIVERY.md`, `historical_reports/` | Lập trường hiện tại, diễn giải P0/P1, hình 017 và phát biểu về probe. Đã xem hai hình, năm văn bản lịch sử gồm hai bản trùng. Đây là lời kể và minh họa. |
| H2 | ZIP C, `repo_snapshot/docs/research/r02/00…06`, [mốc do Sol khai báo](https://github.com/Irthn1311/AdaGraph-Nest/tree/e31e01402c52209417ff91f0fcf3331467c462a7/docs/research) | 01, 04, 05 đã đọc tại B và khớp byte. C thêm tổng quan, ghi chú sâu, baseline matrix và register. Đối chiếu claim H1–H4, cổng E1–E6. Đọc snapshot cục bộ, không truy cập repo đội để xác nhận từ xa. |
| H3 | ZIP C, `repo_snapshot/docs/research/00…11` và hai manifest | Đối chiếu chọn lọc R0.1, nhất là mô hình §4, ma trận kiến trúc, mô tả 12 ca, giả thuyết, giới hạn và handoff. SHA-256 từng mục cùng Git blob cho 19 tệp. Cập nhật R0.2 ưu tiên hơn nhận định cũ. |
| H4 | ZIP B, `historical/P0/results/metrics.csv`, `run.log`, `solver.py:20–112`, `geometry.py:28–114`, manifest và log kiểm thử P1 | Hộp, thời gian, phép fit, GEOS, nhóm bộ. P0 có thay đổi iterator sau pilot. Kiểm mã tĩnh và log lưu, không chạy lại. |
| H5 | ZIP B, `historical/P1/strong.py:10–95`, `strong_results/*/{meta,attempts,raw_*,incumbent}.json`, `strong_run.log` | K, b, seed, thời lượng, tọa độ, full_valid, nguồn fallback. Không có wheel lịch sử đã băm. |
| H6 | Cùng P1, `augment.py:25–53,85–169,173–211`, `aug_results/*/{meta,harvest,graph}.json`, `aug_run.log` | Quét cửa sổ và cắt dư, thứ tự diện tích, lọc cặp, dời và trả, mốc đồng hồ. Không có trace mọi tư thế bị loại. |
| H7 | Cùng P1, `ablation.py:14–38`, `summarize.py:12–19`, `control_results/*/meta.json`, `control_results/set_000017/{single,joint}.json`, `p1_metrics.csv`, `control_run.log`, `tests_p1.log` | E seed 559, chẩn đoán sau khi chọn ca thắng, tổng hợp và 18 test cục bộ. B §3 có bảng từng test. |

### Kiểm toán hậu nghiệm bổ sung của C

Mỗi hàng `ASTRA_C_RAW_AUDIT.csv` là một raw strong, không gồm 7 raw extra. Ghép theo instance và tên raw, đánh số từ 00 theo thứ tự attempts. b là kết quả cuối B1. `inner_s` là ngân sách khai báo, `elapsed_attempt_s` là thời gian ghi nhận. Các cột x và hai biên y là cực trị các đỉnh trong raw sau phép đổi hệ của P1. `xspan_minus_L_mm` lấy xmax trừ xmin trừ 6000. `bottom_mm` bằng ymin, `top_mm` bằng 1500 trừ ymax. `n_poses` là số vị trí đã lưu. Các cột fill lấy từ H6, nhiều mức thiếu ngăn bằng dấu / theo thứ tự gọi. Không có lần gọi thì để trống danh sách và tổng bằng 0. Thời gian fill chỉ là trường elapsed_s theo phạm vi trong mã.

Riêng 017, so cả dãy đỉnh theo thứ tự cùng piece_id sau khi trừ origin khỏi x của raw 02. Không làm tròn trước so, không xét nhãn bộ. Kiểm số khóa khác nhau bằng số bản ghi. Đây là truy dấu thay đổi tư thế, không phải kiểm giao nhau, xác định danh tính vật lý giữa bản cùng loại hay tái tạo chuỗi thao tác.

## 3. Mã và tài liệu kỹ thuật

Các mã dưới đây là tiền tố Git blob trừ khi ghi rõ commit hoặc tag. Các liên kết nhánh và tài liệu online có thể thay đổi. Không dùng các blob riêng lẻ để nhận một bản build tái lập.

| ID | Liên kết và phần đọc | Xác nhận và giới hạn |
|---|---|---|
| S1 | B đọc [spyrrow 0.10.0](https://pypi.org/project/spyrrow/0.10.0/), [manifest](https://github.com/PaulDL-RS/spyrrow/blob/v0.10.0/Cargo.toml) `a3e9d6cf`, [wrapper](https://github.com/PaulDL-RS/spyrrow/blob/v0.10.0/src/lib.rs) `11fd355b` dòng 966–995, 1124–1288 và [terminator](https://github.com/PaulDL-RS/spyrrow/blob/v0.10.0/src/terminator.rs) | Cấu hình, ràng buộc initial_solution, không cho thiếu demand khi khởi tạo. |
| S2 | B đọc Jagua v2.0.0 [import](https://github.com/JeroenGar/jagua-rs/blob/v2.0.0/jagua-rs/src/io/import.rs), [SPP](https://github.com/JeroenGar/jagua-rs/blob/v2.0.0/jagua-rs/src/probs/spp/io/import.rs), [strip](https://github.com/JeroenGar/jagua-rs/blob/v2.0.0/jagua-rs/src/probs/spp/entities/strip.rs), [offset](https://github.com/JeroenGar/jagua-rs/blob/v2.0.0/jagua-rs/src/geometry/shape_modification.rs) và export theo B/N2 | Hai phía của offset và chuyển về hình gốc, f32. C đối chiếu cực trị lưu, chưa xác minh mọi nhánh của binary. |
| S3 | C đọc Sparrow 0.3.0 tại [optimizer của revision spyrrow ghim](https://github.com/JeroenGar/sparrow/blob/b8ef03312b7a195895f6c5332c6674dd78420ede/src/optimizer/mod.rs), blob `6a7e2651` dòng 26–67 | Có khởi tạo trước timeout từng pha. Blob P0 `4fb66f04` khác. Không khẳng định mọi chi tiết đều giống nhau. |
| S4 | C đọc [irregular](https://fontanf.github.io/packingsolver/irregular.html), [selection](https://fontanf.github.io/packingsolver/internals/algorithm_selection.html), [optimize.cpp](https://github.com/fontanf/packingsolver/blob/master/src/irregular/optimize.cpp) `8798781d` dòng 457–514, 1307–1379, [optimize.hpp](https://github.com/fontanf/packingsolver/blob/master/include/packingsolver/irregular/optimize.hpp) `bb96d4bb` dòng 297–330,419–428 | Chọn engine theo lượng, diện tích và mode. Cần ghi tham số thực và đường chạy, không suy từ tên mặc định. |
| S5 | C đọc [local search](https://fontanf.github.io/packingsolver/internals/irregular/local_search.html), [local_search.cpp](https://github.com/fontanf/packingsolver/blob/master/src/irregular/local_search.cpp) `e3018bb6`, [sequential](https://github.com/fontanf/packingsolver/blob/master/src/irregular/sequential_feasibility.cpp) `0b826a92`, [separator.hpp](https://github.com/fontanf/packingsolver/blob/master/src/irregular/direct_trigonometry/separator.hpp) `e3b7a6a0`, [separator.cpp](https://github.com/fontanf/packingsolver/blob/master/src/irregular/direct_trigonometry/separator.cpp) `34d07c42` | Xem vị trí dòng ở C §5. Tách nội bộ với giao diện ngoài, biểu diễn đĩa với sai số toàn thuật toán và sampling góc. |
| S6 | C đọc [periodic](https://fontanf.github.io/packingsolver/internals/irregular/tree_search_periodic_packing.html) và [tree_search_periodic_packing.cpp](https://github.com/fontanf/packingsolver/blob/master/src/irregular/tree_search_periodic_packing.cpp) `77174625` đoạn AABB fallback, wrapper và framing. B đọc [blocks](https://fontanf.github.io/packingsolver/internals/irregular/blocks.html) và [global NLP](https://fontanf.github.io/packingsolver/internals/irregular/global_nonlinear_programming.html) | Có mẫu trộn chuyên biệt. Không suy mọi chế độ nhận cung, vật cố định hay tối ưu toàn cục trong 120 giây. |

## 4. Công trình và mức truy cập thực tế

| ID | Bản đọc | Tác dụng và giới hạn |
|---|---|---|
| P1 | Gardeyn, Vanden Berghe và Wauters, [Sparrow v4](https://arxiv.org/html/2509.13329v4), 06/10/2026. C rà §6, A/B đọc thêm mô hình, tách, thu dải và thực nghiệm | Công thức (6), (7), thuật toán 3–4 về loss. Thời lượng và tiêu chí thực nghiệm khác đề. |
| P2 | C đọc các phần của [Jagua v4](https://arxiv.org/pdf/2508.08341), 03/10/2025, nhất là §5–8 | Hazard, cây không gian, poles, piers, giản lược có hướng. Tách bài báo khỏi hành vi thư viện S2. |
| P3 | A/B đọc Aguilar-Tortosa và cộng sự, [Nesting Process Automation in the Footwear Industry](https://www.mdpi.com/2076-3417/15/1/320), §3–4.1, hình 14–15 | Jaya, NFP và lặp bộ giày. Hai bố trí cùng đạt 18 bộ với số mảnh dư khác nhau. Không suy khả năng hỗ trợ hợp đồng hình học thi. |
| P4 | Du và cộng sự, [GeoNest 2609.38863](https://arxiv.org/abs/2609.38863), [bản hiện abstract](https://www.roboticscenter.ai/research/papers/geonest-learning-to-select-failure-aware-neighborhoods-for-the-irregular-knapsack-problem-2609) | Đọc abstract được lập chỉ mục. Đã thử PDF và HTML gốc nhưng không lấy được. Chỉ mục văn liệu trả diễn giải về admission và graph. Không coi đó là đoạn nguyên văn. Không dùng số ablation hay tuyên bố joint tương đương. |
| P5 | C đọc các phần bài [Smart Nesting](https://link.springer.com/article/10.1007/s10845-023-02179-0), Abdou và cộng sự, phương pháp và môi trường thưởng | GCI, CVRP, dummy environment. Xét phân nhóm, không chứng minh hiệu quả sửa thiếu bộ. |
| P6 | C đọc [Nest smarter, not harder](https://link.springer.com/article/10.1007/s10845-025-02620-6), PPO, TRU, thảo luận Bảng 3 và 5 | Có thử góc rời rạc, ablation có xếp thiếu. Không chuyển kết quả thẳng sang xoay tự do. |
| P7 | C đọc [README chính chủ](https://github.com/alehuger/rl_nester), [AGENT.md](https://github.com/alehuger/rl_nester/blob/main/nester/agent/AGENT.md) `bbe02e9f` dòng 76–122. Lehuger và Henon-Just, [2606.10611](https://arxiv.org/abs/2606.10611) | Xác minh kiến trúc hai bước và bảng đổi metric trong repo. Không truy cập được toàn văn paper để kiểm số so với Sparrow. |
| P8 | B đọc da Fonseca và Gerard, [Shadoks, SoCG 2024](https://drops.dagstuhl.de/storage/00lipics/lipics-vol293-socg2024/LIPIcs.SoCG.2024.84/LIPIcs.SoCG.2024.84.pdf), đặc biệt trang 84:4 | Slates, đồ thị, fill, push và thay vật cản. Bài toán tịnh tiến nguyên và tối đa giá trị. |
| P9 | A đọc [Costa và cộng sự](https://www.sciencedirect.com/science/article/abs/pii/S0377221707009320), abstract và trích mô hình. C xem các đoạn được lập chỉ mục ở [bản luận án Copenhagen](https://di.ku.dk/forskning/Publikationer/tekniske_rapporter/tekniske-rapporter-2008/08-06.pdf#page=66), trang 66 và 72 | Hình lặp đồng dạng và mô tả mở rộng phép dịch cho mẫu lặp. Không xác nhận đủ danh sách tác giả chương Nielsen từ các đoạn trích. Không dựa vào đó để xác lập ưu tiên. |
| P10 | C đọc phần abstract được lập chỉ mục của [Song & Bennell](https://eprints.soton.ac.uk/352258/1/Song%2526Bennell_JORS_final.pdf#page=1). B đọc tóm tắt và mô hình [Del Valle và cộng sự](https://www.ic.unicamp.br/~fkm/publication/irregular.pdf) | Nhiều tấm, mẫu lặp, sinh cột và nhóm khối. Không chứng minh cùng mục tiêu tối đa bộ một tấm. |
| P11 | A đọc abstract, highlights và phần đầu [Turkeš, Sörensen và Hvattum](https://www.sciencedirect.com/science/article/pii/S037722172030936X) | Lý do cần đối chứng lịch cố định cùng toán tử. Không lấy hiệu ứng tổng hợp làm dự báo. |
| P12 | C đối chiếu highlights [Lastra-Díaz & Ortuño 2024](https://www.sciencedirect.com/science/article/pii/S0377221723006148) với R0.1/R16 | Đúng là hai mô hình không xoay. Chỉ là đối chứng mô hình, không giải trọn đề. |

Các nguồn toán học, tính bền số và khảo sát mở rộng khác nằm trong A §7, B §9 với phạm vi cụ thể. Chứng minh cận chu vi và phân tích dấu vết tọa độ là suy luận của reviewer. Các trang GitHub và tài liệu phần mềm luôn có thể đổi. Khóa commit, build, license và tham số trước khi báo kết quả thực nghiệm.

