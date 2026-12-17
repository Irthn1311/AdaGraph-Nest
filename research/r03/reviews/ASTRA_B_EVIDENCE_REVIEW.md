# ASTRA B · Phản biện thiết kế R0.2 và kiểm toán pilot P0/P1

**AdaGraph-Nest · 17/12/2026 · Đóng băng trước C**  
**Phạm vi** — Đọc mã, đối chiếu hiện vật và tính lại số liệu lịch sử (post-hoc audit). Không chạy solver, checker, unit test hay benchmark mới.

## 1. Quyết định và mức tin cậy

**Giữ nền giải theo số bộ. Chưa duyệt triển khai toàn bộ kiến trúc hai đồ thị và bộ điều phối thích nghi.** Tôi chọn một chương trình có ba việc chính. Dựng nhanh nghiệm dự phòng, dành phần lớn thời gian cho một bộ giải hình học mạnh, rồi chỉ thử sửa nông khi một phương án gần đạt mục tiêu thực sự còn thiếu ít mảnh. Phần sửa phải thắng chi phí cơ hội của việc cho bộ giải chính chạy tiếp.

### Ba phát hiện quyết định thứ tự đầu tư

1. **Nền P0 portfolio + Sparrow (B1) mang lại phần lớn chênh lệch đã quan sát.** Từ 193 lên 208 bộ, giảm 5,550408 m² vải thừa trên 12 test. P0 vẫn cung cấp 44 bộ ở ba test không có lần gọi Sparrow nào trả về đầy đủ trên tấm. Độ tin cậy cao về số liệu lịch sử, thấp về lợi thế khi cân bằng thời gian.
2. **Graph và Extra đều đạt 209 bộ. Graph có tổng WA thấp hơn 238.264,8452 mm².** Graph lấy thêm một bộ lớn ở 017, đúng ca Extra bị ngắt. Extra lấy thêm một bộ nhỏ hơn ở 002. Bỏ riêng 017 thì dấu đảo. Không thể quy phần hơn này cho đồ thị, chiến lược theo thiếu hụt hay khả năng tổng quát hóa.
3. **19/22 lượt sửa dùng lại một dải đã thành công ở đúng số bộ hiện giữ.** Chúng tiêu thụ 88,9% thời gian ghi trong các lượt sửa và không tăng số bộ lần nào. Chỉ ba lượt xuất phát từ dải thất bại có mục tiêu cao hơn một bộ. Ở ca thắng duy nhất, cách chèn từng mảnh có di dời vật cản cũng hoàn thành 13 bộ. Ưu tiên đầu tiên của tôi là chọn đúng trạng thái để sửa và kiểm soát thời gian.

**Tôi tin chắc** vào các phép cộng, quan hệ nguồn–kết quả trong gói và các nhánh điều kiện đọc được. **Tôi chưa thể xác nhận** tính hợp lệ theo checker BTC, tốc độ trên PC, hiệu quả ở 120 giây, nghiệm gần tối ưu hay thứ hạng thi. H1–H4 của thiết kế là giả thuyết hợp lệ để kiểm định. Không có giả thuyết nào đã được xác nhận bằng so sánh nhân quả trong B.

### So với quan điểm A

Bản A ghi nhận lựa chọn ban đầu ở §1.

> **Tôi chọn giải bài toán “thêm được một bộ nữa không?” trên tấm cố định.** Đầu tiên, dựng nhanh một sơ đồ hợp lệ. Sau đó cho phép dịch và xoay lại cả những mảnh đã xếp để nhận đủ số lượng của mục tiêu tiếp theo. Luôn giữ riêng bản JSON tốt nhất đã kiểm. Tôi sẽ thử một bộ giải khả thi có sẵn làm đối chứng mạnh ngay từ đầu.

| Vấn đề | Sau B | Bằng chứng làm thay đổi hoặc giữ nhận định |
|---|---|---|
| Mục tiêu và nghiệm dự phòng | Giữ A | Ba nghiệm B1 trùng tệp P0 từng byte. Một pipeline chỉ nhận lần giải toàn cục thành công có thể bỏ mất nghiệm tốt. |
| Solver thử đầu tiên | Nâng Sparrow chuyển từ dải lên làm mốc thực dụng đầu tiên. Giữ PackingSolver feasibility là đối thủ bắt buộc nếu tương thích. | A ưu tiên kiểm PackingSolver trước. B đã có đường tích hợp Sparrow và log 47 lần gọi, chưa có so sánh hai bộ giải. Thay đổi thứ tự tích hợp, chưa xếp hạng chất lượng. |
| Cách sửa | Ưu tiên chèn trực tiếp rồi chèn từng mảnh có di dời, sau khi chọn đúng cửa sổ. | 017 cho thấy đường sửa nông khả thi. 399 cho thấy số mảnh thiếu nhỏ chưa đủ dự báo thành công. |
| Mẫu lặp và chọn nhiều vị trí cùng lúc | Duy trì mẫu lặp là đối thủ độc lập. Hạ ưu tiên viết bộ chọn tổ hợp riêng. | P0 chỉ dùng hộp bao. Pilot không kiểm phương án mẫu của A. Tại 017, single và joint chỉ khác hai bản ghi cuối trong 377 mảnh. |
| Khả năng dùng lại thư viện | Cụ thể hơn A về phiên bản, cách khởi tạo và khoảng cách tường | Đã đọc mã theo tag của spyrrow và jagua-rs. Chi tiết ở §5. |

**Quy ước.** P1 dưới đây là pilot lịch sử, khác tên phương án P1 ở A. B1 là nhánh lai trong log. Các nhãn B1S, B1P, B1PK trong kế hoạch không tự động tương ứng với các nhánh đã chạy.

## 2. Chuỗi bằng chứng

