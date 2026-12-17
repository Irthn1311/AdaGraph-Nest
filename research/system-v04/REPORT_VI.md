# AdaGraph-Nest v0.4 · System-wide Optimization & Adaptive Intelligence

## Phạm vi và đối chứng

Chiến dịch giữ thiết kế R0.7 và sáu nguyên tắc nghiên cứu. D0–D6 có đường chạy độc lập. Bộ điều phối giữ incumbent đơn điệu, chỉ commit byte khớp với token của verifier độc lập và giữ fallback dưới cùng deadline. D6-base và E0 tĩnh cold xuất hiện xuyên suốt. Screen đầu dùng E0 cold bắt đầu với D6. Holdout dùng lại thứ tự E0 cold của v0.3 gồm D0, D6, D2, D4, D3, D1, D5. Từng manifest ghi rõ thứ tự và lát thời gian.

I0/I1 được đối chiếu với phiên PowerShell trên chính laptop, I2–I7 với báo cáo, Git và ledger đã lưu. Checkpoint local v0.3 là `dd33131cab8ed398b7de36cc43ddec10bcf90b74`. Tag công khai `public-v0.3` có cùng cây mã với checkpoint đó. Nhánh local giữ lịch sử đầy đủ. Các lane mã nguồn triển khai song song. Benchmark chạy tuần tự trong Job Object, với cùng CPU logic và giới hạn commit toàn cây 768 MiB. Recheck độc lập nằm ngoài thời gian solver. [Checkpoint công khai v0.3](https://github.com/Irthn1311/AdaGraph-Nest/tree/public-v0.3) · [Bằng chứng v0.3](https://github.com/Irthn1311/AdaGraph-Nest/blob/research/system-v0.3/research/system-v03/EVIDENCE.md)

## Implementation

| Hướng | Nhánh và commit | Thay đổi |
|---|---|---|
| S1 · D6 | `impl/v04-s1-d6`, `457cf8c`, `7ba6206` | Giữ D6-base. ILS chọn blocker theo vi phạm, thử khoảng trống, bảo toàn cụm warm, perturbation và restart. Biến thể grid chỉ thay broad phase proxy và giữ lịch search của D6-base. |
| S2 · Graph | `impl/v04-s2-graph`, `ce36ce2` | Quorum, lazy, spatial, incremental và reuse được giữ. Thêm bitset hữu hạn, forward propagation trên xung đột đã biết và cache có giới hạn. Điều kiện UNSAT giữ đúng snapshot, pool, quota, hình học và số vị trí cũ được phép bỏ. |
| S3 · Adaptive | `impl/v04-s3-adaptive`, `31e76cd` | E2 ghi xác suất chọn cho toàn menu. E3 ước lượng gain đã xác minh mỗi giây từ hazard và magnitude, với guard theo engine, nguồn, đích và horizon. E4 cập nhật hazard cục bộ, có giới hạn và reset theo input. |
| S4 · Hợp tác | `impl/v04-s4-transfer`, `ca3c744` | Cold, own và shared. Xếp nguồn theo dải trống có tính khe cắt và retention với receipt. Replay cùng tiền tố archive, với D6 → D4/D5 và D0/D1 → D6 khi có nguồn đã xác minh. |
| S5 · Runtime | `impl/v04-s5-runtime`, `32b5597`, tích hợp `9dea244`, `9e3322f`, `b207658` | Reserve dựa trên tail quan sát, reset sau timeout, cap cho đích lớn mới và slicing tùy chọn. Thêm D2 fallback qua verifier byte và crop D3 theo subset đúng quota. Thêm lấy mẫu working set. |
| S6 · Thực nghiệm | `impl/v04-s6-data`, `230ffcd` | Converter, registry, hash, audit hình dạng và split theo nguồn trước khi chạy solver. Các pha development và holdout có ledger riêng. |

Việc dùng lưới CPU dựa trên lượng check proxy quan sát được. Native/SIMD/GPU và các mô hình CP/IP cần benchmark thích hợp trước khi chọn. Reuse graph được đo trong cùng tiến trình và tại khóa hình học hợp lệ. Chuyển subset pose, motif, pool và vùng trống có hợp đồng riêng còn cần thí nghiệm.

## Dataset và quyền sử dụng

Development lấy mẫu từ garment, AlmaCAM và bộ training cuộc thi lưu local, cùng bản vẽ Stanford VPD và HVGene. Holdout mới gồm bốn kit từ WikiHouse Skylark và ORP, với ba kit Skylark có chung family. Tetrinest I7 là dữ liệu lịch sử đã quan sát. Registry ghi số loại, số mảnh, tỷ lệ đĩa, số đỉnh, độ lõm theo solidity và phần diện tích mỗi bộ.

Converter lấy contour ngoài, dùng tỉ lệ chung cho mỗi kit và xử lý trong hình học tấm R0.7. Audit kiểm chồng lấn hình dạng với các register trước và cả bộ training cuộc thi, rồi kiểm lại sau khi làm tròn. Catalog chứa URL và SHA-256. Bộ công bố dùng mã converter, provenance, hash và số liệu tổng hợp. CAD gốc, dữ liệu thi và binary native giữ trong các thư mục local theo quyền sử dụng. [WikiHouse tại commit nguồn](https://github.com/wikihouseproject/Skylark/blob/3684e1669ac2b70e8afe8c859a6178c9982e3502/README.md) · [Quy tắc thiết kế và giấy phép ORP](https://openroboticplatform.com/designrules) · [ESICUP CC0](https://github.com/ESICUP/datasets/blob/154a8f006a8e72f65d734f2d1e36777f678f31f8/LICENSE)

Working set của cây tiến trình được lấy mẫu khoảng 100 ms một lần, có thể bỏ lỡ đỉnh giữa các mẫu và cộng trùng trang dùng chung. Job high-water commit là bộ đếm riêng và dùng một cap do Job Object cưỡng chế. [Windows process memory counters](https://learn.microsoft.com/en-us/windows/win32/api/psapi/ns-psapi-process_memory_counters)

## Correctness và backend native

Suite trước freeze đạt 356 pass và 1 skip. Suite của checkpoint công bố 177379f đạt **359 pass**, gồm phép parity đã chạy lại trên 79 byte ứng viên lịch sử với verifier baseline và token đã lưu. Các phép đọc lại token holdout khớp toàn bộ 60 hàng với SHA-256 stdout, số bộ, WA và mã băm input. Hai backend native được pin và 5 probe tập trung D2/D3 đạt.

D2 strict yêu cầu khe 1 mm và inset tường 0 mm. Slack yêu cầu 1,0625 mm và 0,0625 mm ở backend. Đầu ra của cả hai qua kiểm định tấm thật với khe ít nhất 1 mm. Ở ca biên chạy lại, strict trả 0, strict bật fallback và slack trả đúng 2 bộ qua verifier byte. D3 hướng cố định lỗi khởi tạo ở chiều cao native 1.502 mm. Với chiều cao 1.502,125 mm, backend tạo dải hai bản sao. Crop cũ trả rỗng và crop theo subset giữ được 1 bộ qua verifier trên tấm danh nghĩa.

GitHub API của repo training chỉ trả README và train ở root, với trường giấy phép trống. PackingSolver tại pin và wheel Spyrrow đã kiểm đều có thông báo MIT. Checker chính thức và quyền dùng các backend trong bài dự thi còn cần BTC xác nhận. Phạm vi đã kiểm là checker tham chiếu R0.7 trên laptop. [Nguồn training](https://github.com/miqua2308/ITHackathon) · [Giấy phép PackingSolver tại pin](https://github.com/fontanf/packingsolver/blob/43062ab1acda30b605fb406e0318a6a2eee1dbb0/LICENSE) · [Spyrrow 0.10.0](https://pypi.org/project/spyrrow/0.10.0/)

## Exploratory performance trước mở holdout

Ở sáu lượt profile ngân sách 15 giây, D6-ILS đạt 2 bộ trên gardeyn1-kit01, D6-base đạt 1. Hai bên đạt 4 ở gardeyn8-kit02. Trên lượt D6-base garment, incident proxy khoảng 4,77 giây trong 7,38 giây sweep và khoảng 1,20 triệu cặp. Incident lồng trong sweep. Kết quả dẫn tới grid CPU, đối chiếu danh sách cặp sau di chuyển và byte trên ca thành công dưới deadline trước khi đo.

27 lượt thu E2 đầu tiên đều valid. Model đầu có 37 action train và 49 calibration. Likelihood có 2 event train trong horizon và 7 event calibration. Mean survival NLL calibration chuyển từ 0,4993 xuống 0,4563. Brier ở horizon chỉ có hai action đủ quan sát để tính. Model đầu có support đủ gain ở D6 cold gap 1. Thu thập thêm độ phủ được tách khỏi quy tắc chọn ứng viên holdout.

Screen 18 giây có 80/80 lượt valid, từ 8 ca và 5 family development. D6-ILS warm đạt 28 bộ, tổng WA **42,52971 m²**, so với D6-base cold đạt 19 bộ và **52,52157 m²**. D6-ILS warm thắng 6 và hòa 2 ở một seed. E1 shared đạt WA 52,05681 và D6+D4 đạt 52,94637 m². D5 compact và hai hybrid có D5 đạt WA cao hơn D6-base trên cohort này. Phép so mạnh nhất đổi đồng thời search và warm start. Các ablation sau giữ arm riêng cho từng yếu tố.

Sáu lượt development ngân sách ngoài 120 giây đều valid. D6-base dừng khoảng 103,6 giây và D6-measured khoảng 110,1 giây, cùng đạt 4 bộ ở gardeyn8-kit02 và 0 ở gardeyn4-kit01. Lát dành cho verifier vẫn là 6 giây trong các lượt này. Thời gian thêm chủ yếu đến từ reserve xuất và thu hồi nhỏ hơn. Trên gardeyn8-kit02, drain tối đa đo được là 1,69 giây với base và 1,55 giây với measured. E0 cold đạt 4 và 1 bộ trên hai ca. D4 cold commit bộ đầu ở gardeyn4-kit01 khoảng 84,5 giây tính từ entry solver. Ở gardeyn8-kit02, D4 và D5 đều góp một lần tăng trước khi D6 commit bộ thứ tư.

### Cơ chế graph và bộ điều phối trong các ablation đầu

Trên ba lượt kiểm pool lịch sử 1.472 vị trí ở k=2, D5 quorum cho nghiệm qua verifier trong khoảng 0,08–0,10 giây search ở profile compact với quorum. Ordered dùng hết 3 giây. Các lượt lịch sử dùng miền và revision liên quan, nên chứng cứ về pool thực tế đa dạng đến từ lượt sinh mới. Ở pool garment k=1, D4 và quorum đạt khoảng 0,14–0,16 giây search. Ở pool AlmaCAM k=3, hai cơ chế đạt khoảng 0,37–0,41 giây. Pool fabrication k=2 trả UNKNOWN trong lát 2 giây. Dựng graph trên ba pool mới lần lượt khoảng 1,5–1,7 giây, 2,5–2,6 giây và 0,14–0,15 giây.

Ở đối chứng priming sang revision mới trên cùng miền hình học, build ở profile compact giảm từ 1,7602 xuống 0,1096 giây với 230 hit quan hệ primitive. Phép đo trả cả chi phí priming. Các nhánh incremental và reuse không giảm build tương đương trong điều kiện đó. Bảng bitset chưa hoàn tất ở nhiều pool lớn do cap vertex hoặc deadline tiền xử lý, và đường quorum tiếp tục từ trạng thái được phép. Ở pool nhỏ hơn cần đo riêng khả năng hoàn tất và reuse bitset.

Screen model ban đầu 32/32 lượt valid. Chạy E3 và E4 trên cả menu rộng và menu D0/D2/D6 ghi 80 dispatch fallback E1 và 0 dispatch dùng estimate. Kết quả chất lượng của các arm này là bằng chứng về đường fallback. Lượt thu thêm chọn miền thử scorer hoàn toàn từ support development.

### Tách search và warm start ở ngân sách ngắn

Screen 9 giây có 256/256 lượt valid. So trên 16 block, D6-ILS cold thắng 10 và hòa 6 trước D6-base cold, giảm tổng WA 22,092015 m². D6-base warm hòa 14 và thua 2 trước D6-base cold. Khi giữ nguyên ILS, warm thắng 1, hòa 11 và thua 4 trước cold, với tổng WA cao hơn 3,611734 m². D6-grid hòa 15 và thua 1 trước D6-base cold. Grid có đối chứng riêng nhằm tách proxy nhanh hơn khỏi chất lượng cuối dưới deadline.

Ở cùng lịch ưu tiên D6, E0 shared thắng 1 và hòa 15 trước E0 cold. E1 shared hòa E1 cold ở cả 16 block. Replay offline 33 menu ưu tiên khoảng trống giữ đúng 23 lựa chọn có nguồn. Cả 23 trùng incumbent ranking ở các ca đã quan sát. Vì vậy hiệu ứng của chính cơ chế xếp nguồn còn cần một miền mà hai xếp hạng chọn khác nhau. Screening ngắn tách được hiệu ứng neighborhood, còn cấu hình ILS warm được kiểm chứng ở ngân sách dài trong một cohort riêng.

Sau khi thu thêm 52 lượt, model mở rộng có 112 action train và 151 calibration. Trong likelihood có 4/36 gain (train/calibration). Số nhãn tại horizon tăng từ 2 lên 18 trong calibration. Cold chiếm 262/263 action của artifact mở rộng. Support đủ cho hai lát 2,16 và 3,00 giây ở D6 cold tại gap 1, nên kết quả mở rộng đo quyết định thời lượng ở một engine.

Ở đối chứng một engine này, E3 và E4 mỗi bên dùng estimate ở 4 dispatch, sau đó fallback 12 dispatch. E0, E1, E3 và E4 cùng đạt 4 bộ trên bốn block. Trong 16 lượt riêng trên hai ca development đã từng trả 0 với D6-base, E3 có 16 dispatch chấm điểm. E4 có 4 dispatch dùng prior và 12 dispatch dùng online hazard sau cập nhật. Bốn profile đều kết thúc ở 0 bộ trên cohort khó. Đây là bằng chứng E4 chạy và cập nhật thật trong một invocation, còn giá trị chất lượng bổ sung của E4 chưa được xác nhận.

Trong 12 lượt profile 18 giây trên hai ca development và hai seed, grid giảm số cặp proxy mỗi lượt từ khoảng 2,15–3,16 triệu xuống 0,14–0,18 triệu. Trung vị incident giảm từ 5,30 xuống 4,30 giây và tốn thêm khoảng 0,32 giây cho lookup. CPU toàn job trung vị là 10,48 giây với base và 10,83 giây với grid. Grid hơn base 1 bộ ở một block và hòa ba block vẫn trong cùng ngân sách. ILS đạt lần lượt 3, 3, 4, 4 bộ trên các block tương ứng theo hai ca. Dữ liệu này xác định lợi ích bên trong proxy, cùng chi phí của phần pipeline còn lại.

Hai replay D6→D4 giữ toàn bộ 28/28 và 40/40 vị trí nguồn, cùng đạt 2 bộ như cold. Wall warm lần lượt khoảng 6,18 và 6,34 giây so với 3,92 và 3,86 giây cold. Replay D0/D1→D6 còn có ca giữ từ 0 đến 22 vị trí và hòa về số bộ với cold. Đây là phép so cùng đích và seed, với byte nguồn đóng băng. Bằng chứng cho từng cặp thuộc đúng trạng thái nguồn và miền đầu vào đã replay.

Đối chứng profiling 120 giây bổ sung trên gardeyn8-kit02, seed 601, dùng bốn arm cùng tham số lát 10,5 giây. D6-base cold đạt 4 bộ, D6-base warm đạt 5, D6-ILS warm đạt 6, và D6-grid measured đạt 4. WA lần lượt là 6,032577, 5,290721, 4,548866 và 6,032577 m². Bộ tốt nhất của ILS đến khoảng 93,22 giây. Đây là một ca development, cho thấy warm và ILS có thêm ích lợi ở lượt dài này.

| Profile 120 giây | Worker job (s) | Search (s) | Engine import (s) | Drain verifier (s) | Kernel verifier (s) | Đọc frame (s) | Serialize (s) | Archive (s) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| D6-base | 100,06 | 93,61 | 3,13 | 2,83 | 1,70 | 0,070 | 0,043 | 0,124 |
| D6-warm | 98,47 | 91,37 | 3,36 | 4,33 | 2,85 | 0,080 | 0,065 | 0,135 |
| D6-grid measured | 106,25 | 99,91 | 3,09 | 2,87 | 1,65 | 0,075 | 0,042 | 0,083 |
| D6-ILS warm | 97,94 | 90,55 | 3,51 | 4,61 | 2,85 | 0,119 | 0,097 | 0,209 |

Search và import nằm trong worker job. Kernel nằm trong thời gian drain. Khởi động process, đọc frame, serialize, archive và flush đã lưu trong các phase receipt. Search là phần lớn thời gian trong mẫu này. Working set lấy mẫu của bốn arm khoảng 77,0–79,2 MiB.

Trong ablation pool thinned theo quy tắc 12 ứng viên mỗi loại, bitset hoàn tất ở pool fabrication 60 vị trí, dùng 2.976 byte mask và có một cache hit khi chuyển revision và target. Đối chứng quorum và compact cùng báo UNSAT về quota cho pool thinned đó. Kết quả hẹp này xác nhận đường tạo và reuse table. Giá trị tìm kiếm trên pool lớn vẫn phụ thuộc chi phí tiền xử lý. Trên pool garment 120 vị trí, bảng chưa hoàn tất trong hạn tiền xử lý.

## Cấu hình dự thi sơ bộ theo bằng chứng hiện có

D6-ILS warm có WA thấp nhất ở từng ngân sách đã khóa. Ở 120 giây, arm này đạt 16 bộ và 12,542689 m² qua bốn block. E0 cold đạt 15 bộ và 13,913402 m². D6-base đạt 12 bộ và 18,025544 m². So ghép cặp ở 120 giây, ILS warm thắng 2/hòa 2 trước D6-base và thắng 1/hòa 3 trước E0 cold. Chênh lệch đến từ Skylark. Ba cấu hình đều đạt 4 bộ ở cả hai seed ORP. Mức độ chắc chắn về bài thi còn phụ thuộc checker chính thức và job mới độc lập.

Cấu hình sơ bộ là D6 standalone, anytime E0, `--d6-variant ils --sharing own --action-seconds 7.5`, với solver 118 giây bên trong ngân sách ngoài 120 giây của phép đo này. D6-base cold và E0 cold là đối chứng cạnh tranh. Reserve đo và grid tiếp tục là tùy chọn ablation, còn E3/E4 cần độ phủ action và số lượt scorer thực sự ra quyết định trước khi xét mặc định.

Trong replay D5 mở graph profile từ CLI lần đầu, repair._run chuyển đồng thời geometry tường minh và workspace có geometry riêng. Contract từ chối cấu hình này và parent trả fallback hợp lệ. Đây là lỗi tích hợp tùy chọn, được giữ trong ledger replay ban đầu. Bản sửa 177379f trao quyền dựng hình học graph cho workspace khi tùy chọn bật, và có regression qua chính worker cùng verifier. Holdout dùng graph mặc định, với nguyên code và ledger đã khóa tại 39fde17. Bản mã công bố tích hợp bản sửa sau mốc đo đó. Sau bản sửa D5 workspace, replay k=2 trên AlmaCAM đạt 2 bộ ở cả cold và warm. Trên garment, cold đạt 2 bộ và warm trả fallback 0. Biến thể warm vì vậy tiếp tục cần đánh giá theo nguồn và miền thay vì gộp mọi handoff thành một lợi ích.

## Vấn đề còn mở và kế hoạch v0.5

Mở rộng kiểm chứng tới nhiều job độc lập với geometry gần tập thi và xác minh checker, quyền backend cùng chính sách máy chấm. Đo riêng tác dụng ILS, grid, nguồn và phối hợp nhiều engine theo độ khó tăng k. Thu thêm trace theo engine, nguồn và lát thời gian, ưu tiên các miền có support thật. Đánh giá candidate pruning, decomposition và tối ưu tổ hợp ở từng miền hữu hạn. Giữ cơ chế so sánh trên cùng deadline, kiểm định và scope.

## Tổng hợp kết quả thực tế

Harness ghi 567 lượt, 567 đầu ra valid. Nghiệm fallback có thể chứa 0 bộ. First gain đo thời điểm đạt bộ đầu tiên qua xác minh.

### Screen standalone và danh mục phối hợp 9 giây

| Ngân sách | Cấu hình | Valid | Bộ | WA (m²) | First gain p50 (s) | Best gain p50 (s) | Wall p50 (s) | CPU p50 (s) | Job commit max (MiB) | Working set max (MiB) |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 9 s | D0-base | 16/16 | 10 | 124,824241 | 1,392 | 1,674 | 5,865 | 5,055 | 41,0 | — |
| 9 s | D1-base | 16/16 | 10 | 125,472369 | 2,031 | 2,122 | 5,852 | 4,930 | 39,9 | — |
| 9 s | D2-base | 16/16 | 15 | 136,023085 | 2,092 | 4,099 | 5,767 | 4,430 | 76,5 | — |
| 9 s | D3-base | 16/16 | 5 | 131,285972 | 2,478 | 4,009 | 5,553 | 4,273 | 64,6 | — |
| 9 s | D4-base | 16/16 | 21 | 117,266430 | 2,037 | 4,534 | 5,882 | 4,805 | 68,1 | — |
| 9 s | D5-base | 16/16 | 18 | 121,848254 | 2,042 | 4,622 | 5,872 | 4,867 | 68,5 | — |
| 9 s | D6-base | 16/16 | 32 | 115,565491 | 1,296 | 2,111 | 5,867 | 4,461 | 43,5 | — |
| 9 s | D6-grid | 16/16 | 30 | 116,157549 | 1,276 | 1,934 | 5,880 | 4,383 | 43,8 | — |
| 9 s | D6-ils | 16/16 | 43 | 93,473476 | 1,404 | 4,539 | 5,908 | 4,250 | 43,9 | — |
| 9 s | D6-ils-warm | 16/16 | 39 | 97,085210 | 1,336 | 2,835 | 5,894 | 4,352 | 45,3 | — |
| 9 s | D6-warm | 16/16 | 29 | 116,575341 | 1,328 | 1,881 | 5,867 | 4,461 | 43,5 | — |
| 9 s | E0-cold | 16/16 | 23 | 114,622281 | 2,110 | 4,702 | 5,846 | 4,500 | 53,9 | — |
| 9 s | E0-cold-D6-first | 16/16 | 18 | 117,115843 | 1,249 | 1,744 | 5,867 | 4,664 | 55,1 | — |
| 9 s | E0-shared | 16/16 | 19 | 114,265846 | 1,332 | 1,875 | 5,879 | 4,688 | 46,1 | — |
| 9 s | E1-cold | 16/16 | 16 | 117,707902 | 2,054 | 2,054 | 5,869 | 4,781 | 50,4 | — |
| 9 s | E1-shared | 16/16 | 16 | 117,707902 | 2,110 | 2,110 | 5,882 | 4,820 | 43,3 | — |

### Đối chứng trên graph hữu hạn

| Pool | Engine | Profile | Search | Kết quả | Dựng (s) | Search (s) | Checks hình học | Hit bitset |
|---|---|---|---|---|---:|---:|---:|---:|
| graph-generated-almacam-k3, 2688 | D4 | spatial | D4 | VERIFIED_SAT | 2,612 | 0,370 | 389 | 0 |
| graph-generated-almacam-k3, 2688 | D4 | compact | D4 | VERIFIED_SAT | 2,598 | 0,406 | 389 | 0 |
| graph-generated-almacam-k3, 2688 | D5 | spatial | quorum | VERIFIED_SAT | 2,546 | 0,379 | 389 | 0 |
| graph-generated-almacam-k3, 2688 | D5 | spatial | compact | VERIFIED_SAT | 2,544 | 0,367 | 389 | 0 |
| graph-generated-almacam-k3, 2688 | D5 | compact | quorum | VERIFIED_SAT | 2,599 | 0,410 | 389 | 0 |
| graph-generated-almacam-k3, 2688 | D5 | compact | compact | VERIFIED_SAT | 2,595 | 0,407 | 389 | 0 |
| graph-generated-fabrication-k2, 512 | D4 | spatial | D4 | UNKNOWN | 0,149 | 2,000 | 339 | 0 |
| graph-generated-fabrication-k2, 512 | D4 | compact | D4 | UNKNOWN | 0,150 | 2,000 | 339 | 0 |
| graph-generated-fabrication-k2, 512 | D5 | spatial | quorum | UNKNOWN | 0,150 | 2,000 | 320 | 0 |
| graph-generated-fabrication-k2, 512 | D5 | spatial | compact | UNKNOWN | 0,142 | 2,000 | 2186 | 0 |
| graph-generated-fabrication-k2, 512 | D5 | compact | quorum | UNKNOWN | 0,153 | 2,000 | 320 | 0 |
| graph-generated-fabrication-k2, 512 | D5 | compact | compact | UNKNOWN | 0,154 | 2,000 | 2021 | 0 |
| graph-generated-garment-k1, 960 | D4 | spatial | D4 | VERIFIED_SAT | 1,550 | 0,142 | 73 | 0 |
| graph-generated-garment-k1, 960 | D4 | compact | D4 | VERIFIED_SAT | 1,593 | 0,157 | 73 | 0 |
| graph-generated-garment-k1, 960 | D5 | spatial | quorum | VERIFIED_SAT | 1,614 | 0,149 | 73 | 0 |
| graph-generated-garment-k1, 960 | D5 | spatial | compact | VERIFIED_SAT | 1,744 | 0,655 | 336 | 0 |
| graph-generated-garment-k1, 960 | D5 | compact | quorum | VERIFIED_SAT | 1,548 | 0,147 | 73 | 0 |
| graph-generated-garment-k1, 960 | D5 | compact | compact | VERIFIED_SAT | 1,545 | 0,649 | 349 | 0 |
| graph-i5-cold, 1472 | D4 | spatial | D4 | VERIFIED_SAT | 1,857 | 0,154 | 125 | 0 |
| graph-i5-cold, 1472 | D4 | compact | D4 | VERIFIED_SAT | 1,913 | 0,159 | 125 | 0 |
| graph-i5-cold, 1472 | D5 | spatial | ordered | UNKNOWN | 1,858 | 3,000 | 211 | 0 |
| graph-i5-cold, 1472 | D5 | spatial | quorum | VERIFIED_SAT | 1,719 | 0,082 | 103 | 0 |
| graph-i5-cold, 1472 | D5 | spatial | compact | VERIFIED_SAT | 1,752 | 0,856 | 588 | 0 |
| graph-i5-cold, 1472 | D5 | compact | ordered | UNKNOWN | 1,911 | 3,000 | 211 | 0 |
| graph-i5-cold, 1472 | D5 | compact | quorum | VERIFIED_SAT | 1,887 | 0,095 | 103 | 0 |
| graph-i5-cold, 1472 | D5 | compact | compact | VERIFIED_SAT | 1,728 | 0,837 | 626 | 0 |
| graph-i5-revised, 1472 | D4 | spatial | D4 | VERIFIED_SAT | 1,796 | 0,144 | 125 | 0 |
| graph-i5-revised, 1472 | D4 | compact | D4 | VERIFIED_SAT | 1,843 | 0,159 | 125 | 0 |
| graph-i5-revised, 1472 | D5 | spatial | ordered | UNKNOWN | 1,850 | 3,000 | 211 | 0 |
| graph-i5-revised, 1472 | D5 | spatial | quorum | VERIFIED_SAT | 1,751 | 0,102 | 103 | 0 |
| graph-i5-revised, 1472 | D5 | spatial | compact | VERIFIED_SAT | 1,851 | 0,845 | 622 | 0 |
| graph-i5-revised, 1472 | D5 | compact | ordered | UNKNOWN | 1,803 | 3,000 | 211 | 0 |
| graph-i5-revised, 1472 | D5 | compact | quorum | VERIFIED_SAT | 1,666 | 0,083 | 103 | 0 |
| graph-i5-revised, 1472 | D5 | compact | compact | VERIFIED_SAT | 1,569 | 0,833 | 676 | 0 |
| graph-i6-repair-k2, 1472 | D4 | reference | D4 | VERIFIED_SAT | 2,849 | 0,156 | 1445 | 0 |
| graph-i6-repair-k2, 1472 | D4 | spatial | D4 | VERIFIED_SAT | 1,908 | 0,152 | 125 | 0 |
| graph-i6-repair-k2, 1472 | D4 | compact | D4 | VERIFIED_SAT | 2,236 | 0,189 | 125 | 0 |
| graph-i6-repair-k2, 1472 | D5 | reference | ordered | UNKNOWN | 2,484 | 3,000 | 4377 | 0 |
| graph-i6-repair-k2, 1472 | D5 | reference | quorum | VERIFIED_SAT | 2,664 | 0,092 | 1298 | 0 |
| graph-i6-repair-k2, 1472 | D5 | reference | compact | VERIFIED_SAT | 2,347 | 0,837 | 1853 | 0 |
| graph-i6-repair-k2, 1472 | D5 | spatial | ordered | UNKNOWN | 1,860 | 3,000 | 211 | 0 |
| graph-i6-repair-k2, 1472 | D5 | spatial | quorum | VERIFIED_SAT | 1,799 | 0,087 | 103 | 0 |
| graph-i6-repair-k2, 1472 | D5 | spatial | compact | VERIFIED_SAT | 1,789 | 0,835 | 622 | 0 |
| graph-i6-repair-k2, 1472 | D5 | compact | ordered | UNKNOWN | 1,909 | 3,000 | 211 | 0 |
| graph-i6-repair-k2, 1472 | D5 | compact | quorum | VERIFIED_SAT | 1,836 | 0,088 | 103 | 0 |
| graph-i6-repair-k2, 1472 | D5 | compact | compact | VERIFIED_SAT | 1,888 | 0,845 | 613 | 0 |
| graph-reuse-after-revision, 1472 | D5 | incremental | compact | VERIFIED_SAT | 3,012 | 0,856 | 1761 | 0 |
| graph-reuse-after-revision, 1472 | D5 | reuse | compact | VERIFIED_SAT | 2,582 | 0,858 | 1786 | 0 |
| graph-reuse-after-revision, 1472 | D5 | compact | compact | VERIFIED_SAT | 0,110 | 0,771 | 645 | 0 |
| graph-thinned-fabrication-k2, 60 | D5 | spatial | quorum | UNSAT | 0,025 | 0,004 | 9 | 0 |
| graph-thinned-fabrication-k2, 60 | D5 | spatial | compact | UNSAT | 0,022 | 0,102 | 404 | 0 |
| graph-thinned-fabrication-k2, 60 | D5 | compact | quorum | UNSAT | 0,002 | 0,001 | 0 | 0 |
| graph-thinned-fabrication-k2, 60 | D5 | compact | compact | UNSAT | 0,002 | 0,000 | 0 | 1 |
| graph-thinned-garment-k1, 120 | D5 | spatial | quorum | UNSAT | 0,203 | 0,099 | 42 | 0 |
| graph-thinned-garment-k1, 120 | D5 | spatial | compact | UNSAT | 0,196 | 1,112 | 544 | 0 |
| graph-thinned-garment-k1, 120 | D5 | compact | quorum | UNSAT | 0,006 | 0,072 | 33 | 0 |
| graph-thinned-garment-k1, 120 | D5 | compact | compact | UNSAT | 0,006 | 1,039 | 563 | 0 |

Summary mỗi pool giữ riêng số đo sinh ứng viên, dựng, verifier, bộ nhớ và cache priming. UNSAT có phạm vi của bài toán hữu hạn đã khai báo.

### Độ phủ và hiệu chuẩn E2–E4

- [frozen-decision-model.json](frozen-decision-model.json) có 37 action train và 49 action calibration. Mean survival NLL 0,456. Brier 0,639 dựa trên 2 action đủ nhãn.
- [frozen-decision-model-expanded.json](frozen-decision-model-expanded.json) có 112 action train và 151 action calibration. Mean survival NLL 0,719. Brier 0,446 dựa trên 18 action đủ nhãn.

| Screen | Arm | Bộ | Tổng WA (m²) | Dispatch có estimate học |
|---|---|---:|---:|---:|
| learned-expanded-results | E0-expanded | 4 | 28,484553 | 0 |
| learned-expanded-results | E1-expanded | 4 | 28,484553 | 0 |
| learned-expanded-results | E3-expanded | 4 | 28,484553 | 4 |
| learned-expanded-results | E4-expanded | 4 | 28,484553 | 4 |
| learned-repeat-results | E0-repeat | 0 | 36,000000 | 0 |
| learned-repeat-results | E1-repeat | 0 | 36,000000 | 0 |
| learned-repeat-results | E3-repeat | 0 | 36,000000 | 16 |
| learned-repeat-results | E4-repeat | 0 | 36,000000 | 16 |
| learned-results | D6-base | 2 | 32,665743 | 0 |
| learned-results | E0-cold | 4 | 29,331486 | 0 |
| learned-results | E1-broad | 4 | 29,331486 | 0 |
| learned-results | E1-reduced | 4 | 29,331486 | 0 |
| learned-results | E3-broad | 4 | 29,331486 | 0 |
| learned-results | E3-reduced | 4 | 29,331486 | 0 |
| learned-results | E4-broad | 4 | 29,331486 | 0 |
| learned-results | E4-reduced | 4 | 29,331486 | 0 |

### Replay engine và nguồn

| Ca | Nguồn | Đích | Start | Bộ đã kiểm | Giữ vị trí | Wall (s) |
|---|---|---|---|---:|---:|---:|
| gardeyn8-kit02 | D6 | D4 k=2 | cold 39fde17 | 2 | — | 3,918 |
| gardeyn8-kit02 | D6 | D4 k=2 | warm 39fde17 | 2 | 28/28 | 6,175 |
| gardeyn8-kit02 | D6 | D5 k=2 | cold 39fde17 | 0 | — | 0,665 |
| gardeyn8-kit02 | D6 | D5 k=2 | warm 39fde17 | 0 | — | 0,718 |
| gardeyn1-kit01 | D6 | D4 k=2 | cold 39fde17 | 2 | — | 3,857 |
| gardeyn1-kit01 | D6 | D4 k=2 | warm 39fde17 | 2 | 40/40 | 6,336 |
| gardeyn1-kit01 | D6 | D5 k=2 | cold 39fde17 | 0 | — | 0,580 |
| gardeyn1-kit01 | D6 | D5 k=2 | warm 39fde17 | 0 | — | 0,628 |
| hvgene-hv-lv-enclosure-kit01 | D0 | D6 k=2 | cold 39fde17 | 0 | — | 5,759 |
| hvgene-hv-lv-enclosure-kit01 | D0 | D6 k=2 | warm 39fde17 | 0 | 0/11 | 5,773 |
| hvgene-hv-lv-enclosure-kit01 | D1 | D6 k=2 | cold 39fde17 | 0 | — | 5,765 |
| hvgene-hv-lv-enclosure-kit01 | D1 | D6 k=2 | warm 39fde17 | 0 | 0/11 | 5,780 |
| stanford-vpd-enclosure-kit01 | D0 | D6 k=3 | cold 39fde17 | 0 | — | 5,789 |
| stanford-vpd-enclosure-kit01 | D0 | D6 k=3 | warm 39fde17 | 0 | 0/16 | 5,772 |
| stanford-vpd-enclosure-kit01 | D1 | D6 k=2 | cold 39fde17 | 0 | — | 5,785 |
| stanford-vpd-enclosure-kit01 | D1 | D6 k=2 | warm 39fde17 | 0 | 0/8 | 5,796 |
| set_000636 | D1 | D6 k=2 | cold 39fde17 | 2 | — | 1,377 |
| set_000636 | D1 | D6 k=2 | warm 39fde17 | 2 | 10/31 | 1,339 |
| set_000783 | D0 | D6 k=3 | cold 39fde17 | 3 | — | 1,251 |
| set_000783 | D0 | D6 k=3 | warm 39fde17 | 3 | 22/32 | 1,172 |
| gardeyn8-kit02 | D0 | D6 k=2 | cold 39fde17 | 2 | — | 1,379 |
| gardeyn8-kit02 | D0 | D6 k=2 | warm 39fde17 | 2 | 0/28 | 1,646 |
| gardeyn8-kit02 | D6 | D5 k=2 | cold 177379f | 2 | — | 4,585 |
| gardeyn8-kit02 | D6 | D5 k=2 | warm 177379f | 2 | 28/28 | 6,299 |
| gardeyn1-kit01 | D6 | D5 k=2 | cold 177379f | 2 | — | 4,339 |
| gardeyn1-kit01 | D6 | D5 k=2 | warm 177379f | 0 | 0/40 | 5,847 |

Replay source ranking có 33 dispatch, 23 menu có nguồn và 0 lần chọn khác xếp hạng incumbent.

## Validated performance trên holdout đã khóa

Checkpoint đo `39fde17a54feabe32039b265e923c9e6e3f0ee35`. Ứng viên từ development là **D6-ils-warm**. Hai seed và registry được khóa trước lượt đầu. Ở 30 và 60 giây dùng bốn kit. Ở 120 giây dùng một kit đã định trước theo ID trên mỗi family.

| Ngân sách | Cấu hình | Valid | Bộ | WA (m²) | First gain p50 (s) | Best gain p50 (s) | Wall p50 (s) | CPU p50 (s) | Job commit max (MiB) | Working set max (MiB) |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 30 s | D6-base | 8/8 | 20 | 46,803628 | 1,522 | 4,510 | 20,274 | 16,375 | 45,3 | 78,5 |
| 30 s | D6-ils-warm | 8/8 | 32 | 33,316105 | 1,314 | 5,490 | 20,307 | 15,969 | 47,2 | 81,0 |
| 30 s | E0-cold | 8/8 | 23 | 43,474239 | 1,821 | 10,020 | 20,268 | 16,305 | 107,7 | 133,7 |
| 60 s | D6-base | 8/8 | 21 | 46,215666 | 1,726 | 5,039 | 47,799 | 39,234 | 45,3 | 78,8 |
| 60 s | D6-ils-warm | 8/8 | 34 | 31,357430 | 1,408 | 6,769 | 47,781 | 39,336 | 47,2 | 80,5 |
| 60 s | E0-cold | 8/8 | 27 | 41,122391 | 1,844 | 11,390 | 47,788 | 38,938 | 115,3 | 140,8 |
| 120 s | D6-base | 4/4 | 12 | 18,025544 | 1,432 | 7,128 | 103,648 | 88,359 | 43,8 | 76,6 |
| 120 s | D6-ils-warm | 4/4 | 16 | 12,542689 | 1,229 | 5,695 | 103,603 | 86,391 | 44,2 | 78,1 |
| 120 s | E0-cold | 4/4 | 15 | 13,913402 | 1,529 | 30,898 | 103,412 | 86,688 | 75,4 | 101,6 |

| Ngân sách | Arm | Thắng / hòa / thua trước D6-base | Tổng ΔWA (m²) |
|---|---|---:|---:|
| 30 s | D6-ils-warm | 6 / 2 / 0 | -13,487523 |
| 30 s | E0-cold | 3 / 5 / 0 | -3,329390 |
| 60 s | D6-ils-warm | 6 / 2 / 0 | -14,858237 |
| 60 s | E0-cold | 4 / 4 / 0 | -5,093276 |
| 120 s | D6-ils-warm | 2 / 2 / 0 | -5,482855 |
| 120 s | E0-cold | 2 / 2 / 0 | -4,112142 |

Giá trị theo family sau đây trung bình hóa seed trong từng job trước. Hai family là hai cụm cho diễn giải độ bất định.

| Ngân sách | Arm | Family | Mean ΔWA theo job (m²) |
|---|---|---|---:|
| 30 s | D6-ils-warm | orp-robotics-plates | 0,000000 |
| 30 s | D6-ils-warm | wikihouse-skylark-timber | -2,247920 |
| 30 s | E0-cold | orp-robotics-plates | 0,000000 |
| 30 s | E0-cold | wikihouse-skylark-timber | -0,554898 |
| 60 s | D6-ils-warm | orp-robotics-plates | 0,000000 |
| 60 s | D6-ils-warm | wikihouse-skylark-timber | -2,476373 |
| 60 s | E0-cold | orp-robotics-plates | 0,000000 |
| 60 s | E0-cold | wikihouse-skylark-timber | -0,848879 |
| 120 s | D6-ils-warm | orp-robotics-plates | 0,000000 |
| 120 s | D6-ils-warm | wikihouse-skylark-timber | -2,741428 |
| 120 s | E0-cold | orp-robotics-plates | 0,000000 |
| 120 s | E0-cold | wikihouse-skylark-timber | -2,056071 |

Holdout có 60/60 lượt valid qua recheck. 60 lượt giữ deadline và 60 lượt xác nhận thu hồi cây tiến trình. Working set có 26449 mẫu với 0 lỗi.

[Freeze](holdout-freeze.json) · [30 giây](verified-run-ledger.json) · [60 giây](verified-run-ledger.json) · [120 giây](verified-run-ledger.json)
