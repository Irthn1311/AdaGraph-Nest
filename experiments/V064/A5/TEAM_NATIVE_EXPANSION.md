# Mở rộng các solver C++ của thành viên

Khoa đóng góp kernel v4 có thể nhận bố cục di động. Phát đóng góp NestCore, một solver độc lập có đường tìm kiếm khác để đối chứng và đưa vào menu portfolio. Cả hai đã có bản build Windows được pin. Bằng chứng hiện tại gồm fixture, gate D0 và replay C4 của kernel đời trước.

## Nguồn đóng góp

| Nguồn | Đóng góp giữ lại | Thay đổi tại A5 |
|---|---|---|
| lequoccuong · `feat/linux-sota-a2`, `780cc68` | Nền C++20 dùng motif, tiling, interleave, nén strip và trọng số xung đột. | Kernel đời trước với hybrid-fit được đóng băng làm đối chứng `team-native-hybrid-fit`. |
| Khoa · `feature/khoa-work`, `50c7c0f` | Kernel v4 cắt sớm tính loss, tăng thời lượng thử nén strip và chỉ chạy micro-polish khi gần hết chồng lấn. Giao diện seed di động kế thừa từ `3e65b08`. | Port tại `29fbf93` thêm snapshot đầu ghi nguyên tử, receipt xác nhận seed và đường giao proposal cho coordinator. |
| Phát (Phatle-2005) · `feature/nestcore-cpp-v062`, `fd69e1b` | NestCore C++14 dùng bottom-left-fill, motif theo cặp, góc theo hình học, spatial grid và GLS separator. | Bản nhập tại `f171cf8` giới hạn thời gian từ preprocessing đến search, bổ sung CLI cho native Job và adapter R0.7. Standalone bắt đầu cold, có thể dùng bố cục nội bộ giữa các đích trong cùng native search. |