- Bản A gốc `ASTRA_A_INDEPENDENT_POSITION.md` có SHA-256 `de4cdb7a27cfc552ef5163524b81a94a264ffe18bdfefd7d5a08befb7591bd8c`, khớp bản đã lưu. Không sửa.
- ZIP B có SHA-256 `688da2618f424a864cae579c959b5c7d5d478262f11bdde1052f78b0d84556f8`. Đủ 230 mục được kê khai ngoài manifest, đúng kích thước và SHA-256. Mốc R0.2 `e31e0140…` là thông tin bàn giao trong `00_READ_FIRST.md`. Không truy cập kho dự án, nhánh nghiên cứu, ZIP C hoặc báo cáo diễn giải của Sol.
- Đã đọc `proposal/01_*`, `04_*`, `05_*` và đối chiếu R0.1 trong `proposal/historical_r01/`. Gọi tắt lần lượt là **S, D, F** cho ba tài liệu R0.2. Mọi tham chiếu mã dưới đây dùng số dòng tính từ 1. **P0/** và **P1/** là thư mục trong `historical/`.
- Đối chiếu tĩnh các tệp dùng chung. Năm tệp Python P0, gồm benchmark, solver, geometry, adapter và test_geometry, trùng bản cùng tên P1. Hai manifest đầu vào trùng nhau. `P1/p0_metrics.csv` là bản sao của `P0/results/metrics.csv`. Đã so mã blob Git của 12 đường dẫn train với [kho dữ liệu BTC](https://github.com/miqua2308/ITHackathon), khớp 12/12. Chỉ kiểm nhận dạng nguồn và phần đầu tệp, không tái tạo bộ dữ liệu. Theo `01_EVIDENCE_MAP.md`, P0 từng sửa cách duyệt sau pilot. Không thể coi mã hiện có là bằng chứng tái lập đúng từng lần chạy.
- **Post-hoc audit.** Dùng script đọc CSV, log từng dòng và JSON lưu kèm như bản ghi lịch sử. Ghép theo instance, mode và chỉ số raw. Cộng WA bằng thập phân, đối chiếu số bộ, thời gian, lỗi và các bộ đếm. Không import mã dự án. Không thực thi script đóng gói. Đã đọc `audit_metrics_only.py`, so với `metric_reaggregation.json` và `P1/p1_summary.json`.
- 24 dòng P0 khớp log, các trường chính khớp diagnostics. Mỗi log strong, aug, control có 12 bản ghi trùng JSON meta tương ứng. Các trường P1 đối chiếu được khớp CSV. Kiểm chéo diện tích ngầm định bằng $A_t=(9\,000\,000-WA_{P0,t})/n_{P0,t}$, có thể làm ở đây vì mọi P0 portfolio đều dương. Tính lại WA theo từng nhánh sai khác dưới $10^{-6}$ mm² mỗi dòng. Đây là kiểm tra nhất quán nội bộ, không phải đo độc lập diện tích từ đỉnh gốc.
- **Đọc cấu trúc đầu ra lưu sẵn.** 63 tệp kết quả gồm 24 P0, 12 incumbent, 12 harvest, 12 graph, 1 extra_solution và 2 chẩn đoán single/joint. Tổng 24.367 bản ghi mảnh tính cả bản sao tệp. Số nhóm, số lượng từng loại trong từng nhóm khớp mẫu bộ P0 cùng test, tổng loại và số mảnh khớp CSV. 47 raw strong và 7 raw extra khớp bội số mục tiêu theo mẫu đó. Không có `center` trong 47 raw strong. Không tái kiểm khoảng cách, phép khớp hay hình học từ tọa độ. Trùng số lượng nội bộ chưa chứng minh đúng input gốc hoặc đúng checker.

## 3. Tính lại từng test

Trong bảng, G0 là greedy P0, P là portfolio P0, S* là mục tiêu lớn nhất có `full_valid=true` trong các lần gọi strong. S* bằng 0 nghĩa là không có lần thành công trong lịch gọi đó. H bằng B1 trên cả 12 test. G là Graph sau H, E là Extra sau B1. Mỗi mã là ba chữ số cuối của tên tệp, ví dụ 017 là `set_000017`. Cột cửa sổ ghi số giữ lại sau lọc / số thực sự gọi sửa. Thiếu là số mảnh của cửa sổ xếp đầu **theo diện tích thiếu**. Thời gian là số giây tăng thêm sau B1, T chỉ tiến trình con Extra bị ngắt và giữ B1.

| Test | G0 | P | B1 | S* | G | E | Cửa sổ | Thiếu | Giây G | Giây E |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 000 | 24 | 25 | 27 | 27 | 27 | 27 | 3 / 2 | 12 | 4,305 | 3,528 |
| 001 | 20 | 21 | 21 | 0 | 21 | 21 | 0 / 0 | — | 0,155 | 3,606 |
| 002 | 22 | 22 | 24 | 24 | 24 | **25** | 4 / 2 | 26 | 4,442 | 3,572 |
| 017 | 10 | 12 | 12 | 0 | **13** | 12 | 2 / 1 | 5 | 0,757 | 4,007 T |
| 083 | 6 | 6 | 7 | 7 | 7 | 7 | 4 / 2 | 40 | 4,224 | 4,007 T |
| 154 | 14 | 15 | 16 | 16 | 16 | 16 | 2 / 2 | 22 | 4,284 | 3,994 |
| 250 | 26 | 26 | 31 | 31 | 31 | 31 | 4 / 3 | 27 | 4,791 | 4,004 T |
| 399 | 10 | 11 | 11 | 0 | 11 | 11 | 3 / 2 | 4 | 4,208 | 4,007 T |
| 512 | 6 | 6 | 7 | 7 | 7 | 7 | 3 / 2 | 39 | 4,221 | 3,452 |
| 645 | 21 | 22 | 23 | 23 | 23 | 23 | 2 / 2 | 22 | 4,232 | 4,007 T |
| 800 | 10 | 11 | 12 | 12 | 12 | 12 | 4 / 2 | 20 | 4,348 | 3,448 |
| 999 | 15 | 16 | 17 | 17 | 17 | 17 | 3 / 2 | 18 | 4,341 | 3,464 |

Nguồn đối chiếu là `P0/run.log`, `P0/results/metrics.csv`, `P1/p1_metrics.csv`, `P1/{strong,aug,control}_run.log` và `P1/{strong,aug,control}_results/set_XXXXXX/`. Tệp `attempts.json` thuộc strong, còn lượt sửa nằm trong `aug_results/.../meta.json → attempts[]`.

| Nhánh cuối | Tổng bộ | Tổng WA, mm² | Thắng / hòa / thua theo n | Trung vị giây của phần đo riêng |
|---|---:|---:|---|---:|
| Greedy | 184 | 39.651.071,228871 | — | 0,184 |
| Portfolio | 193 | 35.920.145,329697 | 8 / 4 / 0 so greedy | 0,265 |
| B1 | 208 | 30.369.737,324081 | 9 / 3 / 0 so portfolio | 9,946 |
| Harvest | 208 | 30.369.737,324081 | 0 / 12 / 0 so B1 | 0,206 |
| Graph | 209 | 29.851.060,711370 | 1 / 11 / 0 so B1 | 4,258, đã gồm harvest |
| Extra Sparrow | 209 | 30.089.325,556596 | 1 / 11 / 0 so B1 | 3,800 |

**So trực tiếp G với E.** G thắng/hòa/thua 1/10/1. Đặt $G_{WA}=\sum_t(WA_{E,t}-WA_{G,t})$, dương có lợi cho Graph. Từ 017 thu 518.676,6127105 mm², từ 002 mất 280.411,7674850 mm², còn **+238.264,8452255 mm²**. Đây là khoảng 0,792% WA của E, hoặc 0,221 điểm phần trăm sử dụng trên 12 tấm. Khoảng cách vượt ngưỡng hòa 0,01 mm² nếu mọi đầu ra đều được công nhận. Không gọi 209–209 là hòa điểm.

**Độ nhạy.** Bỏ 017 còn −280.411,7675 mm². Bỏ 002 còn +518.676,6127 mm². Trên bảy ca Extra hoàn tất, G có 0/6/1. Nhóm này được chọn bởi thời gian chạy nên không thay thế so sánh chính. Nếu Extra tại 017 cũng hoàn thành thêm một bộ thì G sẽ thua đúng phần của 002. Đây là phản thực minh họa độ mong manh, chưa biết nếu cho thêm thời gian Extra sẽ đạt gì. Không được tự xóa năm ca timeout, cũng không đổi chúng thành năm test BTC bị mất trắng. Trong pilot chỉ tác vụ phụ bị ngắt.

### Nơi thời gian đã đi

**B1.** `strong.py:61–95` nạp P0 sẵn có, đặt $k=\min(U,\max(b+1,\lfloor0{,}8U\rfloor))$, sau thất bại có thể lùi về trung điểm. 11 test có bốn lần gọi, 645 có ba. Trong 47 lần gọi, 45 lượt đặt 2 giây, hai lượt đặt 1 giây ở 002 và 250. Có 13 lượt đạt đầy đủ, 34 lượt không đạt, không thấy lỗi subprocess trong strong. Tổng ngân sách trong là 92 giây, tổng `attempt.elapsed` là 118,235 giây, tổng `meta.elapsed_s` 118,941 giây. Phần chênh gộp khởi động, tính quá lát thời gian, đọc/ghi và kiểm tra, không có phép đo tách riêng. Ở 645 một lượt đặt 2 giây mất 4,450 giây.

**Graph.** 34 cửa sổ được giữ lại, 22 lượt sửa, 129 lần gọi sinh ứng viên, 743.632 tư thế được xét, 1.444 cặp đi tới phép thử, 940 cặp tương thích, 39 lần thử di dời, 2 lần chấp nhận, 1 lần joint và 1 nghiệm cuối cải thiện. 25 lần chèn trực tiếp không tương ứng 25 bộ. Ở 083 có chấp nhận sửa nhưng còn thiếu 36 mảnh trong lượt đầu. Tách nguồn từng lượt bằng `attempt.raw → strong_results/.../attempts.json[index]`, so `target` với `base_sets`.

| Nguồn lượt sửa | Số lượt | Giây trong fill và ghi thống kê | Tư thế | Lần thử di dời | Tăng bộ |
|---|---:|---:|---:|---:|---:|
| Raw đạt b bộ, lấy cửa sổ để đòi b+1 | 19 | 36,2125 | 588.666 | 26 | 0 |
| Raw không đạt b+1, thử cứu chính mục tiêu ấy | 3 | 4,5130 | 154.966 | 13 | 1 |

Đây là phân tầng hậu nghiệm. Mỗi raw đạt b chỉ chứa $bq_i$ bản. Cắt bất kỳ cửa sổ nào từ đó, để lên b+1 phải thêm **ít nhất Q mảnh**, với $Q=\sum_iq_i$. Cửa sổ từ raw vượt khổ ở b+1 có thể chỉ thiếu một phần nhỏ của Q. P1 gộp hai nhiệm vụ khác nhau vào cùng một toán tử. Chênh 0/19 và 1/3 chưa ước lượng được xác suất, vì nhiều cửa sổ cùng nguồn, cùng test và các nhóm không được ngẫu nhiên hóa. 36,21 giây là chi phí đã thấy, không phải khoản tiết kiệm đảm bảo khi thay lịch.

**Thời gian ghép cặp.** P0 bắt đầu sau khi parse và dừng trước khi ghi file. B1 đặt thời gian tìm thấy tốt nhất bằng 0 nếu chỉ giữ P0. Ở 017, thời gian sửa 0,511 giây trong log aug khác mốc 0,593 của chẩn đoán joint vì hai lượt chạy riêng và phạm vi đồng hồ khác nhau. Không gán cả hai cho thời gian tìm được 13 bộ từ đầu vào. G dùng nhiều thời gian tăng thêm hơn E ở 10/12 test. Tổng G lại thấp hơn, 44,306 so với 45,096 giây, vì 001 không có cửa sổ và 017 dừng ngay khi thắng. Ở mười ca còn lại G dùng thêm tổng 5,911 giây so với E. Trung vị tổng cộng từng dòng $P+B1+G$ là 14,398 giây, $P+B1+E$ là 14,179 giây, cực đại tương ứng 17,953 và 17,167. Đây là **phép cộng các đồng hồ rời**. Không có lần chạy liên tục 120 giây. Mốc 4 giây của G bắt đầu sau harvest và xếp hạng, còn E áp timeout cho tiến trình con, sau đó mới đọc và kiểm. Cả hai đều chưa phải hạn toàn chương trình.

### Hai ca đảo thứ hạng và một đối chứng âm

- **017.** B1 giữ nguyên 12 bộ của P0. Cả bốn lượt đòi 13 thất bại. `raw_02` dùng seed 557, rộng 6049,8716 mm. Cửa sổ gốc −3,297527 mm có 11 bộ trích được, thiếu 5 mảnh để lên 13, diện tích thiếu 34.945,07 mm². Có thể thiếu ít mảnh dù thiếu hai bộ vì các loại khác có dư. Ba lần direct thành công rồi một lần joint. Chẩn đoán chỉ chạy sau khi biết ca thắng, cùng cửa sổ và seed sửa 555. Direct còn thiếu hai sau 0,345 giây. Single và joint đều đạt 13 sau 0,539 và 0,593 giây, tương ứng 28.033 và 30.224 tư thế. `joint.json` trùng `graph.json` từng byte. Giữa single và joint có 375/377 bản ghi giống nhau, hai bản ghi cuối khác ở piece6 và piece9. Single là **một mảnh được chèn mỗi bước**, vẫn cho phép tối đa hai vật cản. Log không ghi số vật cản thực đã di dời. Ngoài ra, sau khi direct thất bại, `augment:137–143` sinh một tập tư thế mới, vẫn cho phép không có vật cản. Bộ đếm repair_accepts không đủ để kết luận đã bắt buộc phải dỡ mảnh. Không suy từ một lần đo rằng single luôn nhanh hơn.
- **002.** Hai lần thử k=25 của B1 có seed 555/558 và thời lượng trong 2/1 giây. Cả hai thất bại. Graph dành hai lượt sửa cho `raw_02` vốn đã đạt **24**, khởi đầu thiếu 26 và 27 mảnh. Extra dùng 559, 3 giây trong, rộng 5994,8496 mm, đạt 25. Điều này bác suy luận thất bại ở một k là vô nghiệm. Không thể tách hiệu ứng thời lượng khỏi seed.
- **399.** Cửa sổ đầu thiếu bốn mảnh với diện tích 33.349,74 mm², ít hơn 017 theo cả hai thước đo. Có 91/100 cặp tương thích nhưng sáu lần thử sửa đầu đều không được nhận. Hai lượt ở 399 cùng dùng `raw_02`. Thiếu ít và nhiều cặp tương thích chưa nói được có chỗ để trả vật cản hay không.


## 4. Kiểm toán claim theo nguồn

**supported** là được chứng minh trong phạm vi ghi rõ. **partial** là có một phần bằng chứng nhưng thiếu điều kiện. **untested** là chưa có so sánh phù hợp. **contradicted** là có phản ví dụ hoặc mã thực hiện khác. Bảng bao gồm cả các diễn giải dễ ngộ nhận về pilot. D và F đã tự giới hạn nhiều claim, đặc biệt F:15. Không gán mọi diễn giải mạnh cho tác giả.

| Claim cần xét | Nguồn / dòng hoặc trường | Phản chứng hoặc giới hạn | Verdict | Phép kiểm hoặc sửa |
|---|---|---|---|---|
| Tối đa n từng test, chấm tổng WA | S, D:5–7, [T1] | Cộng n không bảo toàn thứ hạng. 002 và 017 minh họa trực tiếp | **supported** | Tính từ diện tích gốc và trạng thái cuối mỗi test |
| Có thể bỏ dư rồi gán nhãn bộ | D:5–14, strong:42–56, solver:75–80 | Chỉ đúng với tập con hợp lệ hoặc sau kiểm lại | **supported** | Giữ tách biệt tập hình học và nhóm xuất |
| F(k) đơn điệu, hạ mục tiêu sau thất bại là chính sách | D:7, strong:65–93 | 002 đạt 25 sau hai lần không đạt | **supported** | Giữ cận toán độc lập với lịch gọi |
| Cận diện tích P0/P1 đủ làm chứng nhận số học | solver:86–98, strong:65, geometry:13–16 | Dùng float, một nơi cộng hằng số nhỏ, một nơi không. bmax chỉ dành cho hộp và hướng đã lọc | **partial** | Dùng khoảng bảo thủ khi sát số nguyên hoặc chỉ dùng để chọn k |
| P0 portfolio cải thiện so greedy trên mẫu | P0/run.log, solver:82–112 | 8 thắng, 4 hòa. Thay cùng lúc hướng, thứ tự, tiêu chí, thời gian | **supported** | Chưa quy công cho riêng yếu tố nào |
| P0 đại diện cho dựng polygon mạnh hoặc mẫu của A | solver:20–65, 94–110 | Hộp bao bảo thủ, loại trùng theo kích thước, dừng sớm khi một bản không vừa. Không có lồng hõm hay mẫu | **contradicted** | Thêm dựng tiếp xúc, nhiều thứ tự và lặp mẫu nhỏ |
| P0 đã kiểm khoảng cách hẹp trên các layout pilot | P0/results/metrics.csv → narrow_checks, geometry:101–110 | Tổng 24 dòng bằng 0. Bộ lọc hộp có thể đã đủ loại hết cặp gần | **contradicted** | Phân biệt không cần gọi GEOS với bằng chứng nhánh GEOS đã hoạt động trên pilot |
| B1 là Sparrow thuần hoặc S* là đối chứng độc lập | strong:61–88, summarize:12–13 | 001, 017, 399 lấy 21+12+11 từ P0. Tổng S* bằng 164, phụ thuộc mục tiêu do P0 quyết định | **contradicted** | Tách chế độ không P0 với lịch mục tiêu độc lập, so thêm nhánh lai |
| Mỗi lượt strong là 2 giây, cùng số lần gọi | strong:68–93, attempts[].seconds, seed | 45 lượt 2 giây, 2 lượt 1 giây, 645 dừng sau ba. CLI mặc định 15/3, hàm 18/3, meta 12 và log thực như trên | **contradicted** | Lưu lệnh và toàn bộ cấu hình hiệu lực |
| Harvest cải thiện trực tiếp | augment:173–194, harvest.json | 12/12 tệp harvest trùng incumbent từng byte | **contradicted** | Đo giá trị như nguồn trạng thái trung gian |
| Mọi phần tử cửa sổ giữ lại đã qua kiểm | augment:178–184, strong:42–50 | Chỉ kiểm bản reassign đã cắt dư, rồi lưu cả w. Phần dư có thể gồm mảnh sai | **contradicted** | Đánh dấu tentative hoặc kiểm toàn bộ tập đang dùng |
| Có một ca sửa tăng n hợp lệ cục bộ | aug/017 meta, control/017 meta, summarize:14–19 | Đối chiếu đầu ra khớp, chưa có checker chính thức | **supported** | Kiểm lại chuỗi xuất bằng checker khi có |
| Joint cần thiết để thắng 017 | ablation:24–38, control/017 → same_window_modes | Single cũng đạt 13, direct dừng ở hai mảnh thiếu | **contradicted** | So single với joint trên cả trạng thái thắng lẫn thua |
| Pilot đã kiểm H1 ưu tiên theo thiếu hụt và độ khan hiếm | D:46–57, augment:118–155,188–202 | Có thiếu hụt để chọn cửa sổ, song thứ tự chèn là diện tích giảm dần. Không đối chứng cùng tập tư thế và chi phí | **untested** | Tách chọn cửa sổ, chọn loại, chọn vị trí và joint |
| Có một đồ thị xung đột được dùng thực sự | augment:85–126,141–155 | Có quan hệ tư thế–vật cản và cặp cục bộ. Chỉ hai mảnh đầu, top 10 mỗi bên, thử tối đa 8 nhóm. Không phải bộ tối ưu đồ thị tổng quát | **partial** | Giữ quan hệ cục bộ. Đo lợi ích riêng của lưu đồ thị |
| G/E đồng ngân sách và seed | augment:195–211, ablation:15–23, control_run.log | G tính thêm harvest, seed 555+j, E khởi động mới 559, 3 giây trong, 4 giây con, 5 timeout | **contradicted** | So theo một đồng hồ ngoài, tách nghẽn tiến trình con |
| G và E đều 209, 1/10/1 | F:15, p1_metrics.csv | Cùng n nhưng WA khác, kết quả có fallback | **supported** | Báo cả WA, độ nhạy và lỗi |
| Mọi bản ghi thiếu/lỗi được tự động thay bằng B1 | 01_EVIDENCE_MAP, ablation:16–23, summarize:7–13 | Chỉ một số ngoại lệ đã bắt giữ base. Thiếu meta control/aug có thể làm dừng, thiếu strong có thể mất cả test khi duyệt glob | **contradicted** | Ghép từ manifest cố định, phân biệt missing, timeout, fallback thật |
| Đã có xác nhận checker và 120 giây | geometry:1–4, benchmark:9–15, P1/tests_p1.log | 12 test P0 và 18 P1, gồm 12 test cũ. Không có binary BTC hay chạy 120 giây | **untested** | Kiểm khác biệt và thử ngắt toàn quy trình |
| Xoay tự do, tròn và khe được hỗ trợ xuyên suốt | strong:14–40, augment:68–95,196, geometry:83–110 | Xoay tự do ở wrapper, sửa lấy mẫu. Có một đĩa là bỏ **toàn bộ** fill. Đĩa ngoại tiếp khi tìm, kiểm theo bán kính | **partial** | Kiểm riêng mỗi đường và cấu hình biên |
| H2, H3, H4 và tương tác hiệu quả | D:59–85, F:27–36 | Không có nhánh mẫu, controller học, bộ nhớ đệm đối chứng hay phép loại thành phần tương ứng | **untested** | Chỉ mở từng thử nghiệm khi đã nhận diện nút thắt |
| Hỗ trợ nhiều loại trong PackingSolver đã phủ hết H2 | D:43,61, [N3] | Có khối hỗn hợp, đặc biệt cấu trúc L/U. Chưa chứng minh tương đương mọi mẫu đa loại theo tỷ lệ | **partial** | So mẫu với cùng tập lựa chọn và với solver tích hợp |
| Có thể suy điểm BGK từ WA | S, F:7–10 và [T1,T2] | Đề và thang BGK có hai mô tả, chưa thấy phép quy đổi | **untested** | Trình bày hai trục độc lập, xác nhận với BTC |

Các tên tệp rút gọn như `augment:195` chỉ dòng 195 của `historical/P1/augment.py`. `solver`, `benchmark` dùng bản P0 trùng P1. `aug/017` là `P1/aug_results/set_000017/`, tương tự với control và strong.

## 5. Toán, hình học và vấn đề hiện thực

### 5.1. Các bất biến nên giữ

Nếu $q_i>0$ và tập đã hợp lệ có $c_i$ mảnh loại i thì $b=\min_i\lfloor c_i/q_i\rfloor$ vừa là cận trên theo số lượng vừa đạt được bằng chọn đúng $bq_i$ bản mỗi loại. Xóa mảnh không tạo giao. Với đúng $kq_i$ bản ban đầu nhưng còn chồng, thiếu hụt đếm thuần bằng 0 dù có thể chưa xuất được bộ nào. Cần tách lỗi hình học khỏi thiếu hụt.

Cận lý tưởng $U_0=\lfloor LW/A\rfloor$ đúng. R0.1 §4 đã nêu đúng cách nới cả tấm khi giãn mảnh. Giữ cận nửa khe ở A như lựa chọn rẻ nếu chạm ngưỡng nguyên. Với $r=g/2$, có thể dùng $a_i+r\,\mathrm{per}(\mathrm{conv}S_i)+\pi r^2$ làm cận dưới diện tích giãn của mảnh liên thông theo chứng minh A §3.1. Tử số là $LW+2r(L+W)+\pi r^2$. Khi chứng nhận theo dung sai, nới hai chiều tấm thêm $2\varepsilon$, dùng $r=(g-\varepsilon)/2$ và làm tròn có hướng. Không dùng chu vi thật của đa giác lõm trong công thức Steiner lồi. Tổng U diện tích trong 12 log là 282, so G 209. Khoảng cách 73 là độ lỏng tối đa theo cận ấy, không xác định còn bao nhiêu bộ xếp được hay đã gần tối ưu.

**Bổ sung vào mô hình D:50–55.** Gọi $B_i$ là mảnh loại i hiện có được phép thả, $f_i$ là số mảnh cố định, $P_i$ là các vị trí mới và tái chèn, $z_b=1$ nếu bỏ tư thế cũ của b. Tập giữ lại phải hợp lệ từ đầu. Viết rõ

$$
 f_i+\sum_{b\in B_i}(1-z_b)+\sum_{p\in P_i}x_p+s_i=kq_i,\qquad s_i\in\mathbb Z_{\ge0}.
$$

Nghiệm hoàn chỉnh yêu cầu mọi $s_i=0$. Với các vị trí dành riêng cho bản sao b, cần $\sum_{p\in P(b)} x_p\le z_b$ để không nhân đôi bản sao vẫn ở chỗ cũ, cộng ràng buộc một vị trí cho mỗi bản mới. Nếu dùng mô hình bản sao hoán đổi theo loại thì bỏ nhãn vật lý và bảo toàn bằng số lượng. Cần $x_p\le z_b$ cho từng vật cản, $x_p+x_u\le1$ cho từng cặp xung đột, loại trước mọi vị trí sai tường hoặc vướng mảnh cố định. Nếu trạng thái đầu có dư, cho thả đủ bản dư trước khi áp trần. Mô hình không cần giải nguyên khi chỉ thử một, hai mảnh.

Trong H2, điều kiện $\sum_m v_{mi}y_m+u_i\le kq_i$ là trần. Nghiệm rỗng thỏa nó. Nếu mọi lựa chọn đã hoàn thành đúng k, mọi tổng trọng số tuyến tính chỉ phụ thuộc số lượng cuối đều bằng nhau. Tín hiệu có ý nghĩa nằm ở **trạng thái từng phần**, tính khả thi hình học và chi phí còn lại. Đối chứng E1 phải giữ trần như nhau, chỉ đổi thứ tự ưu tiên trước khi đạt k.

### 5.2. Lỗi chuyển đổi đáng kiểm trước mọi so sánh

`strong.py:10–12,21,36–39` dùng $s=1{,}04$, $w=0{,}02$, chiều cao $H'=1501$, dịch mỗi trục $w-s/2=-0{,}50$ mm. Đã lần theo đường mã phiên bản [N1,N2]. Wrapper truyền khe và chiều cao. Jagua nới mảnh $s/2$, đồng thời thu thùng $s/2$. Với biên thẳng lý tưởng, mảnh gốc cần cách mép thùng ảo s. Sau phép đổi hiện tại, miền y hữu dụng của hình gốc là

$$
 [s-0{,}50,\ H'-s-0{,}50]=[0{,}54,1499{,}46]\text{ mm}.
$$

Đây là **hạn chế tìm kiếm**, không tự gây đầu ra sai. Mất 0,54 mm mỗi phía so với luật và 0,52 mm mỗi phía so với biên đệm w mong muốn. Trục x của dải có chiều dài biến đổi, nên cần kiểm khoảng chiếm thực và phép dịch về tấm, không suy từ riêng chiều rộng báo cáo. Công thức bù cho cấu hình này trong mô hình lý tưởng là $H'=W+2(s-w)=1502{,}04$, dịch $w-s=-1{,}02$ rồi kiểm lại trên D thật. Nếu dùng chiều dài ảo làm ngưỡng đủ, áp cùng phép bù cho L. Bản `sparrow_adapter.py:8–24` còn dùng 1,02/0,01 và đường schema khác, chưa phải mã được gọi trong pilot.

Không sửa mù theo công thức. Offset số thực, giản lược hình, nhánh thử offset lớn hơn và độ chính xác f32 có thể làm hiệu ứng thực khác mô hình. Cần kiểm biên bốn phía, tách chỉnh chiều cao với tịnh tiến lại theo khoảng chiếm hữu dụng. Khi khít, nhánh kiểm chính xác theo luật gốc vẫn cần thiết. Chưa có bằng chứng chênh điểm 017 hay 002 là do bù biên.

**Warm start có giới hạn.** spyrrow 0.10.0 nhận `initial_solution` đủ số bản sao, khả thi theo cấu hình solver. Một dải còn dài nhưng chứa đủ k và đúng khe có thể tiếp tục thu ngắn. Không truyền thẳng nghiệm b cho k=b+1 hoặc cửa sổ thiếu mảnh. Nếu muốn, nối thêm các bản thiếu ở cuối dải bằng cách dựng hợp lệ rồi so khởi tạo lại dưới cùng hạn. Phải giữ tư thế trước dịch trong hệ thư viện để tránh dịch hai lần. `num_workers=1` điều khiển separator. Mã nhập của Jagua còn dùng `into_par_iter`, vì vậy chưa thể kết luận toàn tiến trình chỉ sử dụng một lõi.

### 5.3. Những lỗi và phản ví dụ cần đưa vào kiểm thử

| Ca phân biệt suy ra từ mã, chưa chạy | Điều bị bác bỏ hoặc cần bảo vệ |
|---|---|
| Một hình vuông 1500 × 1500 trên tấm chính thức | Xếp sát hai mép là hợp lệ. Cấu hình ở trên loại nó về chiều cao, và `augment:95` cũng gạt hướng cao đúng W. P0 có thể cứu. |
| Hai hình chữ nhật 2999,5 × 1500 có tổng chiều dài cộng khe đúng 6000 | Dùng g=1 thì vừa. P0 dùng 1,001 khiến hai hộp vượt tấm. Margin lớn có thể mất nguyên một bộ. |
| Hai bản A và một B, nhu cầu (1,1). A đầu và B hợp lệ, A thứ hai chồng B | `reassign` có thể cắt A thứ hai và qua kiểm. Cửa sổ đầy đủ vẫn sai. Nếu dùng lại cần xác nhận riêng. Kiểm cuối hiện có giảm rủi ro xuất sai. |
| Đặt đủ $kq_i$ nhưng tất cả cùng một tâm | Mọi thiếu hụt đếm bằng 0, mọi cặp trùng vi phạm. Không dùng cờ đủ số lượng làm cờ hình học. |
| Một đĩa đi cùng nhiều đa giác, chỉ thiếu một đa giác dễ chèn | `augment:196` bỏ hẳn sửa, kể cả khi đĩa đứng xa. Cần vật cản tròn thật hoặc đường dự phòng có hỗ trợ. |
| Một vị trí chèn trực tiếp chiếm hốc duy nhất của loại thứ hai, có một vị trí khác cho loại đầu | `fill:136–140` lấy lựa chọn đầu rồi tiếp tục. Joint chỉ được gọi sau khi direct thất bại. Cho quay lui một bước có thể quan trọng hơn mở rộng số cặp. |
| Cùng một thư mục kết quả được dùng lại khi lần sau sinh ít raw hơn | `strong:73–94` không dọn tệp thừa. `augment:178` đọc glob. Có nguy cơ lấy phương án từ lần trước. 47 tệp hiện tại khớp 47 lượt, chưa thấy dấu hiệu lẫn trong B. |

**Kiểm cục bộ.** `geometry.py:28–41,74–114` dùng trung bình đỉnh, tích vô hướng và tích chéo để khớp phép quay thuận, kiểm hình khớp bằng GEOS và trừ bán kính đĩa, quét hộp theo x. Cách lọc AABB ở đây bảo thủ cho ngưỡng đề. Nội dung này hợp lý về nguyên tắc. GEOS double không phải số học chính xác tuyệt đối. Thiếu kiểm schema cấp cao, kiểu boolean ở tọa độ có thể qua `math.isfinite`, không xử lý riêng tương quan quay suy biến. Một số lỗi thư viện có thể thoát khỏi luồng dự phòng. `summarize:15–19` đọc lại B1/G và Extra thắng, dùng cùng hàm và assert. Đây không phải kiểm độc lập bằng phần mềm thứ hai. `tests_p1.log` có ca tròn ở window, không xác nhận chuỗi spyrrow–tròn–repair. Cần kiểm chính chuỗi JSON sau serialize và giữ bản hợp lệ khi đọc/ghi, lỗi hoặc ngắt.


## 6. Quyết định theo cấu phần

KEEP là giữ trong đường chính hoặc đối chứng bắt buộc đã chỉ rõ. MODIFY là giữ chức năng sau khi sửa. DEFER là chỉ mở lại nếu vượt điều kiện. DROP là loại khỏi bản triển khai hiện tại.

| Cấu phần | Quyết định | Lý do và phương án thay thế | Dấu hiệu để giữ hoặc đổi quyết định |
|---|---|---|---|
| Mô hình bộ, cắt dư, trạng thái tách biệt | **KEEP** | Khớp đề. Chỉ lớp kiểm mới được tạo bản sẵn sàng xuất | Mọi bản xuất bảo toàn số lượng và đúng hình học |
| Quản lý k và cận | **MODIFY** | Lấy b+1 làm mặc định. Cho nhảy khi b cách xa ước lượng và có thời gian lùi. Tách cận chứng minh với gợi ý | So lịch b+1, nhảy 0,8U và lịch dựa trên chiều dài dải, cùng solver |
| P0 hộp bao | **KEEP** | Là mốc và dự phòng rẻ. Không khóa nguyên 3 giây hay coi là baseline cạnh tranh cuối | Thay nếu dựng polygon khác tạo bản đầu tốt hơn mà đuôi thời gian không xấu |
| Hai adapter Sparrow cùng tồn tại | **DROP** | Một đường chạy thực, một adapter sơ bộ khác tham số. Chỉ giữ một giao diện chuẩn theo phiên bản, giữ mã cũ làm tư liệu | Chỉ thêm CLI riêng khi cần triển khai và kiểm tương đương |
| Sparrow + P0 | **MODIFY** | Sửa hệ tọa độ và hạn, tái dùng worker, thử tiếp tục dải hợp lệ. Giữ quyền chọn đối thủ khác | Bị thay nếu thua PackingSolver hoặc dựng đơn giản khi đồng hạn |
| PackingSolver feasibility/auto và periodic | **KEEP** làm đối chứng | Gần bài toán gốc, tránh tự viết lại. Chưa có kết quả trong B | Phải chạy đúng khe, không lật, tròn, quota, phiên bản và thời gian. Báo phạm vi nếu không đạt |
| Harvest theo cửa sổ x | **MODIFY** | Sau mỗi raw, tính trần đầu ra rồi quét nếu cần. Lưu vài trạng thái có ích. Nguồn cũ không được tự trộn vào lượt mới | Giữ khi có lợi trực tiếp hoặc giúp sửa thắng chạy tiếp |
| Direct và single | **MODIFY** | Thử direct, quay lui nông và một chèn với tối đa hai vật cản. Tái chèn đủ rồi mới nhận | Phải tăng WA tiết kiệm so với thời gian thêm cho baseline |
| Đồ thị tương thích tĩnh toàn bộ | **DEFER** | Chỉ lưu vài cặp tư thế hữu dụng theo nhu cầu thực. Đồ thị kiểu hình học và chỉ mục va chạm không cần trùng dữ liệu | Mở khi tần suất dùng lại cao và tiền xử lý được hoàn vốn |
| Đồ thị động toàn tấm và nút pocket thường trực | **DROP** | Dùng truy vấn cục bộ theo phiên bản trạng thái, danh sách vật cản và kiểm xung đột khi cần | Đảo quyết định nếu truy vấn lặp thật sự chiếm chi phí chính và đồ thị gia tăng thắng xây cục bộ |
| Joint, beam và IP cục bộ | **DEFER** | Ca duy nhất không phân biệt được joint và single. Trước hết so quay lui cùng số vị trí | Mở khi thất bại do tranh hốc xuất hiện trên nhiều họ và joint thắng sau phí tạo ứng viên |
| Motif hỗn hợp theo quota | **DEFER** | Mẫu một/hai bộ và khối theo loại của A là đối thủ rẻ. H2 cần tách hiệu quả chọn mẫu khỏi sinh mẫu tốt hơn | Giữ nếu thắng cả hỗn hợp thông thường cùng bộ sinh và đối thủ periodic |
| Nén, tinh chỉnh góc | **MODIFY** | Ưu tiên giải phóng đúng hốc hoặc thu dải qua ngưỡng L, dùng góc tự do từ backend trước | Loại nén chỉ giảm span mà không tăng n hoặc không rút thời gian tới n |
| Controller bảy hành động | **DROP** khỏi bản đầu | Quản lý k và hạn là điều hành bắt buộc. Chỉ còn quyết định tiếp tục, khởi động lại hoặc sửa nông | Thêm lựa chọn khi có lợi thế chéo đo được giữa các cách trên |
| ALNS, bandit, mô hình học | **DEFER** | So lịch cố định và quy tắc trước. Chưa có nhãn phản thực đại diện | Xem điều kiện §8. Không có lợi ích trên họ mới thì dừng |
| Hình học, xác nhận, đồng hồ và lưu kết quả | **MODIFY** | Kiểm vector gốc độc lập, kiểm bản in lại, giám sát chương trình con và phục hồi | Bất kỳ kết quả cuối lỗi hoặc mất bản lưu khi ngắt đều chặn phát hành |
| SIMD, GPU, chạy nhiều worker | **DEFER** | Trước hết loại công việc không cần thiết và đo nút thắt | Chỉ dùng khi luật cho phép, đúng tài nguyên, cùng chất lượng kiểm và có lợi đầu cuối |

## 7. Kiến trúc thay thế có thể triển khai

**Thiết kế tối thiểu.** Một tiến trình cha sở hữu đồng hồ, dữ liệu gốc, trạng thái tốt nhất và đầu ra. Một worker có thể bị dừng chạy solver đã chọn. Kho ứng viên chỉ chứa một vài dải đang xét. Có thể triển khai giao diện bằng hàm trong cùng chương trình, không cần một dịch vụ riêng cho từng dòng bảng.

```mermaid
flowchart TD
  A["Đọc bài và đặt hạn"] --> B["Dựng nhanh và kiểm bản đầu"]
  B --> C{"Còn ngân sách và chưa đạt cận?"}
  C -->|Có| D["Chọn k và gọi solver"]
  D --> E{"Loại kết quả"}
  E -->|Đủ k trên tấm| F["Kiểm JSON và lưu nếu tốt hơn"]
  E -->|Dải hợp lệ vượt khổ| G["Chọn cửa sổ và tính thiếu hụt"]
  E -->|Lỗi hoặc bị ngắt| C
  G -->|Có thể trích đủ bộ mới| F
  G -->|Gần đủ| H["Chèn hoặc di dời nông"]
  G -->|Thiếu nhiều| C
  H --> F
  F --> C
  C -->|Dừng| I["Xuất bản đã kiểm"]
```

| Giao diện logic | Đầu vào → đầu ra | Trách nhiệm và giới hạn |
|---|---|---|
| Problem | JSON, luật → dữ liệu bất biến, $q,A,Q$, cận có nhãn | Giữ nguyên thứ tự đỉnh, đơn vị, diện tích gốc và id. Tách hình giản lược. |
| Budget | Hạn toàn cục, độ lớn đầu ra → thời gian còn cấp được | Tính từ lúc chương trình khởi động. Trừ thời gian đuôi kiểm, ghi và dừng worker. Hủy yêu cầu nếu không đủ. |
| Search | Bài, k, seed, hạn, lựa chọn khởi tạo → đề xuất có trạng thái | Ghi nguồn, phiên bản, số bản, chiều dài, hệ tọa độ. Phân biệt đủ, dải vượt khổ, dở dang, timeout, lỗi. Không trả nhãn vô nghiệm từ heuristic. |
| Extract | Dải, b, k → tập mảnh giữ lại, số thiếu, chi phí dự kiến | Phân biệt cửa sổ chắc chắn hợp lệ với cửa sổ tạm. Không coi bản sau trim là chứng nhận cho phần dư. |
| Repair | Trạng thái, thiếu hụt, hạn → đề xuất mới hoặc thất bại | Lưu thay đổi tạm, vật cản, vị trí thay thế và chi phí. Phục hồi nếu chưa đủ hoặc kiểm sai. Không sửa bản chính. |
| Verify / Commit | Đề xuất, input gốc → byte JSON đã kiểm, b, WA, chẩn đoán | Gán lại nhãn bộ, tuần tự hóa, đọc lại, kiểm hình khớp rồi mới đổi bản lưu. Không dùng assert làm rào cuối. |
| Trace | Mỗi lượt → định danh trạng thái, nguồn raw, phiên bản, chi phí và kết cục | Ghi trước danh sách ca dự kiến. Tách thời gian dựng, tìm, IPC, kiểm, xuất, CPU, bộ nhớ và nguyên nhân fallback. |

### Quy tắc điều phối đề xuất

1. Giữ sẵn JSON rỗng hợp lệ và sớm thay bằng nghiệm dựng nhanh. Nếu cận đã được chứng minh bằng b, trả ngay. Khi lỗi liên tiếp, ngừng chọn backend lỗi. Không để vòng lặp khởi động lại vô hạn.
2. Mặc định thử b+1. Khi nhảy cao và không đạt, giữ dải cho lần thu ngắn hoặc lùi mục tiêu. Chỉ tiếp tục dải có cùng nhu cầu và cùng cấu hình khi API thỏa. Nếu có nghiệm đủ trên tấm, kiểm ngay trước lần tìm tiếp.
3. Với một raw có $r_i$ bản mỗi loại, tính $M=\min_i\lfloor r_i/q_i\rfloor$. Khi $M\le b$, riêng harvest không thể thắng. Nếu $r_i\le bq_i$ mọi i, sửa để lên b+1 cần ít nhất Q mảnh mới. Mặc định chuyển sang thử global, vẫn giữ nhánh đối chứng xây thêm từ b. Điều kiện này không chứng minh rằng mọi sửa đều vô ích.
4. Với dải hợp lệ nhắm cao hơn b, tìm khoảng gốc x của từng mảnh $[x_{max}-L+w,x_{min}-w]$ sau kiểm y. Cập nhật số đếm tại sự kiện, thêm đầu trái trước và xóa đầu phải sau để giữ tiếp xúc. Có thể tối ưu số bộ trích được từ một dải đúng hình học với cửa sổ ngang. Không suy ra tập cửa sổ tốt nhất cho sửa vì vị trí hốc còn phụ thuộc dịch và chọn bản dư. Ví dụ b = 12, mục tiêu 13, một loại nhỏ cần một bản mỗi bộ và cửa sổ giữ 10 bản, các loại khác đủ cho 13. Chỉ thiếu ba mảnh nhưng n = 10 nên bộ lọc `n ≥ b−1` loại cửa sổ trước khi xét chèn. So một danh sách ngắn theo số thiếu, diện tích và khả năng chèn thực.
5. Cho sửa nông khi thiếu ít hơn một bộ theo số mảnh và chi phí ước tính còn vừa thời gian. Đây là ngưỡng thử ban đầu dựa trên phân tích B, chưa phải tham số xác nhận. Thử chèn ít lựa chọn trước, rồi quay lui một bước hoặc thả tối đa hai vật cản. So với thứ tự diện tích. Quay lại global nếu chi phí tăng mà thiếu hụt không giảm. Khi có nhiều tư thế, lưu chi phí trả vật cản riêng với chi phí chèn.
6. Chuẩn bị sẵn bản đã kiểm trong cha. Giới hạn lệnh con theo thời gian còn lại kể cả nhập, xuất, thu hồi và IPC. Trước hạn mềm, ngừng phát việc, ngắt tiến trình con nếu cần, xuất đúng một lần theo giao thức BTC. Không có cách phục hồi đáng tin cậy nếu để chính tiến trình cha bị hệ thống giết trước khi xuất.

**Điểm nóng cần đo.** `augment:36–52` sao chép `tuple(active)` trước khi lọc top, nên có thể tăng đến bậc hai theo số mảnh. Chỉ giữ điểm và gốc cho các cửa sổ tốt rồi vật chất hóa sau. `augment:85–126` tạo lại polygon, bounds và STRtree mỗi lần gọi, kể cả khi direct vừa thất bại trên cùng trạng thái. Mỗi góc sinh tới 440 neo, 160 điểm lưới và 180 điểm ngẫu nhiên trước lọc. Với 256 đỉnh, riêng mảng tọa độ 780 × 256 × 2 × 8 đã xấp xỉ 3,05 MiB một lô, chưa tính đối tượng hình học. Cần đo chi phí dựng cây, tính khoảng cách, chuyển đổi WKT và JSON trước khi chọn viết lại bằng Rust/C++.

Với dải rất nhiều bản sao, giới hạn theo số byte và số đỉnh, tránh cấp phát trước $UQ$ bản. Dùng mảng pose nhẹ tham chiếu hình gốc, chỉ mục theo phiên bản, đổi một vài mảnh thì giữ phần tĩnh và kiểm riêng phần thay đổi. Cache theo kiểu hình, kích thước, góc, khe và phiên bản backend. Không dùng cùng khóa góc làm tròn để quyết định tính hợp lệ. Dữ liệu IPC ưu tiên pose thay vì lặp toàn bộ tọa độ. Chừa một cấu hình chạy nguyên bản để đo hiệu quả cache và tránh lỗi dữ liệu cũ.

**Phương án thứ hai.** Nếu solver trực tiếp một tấm thắng hoặc hầu như không có dải gần đạt, bỏ Extract/Repair. Giữ bộ dựng đơn giản, một solver mạnh, lịch k và Verify. Nếu cả hai phụ thuộc nặng không phù hợp luật hoặc môi trường, dùng P0 có nâng cấp dựng theo tiếp xúc, lặp mẫu nhỏ và lấp đuôi như A. Không có cơ sở buộc dùng một solver cụ thể trong bài nộp.


## 8. Roadmap trên PC và chín phép thử có thể bác bỏ

**Quy tắc ra quyết định tôi đề xuất trước khi mở dữ liệu giữ lại.** Đây là ngưỡng kỹ thuật cho quyết định có nên gánh thêm độ phức tạp, không phải điểm chuẩn của BTC.

- Một nhánh có lỗi đầu ra cuối, trễ hạn toàn test hoặc nhận sai ca vi phạm đã biết phải được sửa trước khi xét phát hành. Timeout con mà cha phục hồi đúng hạn được phép nhưng phải báo tỷ lệ và chi phí. Chưa có checker thì chỉ được ghi “đã kiểm cục bộ”.
- Đặt $\Delta=100\sum_t(WA_{base,t}-WA_{new,t})/(9\,000\,000 T)$, đơn vị điểm phần trăm sử dụng vải. Lấy trung bình theo seed trên cùng tập test, tính cả lỗi. Tôi giữ thành phần phức tạp khi $\Delta\ge0{,}10$ điểm phần trăm, tương đương tiết kiệm trung bình ít nhất 9.000 mm²/test, có ít nhất hai trong ba seed dương, không đảo dấu khi bỏ một họ và không họ đủ cỡ nào giảm quá 0,50 điểm phần trăm. Quy ước họ đủ cỡ có ít nhất 10 test riêng biệt. Báo mọi họ nhỏ, không che ca thua. Nếu chỉ có một họ, bỏ kết luận chuyển họ và dùng tập xác nhận mới để quyết định.
- Nếu tổng WA hòa trong ngưỡng BTC, ưu tiên nhánh đơn giản hoặc nhánh giảm ít nhất 5% thời gian theo thước đo BTC sau xác nhận. Không dùng hòa tổng n, trung vị của một công đoạn hay thời gian tìm thấy sớm thay thời gian hoàn tất. Lợi nhỏ hơn ngưỡng 0,10 vẫn có thể đáng lấy cho thi khi chi phí tích hợp thấp và hiệu ứng lặp lại. Không diễn giải thành chứng cứ nghiên cứu mạnh.
- Để tuyên bố nghiên cứu, cần phân tích ghép cặp theo họ và tác động cơ chế. Báo khoảng bất định bootstrap theo họ nếu đủ nhóm, giữ các seed của cùng test cùng nhau. Nếu khoảng chứa 0 hoặc kết quả chỉ nhờ một họ, ghi thăm dò. Không dùng 12 ca pilot để xác nhận các ngưỡng vừa chọn.

| Thứ tự | Thử nghiệm sau khi được phép | Dự đoán và điều kiện dừng |
|---|---|---|
| 1 | So validator, adapter, bản xuất với checker BTC trên biên, khoảng cách đúng 1 và quanh ε, lõm, tròn, trộn tròn, mã id, tọa độ rất nhỏ, xoay/đảo và ngắt tiến trình | Dự kiến phát hiện mất nghiệm sát tường ở cấu hình cũ. Nếu không thấy, kiểm lại offset và exporter của binary trước khi đổi công thức. Bất đồng chưa giải thích thì chưa xác nhận tương thích. |
| 2 | Dựng bộ đối chứng gồm P0, dựng đa giác nhiều lần, B1-Sparrow, PackingSolver một tấm auto và periodic khi phù hợp. So cả cấu hình thuần lẫn dùng chung fallback P0 | Tôi dự đoán một trong hai backend mạnh sẽ thắng hộp bao. Nếu dựng đơn giản thắng hoặc hòa nhanh hơn, chọn nó. Không lấy bản ngoài thiếu tính năng làm đối thủ duy nhất. |
| 3 | Cùng backend, thử lịch b+1, nhảy 0,8U rồi lùi, thu tiếp cùng k bằng warm start hợp lệ, và nhiều restart ngắn. So worker thường trú với khởi động mới | Dự đoán giảm chi phí khởi động có ích khi phải gọi nhiều lượt. Nếu chỉ giảm thời gian trong log mà WA đầu cuối và thời gian hòa không tốt hơn, không thêm hạ tầng. |
| 4 | Phân tầng từ trước theo nguồn raw đạt b, raw b+1 vượt khổ, raw nhảy cao. So không sửa, sửa mọi nơi và chọn dải gần đạt rồi trả thời gian dư về global | Đây là phép thử quan trọng nhất. Dự đoán sửa chọn lọc tốt hơn sửa mọi nơi. Nếu cả hai thua tiếp tục global, bỏ sửa khỏi bản thi. |
| 5 | Từ cùng trạng thái trước sửa, so direct, direct + quay lui một bước, single, joint và phá vùng ngẫu nhiên cùng cỡ. Thêm đối chứng sinh lại nhiều tư thế với cùng chi phí | Dự đoán phần lớn tín hiệu pilot không cần joint. Chỉ nâng joint nếu thắng single và quay lui trong cùng thời gian cả cục bộ lẫn đầu cuối. |
| 6 | H1. Giữ nguyên bộ sinh, trần từng loại và hạt giống theo loại, đổi ưu tiên giữa diện tích, ít vật cản, khan hiếm tuyệt đối và số hốc phân biệt trên mỗi bản thiếu | Nếu hơn chỉ do xét nhiều tư thế hoặc đổi RNG thì bác giải thích theo thiếu hụt. Kiểm riêng thất bại không tái chèn được vật cản. |
| 7 | H2. So không mẫu, cùng loại, hỗn hợp thường, hỗn hợp theo quota, lặp mẫu một/hai bộ và PackingSolver periodic. Tính cả mở mẫu tại biên | Chỉ mở trên dev có nhiều bản sao. Nếu lợi ích biến mất khi cho đối chứng cùng bộ sinh tiếp xúc và bằng giờ, dừng xây catalog riêng. |
| 8 | H3. So lịch cố định tốt nhất trên dev, quy tắc, ngẫu nhiên cùng điều kiện, selector sẵn có và sau cùng mới đến ALNS/bandit hoặc mô hình offline | Nếu chọn tốt nhất trong các phương án đo hậu nghiệm cũng không hơn lịch đơn đủ ngưỡng, dừng nghiên cứu chọn một phương án. Không dùng trần này để loại trừ mọi chuỗi hành động. |
| 9 | H4 và tích hợp. So cache bật/tắt, giữ backend và ngân sách công việc; rồi đo hai bản cuối dưới hạn toàn trình 120 giây, cả khởi động lạnh và lệnh nộp thật | Không chấp nhận tăng tốc làm sai khe, đổi trạng thái không được giải thích hoặc phát sinh timeout. Nếu bản tích hợp không vượt nhánh đơn thì dùng nhánh đơn. |

**Cách khóa thử nghiệm.** Kiểm kê tập công khai, nhóm biến thể hình học gần trùng và tỷ lệ nhu cầu trước khi nhìn kết quả. Đưa 12 ca cũ và họ gần trùng vào phát triển. Sàng lọc trên 20–30 ca mới, một seed, 15/30 giây. Khóa cấu hình và chọn trước 50–100 ca giữ lại theo họ nếu dữ liệu cho phép, ba seed ghép cặp trở lên, không chọn seed tốt nhất. Tách ca tròn, ca tổng hợp và ngoài phân bố thành báo cáo riêng. Đảo thứ tự chạy, cố định CPU, số luồng cả thư viện, RAM, tải nền và trạng thái khởi động. Ghi bản đã kiểm tại 5/15/30/60/120 giây nếu không làm sai so sánh. Cần chạy thật ở hạn chính, không nội suy từ mốc ngắn.

Đối chứng mạnh nhất được chọn trên dev trong các phiên bản đúng luật. Với mỗi ca so một chương trình duy nhất chi toàn bộ ngân sách cho baseline và một chương trình có cùng hạn nhưng chia thời gian cho sửa. Thử nghiệm cơ chế dùng cùng bản chụp trước khi chọn thao tác, gồm cả ca kẹt và ca thất bại. Chia luồng số ngẫu nhiên theo bước, loại và thao tác vì cùng seed chưa bảo đảm cùng tư thế sau khi các nhánh gọi RNG khác nhau. Khi cố định được danh sách ứng viên, so cả cùng danh sách và cùng thời gian. Gọi thử lại với số lần đánh giá cố định chỉ giúp gỡ nhiễu, không thay so thời gian thi.

### Chi phí và thứ tự triển khai thực tế

| Đợt | Công việc và chi phí tương đối | Điểm dừng |
|---|---|---|
| Chuẩn bị | Thấp đến vừa. Khóa luật, bản dựng, phụ thuộc, công bố thành phần sẵn có, mẫu dữ liệu, định nghĩa thời gian | Nếu chưa có checker, tiếp tục chuẩn bị thử cục bộ và giữ nhãn chưa xác nhận |
| Bản tối thiểu | Vừa. Một đường nhập/xuất, P0, một adapter mạnh, kiểm bản in, tiến trình cha và giới hạn thời gian | Có thể trình diễn một lần giải offline, chuyển về bản dự phòng, giải thích n, WA và khe |
| Cạnh tranh | Vừa đến cao. Tích hợp đối thủ khác có kiểm soát, đánh giá 1–4, thêm direct/single nếu cần | Dừng khi baseline đủ tốt hoặc sửa không hoàn vốn |
| Nghiên cứu | Cao. Các phép thử 5–8, IP, mẫu hỗn hợp, dữ liệu phản thực và chọn thích nghi | Không gộp các phần chưa thắng độc lập. Không cần triển khai mọi nhánh để hoàn thành dự án |
| Phát hành | Vừa, phải dành ngân sách riêng. Thử nghiệm 9, giới hạn tiến trình, đóng gói, demo, ghi nguồn | Chỉ chọn bản ổn định đúng luật. Dành chỗ cho yêu cầu bổ sung của chung kết |

**Quy mô tính toán.** Nếu đều dùng hết hạn, 50 test × 3 seed × 2 nhánh × 120 giây tương đương 10 giờ chạy tuần tự, 100 test cần 20 giờ, chưa kể chuẩn bị. Đây là phép tính ngân sách, không phải số đo máy. Trong 24+ giờ chung kết không nên đặt toàn bộ kế hoạch nghiên cứu làm điều kiện có demo. Khởi đầu với một luồng tính toán có kiểm soát. Nếu có thêm CPU được phép, ưu tiên chạy các test độc lập để rút thời gian đánh giá, giữ cùng tài nguyên mỗi nhánh. Đo tranh chấp CPU/bộ nhớ trước khi dùng nhiều worker cho cùng test. Không giả định GPU.

**Khi nào dừng.** Nếu b chạm cận chắc chắn, dừng ngay. Nếu 60→120 giây hiếm tăng n, kiểm thêm tác động WA trên nhóm có A lớn và thời gian hòa. Nếu không có tác động đủ lớn, giữ lịch ngắn làm ứng viên. Mức chững của đường thời gian không chứng minh tối ưu. Dừng nghiên cứu một nhánh khi hai phép so khớp ngân sách trên dev cho thấy cùng cơ chế bị phương án đơn giản lấn át. Không mở lại tập giữ lại để chỉnh ngưỡng.

### ML có vai trò gì?

Không dùng ML trong bản đầu. ALNS đếm thành công và cập nhật trọng số online có thể thực hiện bằng thống kê. Bandit theo ngữ cảnh phải giải quyết lựa chọn thiên lệch, thời gian còn lại và thưởng trễ. Mô hình offline cần dữ liệu gồm trạng thái trước hành động, các hành động thực thi được, thời gian còn lại, chi phí tạo đặc trưng, n đã kiểm, kết quả sau một khoảng thời gian bằng nhau cho **nhiều hành động từ cùng trạng thái**, lỗi và seed. Nếu chỉ ghi hành động đã chọn, cần cơ chế thăm dò có ghi xác suất chọn hoặc thí nghiệm ghép cặp để ước lượng đối chứng. Không coi 743.632 tư thế là 743.632 ví dụ độc lập.

Dự đoán lợi ích theo từng khoảng quyết định, dùng mức tăng n có kiểm và chi phí khi so trong một test, nhân $A_t$ khi đánh giá toàn tập. Đừng chia hai lần cho thời gian khi đã so các lát bằng nhau. Chỉ cho mô hình offline vào nếu lợi thế chọn nhánh còn đủ sau chi phí suy luận, vượt quy tắc và lịch cố định trên họ mới, được phép sử dụng và chạy không mạng. Chưa có bằng chứng chi phí suy luận hay lý thuyết controller là nút thắt.


## 9. Nguồn, đối thủ và ranh giới tính mới

Tôi tìm thêm theo các hướng xếp đủ bộ, cặp giày và cắt da, tỷ lệ trong sơ đồ may, tối ưu đa giác xoay tự do, khoảng cách công nghệ, thay vật cản và lựa chọn vùng sửa. Đã đối chiếu nguồn phiên bản cho bộ giải thực dùng. Không tìm thấy một nguồn duy nhất trùng toàn bộ hợp đồng thi trong các tài liệu đọc được. Kết quả tìm kiếm này không chứng minh tính mới.

| Mã và nguồn | Mức tiếp cận thực tế | Điều dùng được và giới hạn |
|---|---|---|
| T1 [Đề chính thức](https://docs.google.com/document/d/1njmnKPSuhtUYkZwaulVTtCOkXdtalkSG/edit), T2 [Thể lệ](https://docs.google.com/document/d/1jIezSsPTNhp5ivj2uzhcDu2BRN-9w39J/edit) | Kế thừa bản đã đọc trong A, đối chiếu S. Đề sửa 08/12, thể lệ sửa 15/12/2026. A đọc văn bản đề và xem trực tiếp các điều liên quan của thể lệ | Cập nhật chỗ F còn ghi HTTP 403. Điều 7–9 yêu cầu đề cương và quy định phần làm trong 24+ giờ, kho mới, mã đội có sẵn. Điều 10–12 và 22 yêu cầu khai báo AI, dữ liệu, mã và giấy phép. Điều 15–16 có thang BGK riêng. Chưa xác nhận thuật toán quy đổi WA, cách xử lý lỗi từng bộ, toàn bộ điều kiện nhúng solver hay cách đo thời gian. |
| N1 [PyPI 0.10.0](https://pypi.org/project/spyrrow/0.10.0/), [API](https://spyrrow.readthedocs.io/en/latest/api.html), [Cargo.toml](https://github.com/PaulDL-RS/spyrrow/blob/v0.10.0/Cargo.toml), [lib.rs](https://github.com/PaulDL-RS/spyrrow/blob/v0.10.0/src/lib.rs), [terminator](https://github.com/PaulDL-RS/spyrrow/blob/v0.10.0/src/terminator.rs) | Đọc trang phát hành 23/11/2026, tài liệu và đoạn mã tag v0.10.0. Manifest blob `a3e9d6cf`, lib `11fd355b`. Xem lib:966–995,1124–1167,1202–1288 | MIT ở wrapper. None cho xoay tự do, không chọn trục lật. Hỗ trợ giới hạn đánh giá, tiến độ và khởi tạo đủ theo demand. Phiên bản ghi trong requirements nhất quán với nguồn. Không có băm wheel lịch sử để xác nhận binary. |
| N2 [Sparrow theo revision](https://github.com/JeroenGar/sparrow/blob/b8ef03312b7a195895f6c5332c6674dd78420ede/Cargo.toml), jagua-rs v2.0.0 [import](https://github.com/JeroenGar/jagua-rs/blob/v2.0.0/jagua-rs/src/io/import.rs), [SPP](https://github.com/JeroenGar/jagua-rs/blob/v2.0.0/jagua-rs/src/probs/spp/io/import.rs), [strip](https://github.com/JeroenGar/jagua-rs/blob/v2.0.0/jagua-rs/src/probs/spp/entities/strip.rs), [hình gốc](https://github.com/JeroenGar/jagua-rs/blob/v2.0.0/jagua-rs/src/geometry/original_shape.rs), [offset](https://github.com/JeroenGar/jagua-rs/blob/v2.0.0/jagua-rs/src/geometry/shape_modification.rs), [export](https://github.com/JeroenGar/jagua-rs/blob/v2.0.0/jagua-rs/src/io/export.rs) | Đọc manifest theo revision do N1 ghim, Sparrow 0.3.0. Đọc mã Jagua, chú ý import:48–54,88–89, SPP:13–58, strip:48, original_shape:23–32 và shape_modification:355–406 | Giải thích §5.2, bao gồm nghịch đảo chuyển đổi về hình gốc. Không suy ra kết quả đo thực từ nguồn. Kiểm lại nghĩa vụ các phụ thuộc theo phiên bản phát hành, A ghi Jagua MPL-2.0. |
| N3 PackingSolver [irregular](https://fontanf.github.io/packingsolver/irregular.html), [periodic](https://fontanf.github.io/packingsolver/internals/irregular/tree_search_periodic_packing.html), [blocks](https://fontanf.github.io/packingsolver/internals/irregular/blocks.html), [global NLP](https://fontanf.github.io/packingsolver/internals/irregular/global_nonlinear_programming.html) | Đọc lại tài liệu periodic, blocks và NLP trong B, dùng thêm kiểm API/header từ A. Tài liệu thay đổi theo thời gian, B không ghim bản cài | Đã có cấu hình nhiều loại lồng khung L/U. Global NLP dùng SCIP cho một thùng đa giác lồi với mảnh đa giác, góc và khoảng cách, không bao gồm cung tròn. API nhận tròn không bảo đảm mọi thuật toán chạy tròn. Dùng chế độ phù hợp làm đối thủ. |
| N4 Gardeyn và cộng sự, [Sparrow v4](https://arxiv.org/html/2509.13329v4) | Đọc lại mô hình và phương pháp, đối chiếu điều kiện bảng thực nghiệm đã đọc tại A | Thu ngắn dải bằng tách va chạm đã có. Điều kiện trong bài khác 120 giây, mục tiêu cả bộ và một tấm. |
| N5 Aguilar-Tortosa và cộng sự, [Footwear nesting](https://www.mdpi.com/2076-3417/15/1/320), 2025 | Đọc lại bài HTML, §4.1, Hình 14 | Jaya xác định bố trí tương đối, NFP nhân mẫu. Có trường hợp cùng 18 bộ nhưng khác số chi tiết lẻ. Tiền lệ trực tiếp phản bác claim mới chỉ nhờ mục tiêu đủ bộ. |
| N6 da Fonseca và Gerard, [Shadoks, SoCG 2024](https://drops.dagstuhl.de/storage/00lipics/lipics-vol293-socg2024/LIPIcs.SoCG.2024.84/LIPIcs.SoCG.2024.84.pdf) | PDF gốc, phần nhóm cố định, đồ thị, fill và push, nhất là trang 84:4 | Chọn nhóm, đẩy mảnh, so lợi khi dỡ vật cản để thay đã có. Tối đa giá trị qua tịnh tiến nguyên, không yêu cầu trả đủ từng loại theo k. |
| N7 Du và cộng sự, [GeoNest 2609.38863](https://arxiv.org/abs/2609.38863) | A đọc abstract được lập chỉ mục. B có thêm bản diễn giải qua chỉ mục văn liệu về Algorithm 1, admission, blocker và lựa chọn. Không mở được PDF gốc | Tiền lệ nhắm vùng sửa theo vật cản, điều phối học và hỗ trợ nhiều ứng viên. Chưa xác nhận nguyên văn rằng joint của D có cùng ràng buộc tái chèn hoặc cùng thuật toán. Không lấy số cải thiện gián tiếp làm bằng chứng thi. |
| N8 Alves và cộng sự, [VNS for Leather Nesting](https://onlinelibrary.wiley.com/doi/10.1155/2012/254346), 2012. [Algorithms for nesting with defects](https://www.sciencedirect.com/science/article/pii/S0166218X12001308) | Đọc phần mô tả VNS và dựng lại bố trí dở, abstract nhà xuất bản của bài thứ hai | Đối thủ mới bổ sung sau A. Thử thay đổi thứ tự rồi hoàn thiện bằng cùng bộ dựng, hoặc tìm kiếm cục bộ có trọng số. Các bài xét chất lượng da, khuyết tật hoặc nhiều tấm. |
| N9 Del Valle và cộng sự, [Irregular knapsack and cutting stock](https://www.ic.unicamp.br/~fkm/publication/irregular.pdf) và [TexIA về tỷ lệ](https://tex-ia.com/en/learn/marker-making/mixed-size-markers) | PDF tác giả, phần tóm tắt và mô hình. TexIA là hướng dẫn thương mại, đọc phần lập sơ đồ nhiều cỡ | Đóng nhóm trong hộp rồi xếp, sinh cột, tỷ lệ sơ đồ có tiền lệ. Phân bổ đơn hàng nhiều lớp vải khác tối đa số bộ trên một tấm. Hướng dẫn thương mại không có giá trị chứng minh hiệu năng. |
| N10 Peralta, Andretta và Oliveira, [Free rotations using separation lines](https://www.scielo.br/pdf/pope/v38n2/1678-5142-pope-38-02-195.pdf), 2018. Pankratov và cộng sự, [Arc objects in convex domains](https://journal-me.com/en/archive/vol19-2016-iss3-paper6/), 2016 | Đọc mô hình §2.3 và mô tả IPOPT của bài thứ nhất, chỉ abstract tác giả bài thứ hai | Nguồn bổ sung cho xoay liên tục, các thành phần lồi, đường phân tách và hình có cung với khoảng cách tối thiểu. Có thể dùng cho vùng nhỏ. Nghiệm cục bộ không tạo chứng chỉ toàn cục. |
| N11 Turkeš và cộng sự, [Meta-analysis of adaptiveness](https://www.sciencedirect.com/science/article/pii/S037722172030936X) | Kế thừa abstract và highlights đã đọc ở A | Cần đối chứng cùng toán tử với lịch không thích nghi. Không chuyển hiệu ứng tổng hợp sang kỳ vọng của dự án. |

### Ranh giới đóng góp

**Thi đấu.** Một bản lai ít cấu phần có thể là lựa chọn tốt nhất nếu đạt WA thấp, chạy ổn và giải thích được phần tự làm. Theo thể lệ đã đọc, sáng tạo 20 điểm, kỹ thuật và AI 25, khả thi và ứng dụng 20, sản phẩm và demo 15, thuyết trình 10, AI có trách nhiệm và tuân thủ 10. Phần đội tự viết sẵn chịu điều kiện công khai trước khai mạc và khai báo, không được tính điểm sáng tạo, kỹ thuật theo Điều 9. Không tự ý công khai kho mã. Cần chốt cách áp dụng với phần kế thừa, mã nguồn mở và yêu cầu mới trước khi đóng gói. Demo nên hiện b trước/sau, phần thiếu, các mảnh dời, trạng thái kiểm và thời gian.

**Độ tin cậy.** Thành tựu hiện có là tạo các bố trí có log ghi nhận hợp lệ cục bộ, ghép lại theo bộ và lưu bản dự phòng. Chưa có xác nhận độc lập của BTC. Tệp ảnh hoặc tên `graph.json` không chứng minh vì sao đạt kết quả.

**Nghiên cứu.** Câu hỏi đáng giữ là liệu chọn một cửa sổ và một nhóm di dời dựa trên mức thiếu theo loại **cộng với khả năng trả lại các mảnh bị dời** có làm tăng tần suất hoàn thành b+1 so với chọn hình học thuần hay không. Phải khống chế cùng nguồn dải, cùng bộ sinh và cùng thời gian, so với việc tiếp tục thu chính dải ấy. Kết quả âm vẫn hữu ích nếu cho thấy nút thắt nằm ở nguồn dải hoặc chi phí kiểm.

**Tính mới.** Chưa đủ cơ sở nhận mới cho tối đa số bộ, mô hình $F(k)$, hai đồ thị, cụm lặp, loại vật cản, joint theo tên gọi hoặc dùng RL. Một đóng góp hẹp có thể nằm ở lựa chọn vùng sửa có xét khả năng bảo toàn lượng từng loại và phép đo tỷ lệ chuyển từ thiếu một phần sang đủ bộ dưới cùng hạn. Cần đọc sâu hơn về lựa chọn theo bộ, thay thế nhiều mảnh và chi tiết admission của GeoNest trước khi khẳng định.

## 10. Các điểm cần đối chiếu ở vòng sau

1. Có chứng cứ nào cho thấy H1 được tách khỏi hiệu ứng chọn raw, thời gian và thứ tự diện tích? Có bản ghi những vật cản thực đã dời trong ca 017 không?
2. Có đường kiểm chứng độc lập cho phép bù tường, phiên bản thư viện và tình trạng tròn, hay chỉ có kết quả qua validator tự viết?
3. Nếu tiếp tục cùng dải, hoặc chạy một solver tấm cố định đủ thời gian, sửa nông còn tăng số bộ không? Nếu có, joint có thêm giá trị ngoài single và quay lui không?
4. Điều gì trong tiêu chí chấm và phần tự làm của đội đáng đầu tư hơn sau khi đã có bản giải đáng tin cậy?

**Kết luận đóng băng B.** Chấp thuận khung kiểm soát mục tiêu, dự phòng và kiểm định của R0.2. Chưa chấp thuận đầu tư trọn kiến trúc. Quyết định tiếp theo nên dựa vào phép so **cùng hạn giữa tiếp tục solver mạnh và sửa nông từ dải gần đạt**, sau khi sửa đường chuyển đổi và đo thời gian. Chưa đọc C.