Ba commit này cho phép đối chiếu kernel gốc với bản port A5. Hướng dẫn build ghi riêng SHA-256 của executable, compiler và source trong từng receipt. [Nguồn lequoccuong](https://github.com/Irthn1311/AdaGraph-Nest/commit/780cc68dcac6e5a1c6560562c5b6e6a44742e7a4) · [Kernel Khoa v4](https://github.com/Irthn1311/AdaGraph-Nest/commit/50c7c0ff95f9b6023bbba9d335c9624dae92ed65) · [Nguồn NestCore của Phát](https://github.com/Irthn1311/AdaGraph-Nest/commit/fd69e1b1f7e53239e8779e394c378699c0ade402) · [Build và provenance](../../../scripts/r07/v064_native_build.md)

## Proposal sớm và admission

- Kernel v4 có thể lưu proposal dương đầu tiên vào `first.json.tmp`, đóng file rồi đổi tên trong sandbox. Adapter đọc sau khi xác nhận cleanup và trước cutoff chuyển đổi. Final và previous chỉ được đọc từ lượt thoát bình thường với mã 0. Snapshot đầu đã ghi xong vẫn có thể xuất hiện sau khi một Job bị cắt và được dọn đúng hạn. Adapter lọc JSON thiếu quota, vượt cap hoặc trùng byte. [Kernel v4](../../../src/adagraph_nest/r07/cpp/v064_sota_solver.cpp) · [TeamSolver](../../../src/adagraph_nest/r07/v064_team.py)
- Probe `mode="staged"` chạy một Job ngắn và có thể chạy tiếp một restart riêng. Callback nhận raw proposal giữa hai stage và có thể dừng dispatch tiếp theo. Coordinator ở `55e0760` dùng `mode="single"` cho từng action. P1 có thể cấp action cold đầu 8,5 giây khi còn ít nhất 18 giây, admit nếu kịp, rồi cấp action sau bằng phần thời gian còn lại. Đây là các điểm giao proposal giữa những Job đã dọn xong. [Adapter](../../../src/adagraph_nest/r07/v064_team.py) · [Coordinator P1](../../../src/adagraph_nest/r07/v064_portfolio.py)
- NestCore trả một proposal cuối của native Job. Trong portfolio, `run_proposal` đưa raw bytes tới cùng admission của parent. Standalone `nestcore-v064` cũng chạy admission trong verifier Job riêng. Cả hai đọc input theo R0.7 trước khi staging và giữ raw output trong giới hạn byte. [NestCore adapter](../../../src/adagraph_nest/r07/v064_nestcore.py) · [CLI native](../../../nest_cpp/src/main.cpp)

Chỉ parent được commit incumbent sau khi token `VALID` ràng buộc đúng problem, quota, WA và SHA-256 của exact output bytes trong lease. Nếu cleanup chưa xác nhận, coordinator dừng cấp action. External recheck của harness dùng Python oracle độc lập với bộ sinh proposal. [Admission](../../../src/adagraph_nest/r07/v064_reliability.py) · [Chuyển bố cục](CROSS_SOLVER_STATE_TRANSFER.md)

## Kiểm chứng đã có

Lane v4 ghi nhận **10 test đạt**. Tám lượt kiểm thử logic/Python gồm khôi phục pose polygon đã xoay và disk, từ chối phản xạ, binding token, lọc snapshot lỗi hoặc trễ, cleanup và quyền dừng từ callback. Hai test gọi binary đã pin trên E19 `0x80000`, một luồng native, với fixture tổng hợp dùng disk. Cả hai đối chiếu proposal bằng Python reference verifier. [Bộ test v4](../../../tests/r07/test_v064_team.py)

| Test dùng binary | Quan sát |
|---|---|
| Proposal sớm | Stage `early` offer 2 bộ `VALID`, rồi stage sau kết thúc sạch. |
| Seed di động | Binary xác nhận nạp 3 bộ và tìm được 4 bộ `VALID`. Lần thử cap bằng quota nguồn nạp được seed và trả zero proposal mới. |

D0 tại `55e0760` dùng seed `406401`, outer 12 giây và cap **768 MiB**. Cả 20 lượt qua recheck đầu ra, deadline và cleanup. NestCore có nghiệm dương ở cả bốn ca. Bốn lượt `team-improved` kết thúc với nghiệm rỗng hợp lệ sau `admission_timeout`. Native Job đều thoát sạch và tìm được proposal. Hậu kiểm xác nhận đúng hash của proposal tốt nhất ở từng lượt.

| Input | Team-improved đã tính | Quota qua hậu kiểm |
|---|---:|---:|
| `set_000130.json` | 0 | 32 |
| `set_000232.json` | 0 | 11 |
| `set_000326.json` | 0 | 30 |
| `set_000495.json` | 0 | 11 |

Nguồn D0 là manifest, ledger, slice receipts và token hậu kiểm trong bộ bằng chứng nội bộ. Chênh lệch trên định vị lỗi ở cửa sổ admission của checkpoint D0. Điểm chính của từng lượt Team vẫn là 0 bộ và 9 m² WA.

Vòng D0 qualified xác nhận receipt hybrid-fit thực sự hoạt động sau khi truyền pin DLL và điều chỉnh reserve. Bốn lượt Team có 31, 11, 29 và 11 bộ theo các input 130, 232, 326 và 495. Tất cả đều được external recheck và trả đầu ra trong hạn. [Hồi quy và ledger](DEADLINE_CLEANUP_REGRESSION.md)

## Profiling và đối chứng D2

Binary profiling riêng qua 10 test Team-native và hai probe E19 có Python oracle hậu kiểm. Trong hai probe 8 giây, repair sweeps chiếm 4,31–4,52 giây, còn ghi một snapshot mất khoảng 2–5 ms. Chuyển native layout thành wire mất 0,126–0,149 giây và reference recheck mất 9,24–10,77 giây. Native đã ghi snapshot đầu ở 89–109 ms. Giá trị quota của snapshot đầu ở đây là lời khai của kernel. Hai token tích hợp recheck thuộc output cuối của probe. [Probe và receipt](team-native-profile/README.md)

Ở D2, Team improved đạt 477 bộ và WA 54,549561 m², so với 472 bộ và 56,090274 m² của Team-native cũ. NestCore đạt 473 bộ và 56,136213 m². Parent hybrid-fit đạt 500 bộ và 47,221610 m² trên cùng 24 input. Team improved giữ vị trí đại diện cho họ Team trong D3. [Bảng điểm và phép chọn](COMPONENT_ABLATION.md)

### Scaling luồng có kiểm soát

Chín Job chạy nối tiếp, cùng mặt nạ bốn P-core `0x55`, cùng cap 768 MiB, seed 406451 và ngân sách 30 giây. Receipt xác nhận lần lượt 1, 2 và 4 worker native cho từng arm. Cả chín lượt hợp lệ.

| Input | 1 luồng | 2 luồng | 4 luồng |
|---|---:|---:|---:|
| `set_000130.json` | 34 | 33 | 34 |
| `set_000326.json` | 31 | 31 | 32 |
| `set_000755.json` | 29 | 28 | 29 |
| Tổng bộ | 94 | 92 | 95 |
| Tổng CPU giây | 63,984 | 127,750 | 251,797 |

Bốn luồng thêm một bộ trên một input, với gần 3,94 lần CPU time so với một luồng. Hai luồng giảm hai bộ trên ba input. Giữ một luồng trong recipe A5. Cho phép cân nhắc lại nhiều luồng trong A6 nếu sandbox chấm và vài seed độc lập hỗ trợ. [Scaling ledger](EXPERIMENT_LEDGER/team-scaling.csv) · [Lệnh chạy](../../../scripts/r07/v064_team_scaling.py)

## Đối chứng lịch sử C4

Pha `c4-team-admission` đo fresh 120 giây trên `set_000326.json`, seed `306331`, một worker trên một P-core. Hai arm Team dùng cùng executable đời trước, lịch cấp thời gian và hợp đồng output. [Replay 120 giây](../../V063/A3-A4/CONTROLLED_REPLAY.md) · [Ledger C4](../../V063/A3-A4/EXPERIMENT_LEDGER/results.csv)

| Arm | Bộ qua recheck | WA m² | Wall |
|---|---:|---:|---:|
| Cardinal-Direct A1 | 15 | 5,876724 | 118,677 s |
| Team-native + reference | 0 | 9,000000 | 118,959 s |
| Team-native + hybrid-fit | 31 | 2,545230 | 101,961 s |

Ở block `c4-team` riêng, proposal cuối 32 bộ và snapshot 31 bộ qua hậu kiểm sau deadline. Score của block đó là 0 bộ cho Team và 16 bộ cho A1. Parent hybrid-fit đạt 33 bộ trên cùng input ở C2 với ngân sách 30 giây và seed `306321`. Bằng chứng ghép cặp C4 xác định nút thắt admission trên một ca chọn trước. Câu hỏi về lợi thế search của từng kernel trên nhiều ca cần D2 và D3. [Hậu kiểm C4](../../V063/A3-A4/EXPERIMENT_LEDGER/team-cutoff-diagnostics.json) · [C2](../../V063/A3-A4/COMPONENT_ABLATION.md)

## Nơi ghi kết quả D1–D3

| Pha | Phép so theo manifest A5 | Nơi tra khi pha được đóng |
|---|---|---|
| D1 · cùng witness, đích `k+1` | `d1-team-cold`, `d1-team-warm` và `d1-direct`. Ghép theo input và seed. Đọc riêng seed import, native miss, admission và gain. | `CROSS_SOLVER_STATE_TRANSFER.md`, `COMPONENT_ABLATION.md` |
| D2 · fresh 30 giây | `team-native-hybrid-fit` đóng băng, `team-improved`, `nestcore` và các anchor Parent hybrid-fit, Hybrid warm-angle. | `COMPONENT_ABLATION.md`, với kits, WA có penalty, time-to-first/best và tỷ lệ hợp lệ theo nhóm hình học. |
| D3 · fresh 120 giây | Arm Team được chọn qua D2, portfolio tích hợp và hai anchor đóng băng, ghép cùng input và hai seed theo manifest cuối. | `INTEGRATED_120S_RESULTS.md`, scorecard toàn bộ block và phân tích common-valid bổ sung. |

Bảng `EXPERIMENT_LEDGER/results.csv` dùng tên input chính thức, arm, seed, budget, kits, WA, runtime, status, deadline và cleanup. Dữ liệu phân tích action-level nối theo mã lượt và action. Thu thập Job wall/CPU, peak memory, số luồng thực tế, thời điểm native báo quota, conversion và verified gain. Trường native `search_seconds` ghi hạn tìm kiếm đã cấp. Phần chênh search, compression và startup cần đo kiểm soát riêng trước khi suy ra scaling theo luồng. [Danh mục ca](CASE_REGISTRY.json) · [Script khóa manifest](../../../scripts/r07/v064_campaign.py)
