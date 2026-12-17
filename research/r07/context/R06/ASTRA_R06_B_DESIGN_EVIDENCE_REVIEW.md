# IT Hackathon 2026 · Phản biện thiết kế và kiểm toán bằng chứng

**ASTRA R0.6 · Vòng B · 17/12/2026 · Đối chiếu R0.3–R0.5 với đề gốc và hồ sơ P0/P1**

## 1. Quyết định sau phản biện

**Giữ kiến trúc chung để nghiên cứu. Chưa chọn AdaGraph-Nest tích hợp làm cấu hình thi.** Tôi ưu tiên cho bộ giải trực tiếp D2 cạnh tranh độc lập với bộ giải dải D3 đã sửa cách xử lý mép. Cùng lúc duy trì D0 đặt mảnh đơn giản và phương án tự xây D6 nếu bộ giải ngoài không đủ điều kiện. Bước tích hợp đầu tiên đáng thử là lấy bố trí vượt khổ, giữ những mảnh đã vừa, chèn các mảnh thiếu và cho phép dời một vật cản. Chỉ thêm cơ chế phức tạp sau khi xác định nó giải quyết được thất bại còn lại.

Có ba lý do quyết định.

1. Trong hồ sơ cũ, chuyển từ P0 portfolio sang B1 tăng **15 bộ trên 9/12 đầu vào**, giảm tổng WA 5,550408 m², với thời gian tăng thêm đáng kể. B1 gồm phương án dự phòng P0 và nhiều lượt Sparrow. Chưa có một lượt D2 thực tế để đối chiếu. Vì thế chọn D3 thắng D2 lúc này cũng thiếu cơ sở như chọn chiều ngược lại.
2. Lợi thế tổng WA của nhánh sửa so với thêm thời gian cho Sparrow phụ thuộc hoàn toàn vào 017. Trong ca đó hai chế độ thành công đều thay cùng **một** mảnh cũ, còn tiến trình đối chứng hết giờ. Không có thuật toán phân hoạch clique, max-flow hay D5 trong đường chạy này.
3. Hai điểm cần sửa ngay trong đặc tả là cách diễn đạt miền cấm đóng ở R0.5 và vòng điều phối có thể ngừng nhận nghiệm khi hết quyền cấp việc. Ngoài ra có bằng chứng ở cấp mã nguồn được gắn phiên bản rằng phép bù biên cũ bỏ phí không gian. Mức thiệt về số bộ chưa biết.

| Quyết định | Phạm vi và hành động |
|---|---|
| Giữ | Nhu cầu theo loại, nhãn bộ gán muộn, mục tiêu $F(k)$, hai kho nghiệm làm việc và nghiệm đã kiểm, xác thực đúng byte, thời gian chung, nhiều phương án chạy độc lập |
| Sửa trước khi dùng | Quan hệ $<g$ ở hõm vừa khít, phạm vi chứng nhận, quản lý kết quả đang chuyển, thẩm định lớp chuyển đổi D3, ngân sách kiểm và ghi, phân biệt quy tắc của đề với chỉ số thí nghiệm |
| Thay cách đối chứng | Bỏ việc coi P0 là D0 mạnh, coi B1 là Sparrow thuần, hoặc dùng nhãn “graph” để gán công cho flow. Đưa D2/D3 độc lập và sửa một vật cản vào hàng đối chứng bắt buộc trong kế hoạch nghiên cứu |
| Tạm giữ để kiểm | Mẫu lặp, LP dịch đồng thời, D5 hữu hạn, phân hoạch clique và lọc hỗ trợ, chuyển trạng thái, song song. Mỗi phần có điều kiện thắng riêng |
| Tắt mặc định ở bản thi hiện tại | Huấn luyện và cập nhật chính sách E2–E4 khi chưa có dữ liệu phù hợp, mọi bộ giải chưa rõ quyền dùng, mọi thủ tục kết luận vô nghiệm vượt phạm vi chứng minh |
| Bác bỏ cụ thể | “017 cần ghép đôi để đạt 13”, “đã chứng minh hiệu quả max-flow”, “hai nhánh có cùng ngân sách thực”, “tối ưu chỉ cần không chèn thêm được vào bố trí hiện tại”. Đây là các suy diễn cần ngăn, kể cả khi tác giả đã tự cảnh báo |

### Tôi thay đổi gì so với bản A?

- **Thay ưu tiên đầu tư.** A đặt sửa va chạm cho đích kế tiếp lên đầu. Sau khi thấy 19/22 lần sửa cũ thực chất phải xây thêm ít nhất nguyên một bộ, tôi chuyển sang đối chiếu D2 và D3 trước, chỉ kích hoạt sửa theo tình huống. Đây là thay đổi thứ tự kiểm chứng, chưa đủ dữ liệu để kết luận D2 thắng.
- **Giữ và cụ thể hóa cận.** Công thức dùng diện tích thật cộng chu vi bao lồi ở A cũng đã có trong R0.3/01 §2. Tôi không nhận đó là ý tưởng riêng. R0.5 thận trọng hơn với hình lõm nhưng có thể giữ công thức cũ với chứng minh ở §4.
- **Nâng mức tin cậy về phiên bản, hạ mức tin cậy về bù mép cũ.** Từ chỗ thấy README và Cargo khác nhau ở A, nay đã truy đến tag spyrrow và nguồn jagua-rs liên quan. Vẫn thiếu định danh binary thực chạy.
- **Giữ quan điểm về AI, thay đối chứng cần có.** Đã đọc được phần thí nghiệm GeoNest mà sổ nguồn cũ chỉ có tóm tắt. Cần tách sinh vùng sửa có chẩn đoán khỏi học cách chọn vùng. Điều này cũng áp dụng cho tác dụng của graph trong thiết kế hiện tại.

**Ranh giới kiểm toán.** Bản A được lưu trước lần mở B, SHA-256 `35eec9431e5648f9d1b43199f20298e252556c019b0e2816f85ac77d3e0ed423`. ZIP B có SHA-256 `78196808956897b354c95207888fa5b0bf6368132143cc579d49a59f280c16b3`. Đã đối chiếu 278 mục với manifest B. Không mở C, kho dự án hoặc các phán quyết ngoài B. Không chạy solver, script benchmark, test suite, học mô hình hay checker BTC. Các phép tính dưới đây chỉ tổng hợp lại file lưu và đo các tọa độ đã tồn tại. Không tạo bố trí mới. Bảng phát hiện đi kèm cho biết nguồn, mức nghiêm trọng, độ tin cậy và việc cần làm.

### Cách đọc 45 phát hiện trong bảng đi kèm

Bảng có **3 BLOCKER, 27 HIGH, 14 MEDIUM và 1 LOW**. Ba điểm chặn chỉ áp dụng cho quyết định đưa vào bản thi. B-002 yêu cầu làm rõ quyền dùng thành phần ngoài trước khi tích hợp vào bản nộp. B-007 loại việc dùng nguyên bộ kiểm P0/P1 làm cổng xuất. B-040 giữ lại kết luận về khả năng đáp ứng 120 giây cho tới khi có phép đo toàn trình. Các điểm này vẫn cho phép nghiên cứu những phương án liên quan.

| Tra theo mã | Nội dung | Mục giải thích |
|---|---|---|
| B-001–B-010 | Quy định, mục tiêu, cận và hình học | §4, §8.3 |
| B-011–B-024 | D0–D6, cửa sổ, clique, luồng và bằng chứng hữu hạn | §5–6 |
| B-025–B-037 | Nguồn dữ liệu, chi phí lịch sử, đối chứng 017 và ca trái chiều | §2–3 |
| B-038–B-045 | Điều phối, thời gian, học, tích hợp và kiểm chứng trên PC | §7–8 |

Trong CSV, đường dẫn mặc định tính từ gốc ZIP B. Tiền tố `A/` trỏ tới ZIP A, “B §” dẫn đến báo cáo này. Một số mệnh đề bị bác là cách diễn giải có thể gặp khi đọc kết quả, kể cả khi tác giả đã giới hạn kết luận. Độ tin cậy đánh giá bằng chứng cho phát hiện, không dự báo mức cải thiện khi áp dụng khuyến nghị.

## 2. Dấu vết P0/P1 và những gì có thể kết luận

### 2.1. Độ tin cậy của dữ liệu

Tôi đọc bản đồ, giới hạn, mã, log, CSV, metadata và JSON đầu ra thay vì dùng `p1_summary.json` làm căn cứ duy nhất. Tất cả đường dẫn `P0/`, `P1/` trong mục này nằm dưới `historical/` của B.

- **Giải quyết một phần nghi vấn nguồn.** Đọc đúng 12 đường dẫn `train/` công khai theo `P0/data_manifest.json` [B1]. Cả 12 SHA của GitHub và SHA-1 tự tính trên tiền tố Git blob cộng nội dung đều khớp manifest. So sánh cây JSON với số thập phân đọc bằng Decimal cho thấy **12/12 bằng nhau về giá trị**, gồm cả thứ tự mảng. Ví dụ 017 có 9.371 byte ở nguồn và 31.239 byte ở bản cục bộ. Các bản cục bộ vẫn khác byte. Không chứng minh tiến trình ngày trước đã đọc đúng các byte này.
- 24 dòng `P0/run.log` khớp các trường CSV sau đổi kiểu. Bản `P1/p0_metrics.csv` trùng byte với `P0/results/metrics.csv`. Cả 5 file Python P0 có bản cùng tên trùng byte trong P1. Bản đồ 03 ghi có chỉnh sửa cách lặp sau pilot. Hai bản sao giống nhau không xác nhận lịch sử chạy đúng bản đang có.
- Đối chiếu 36 dòng của ba log P1 với 36 `meta.json` tương ứng, số bộ với `p1_metrics.csv`, 47 bản ghi với `raw_*.json` theo đích, chiều dài, mật độ và số lượng từng loại. Kiểm đếm nhóm theo `set_id` trên đầu ra chính đã lưu, đối chứng hết giờ lấy lại B1 theo mã. Tổng WA tính lại từ tọa độ nguồn bằng dây giày với Decimal. Khác biệt ở phần lẻ rất nhỏ do tính số thực, không thấy mâu thuẫn tổng điểm đáng kể.
- Không có biên nhận binary, máy và toàn bộ giới hạn tài nguyên thực thi. `requirements.txt`, tên bộ giải trong log và tag upstream làm tăng độ tin cậy về cấu hình dự định. Chúng không thay cho định danh hiện vật thực chạy. Không suy ra tương đương CPU, lượng RAM, số luồng thực hay tốc độ trên PC.

### 2.2. Tính lại kết quả và thời gian

$H$ là thu hồi bằng cửa sổ kể cả B1 dự phòng. $G$ là H rồi thử chèn và sửa. $E$ là B1 rồi thêm một lần chạy Sparrow độc lập. Không nhầm E lịch sử với E0–E4 của thiết kế điều phối. B1 lịch sử cũng khác B1 trong `MECHANISM_MATRIX.csv`.

| Nhánh | Tổng bộ | Tổng WA (mm²) | Trung vị giây của phần ghi riêng | Tổng giây của phần ghi riêng |
|---|---:|---:|---:|---:|
| P0 greedy | 184 | 39.651.071,2288710 | 0,183812 | 5,884800 |
| P0 portfolio | 193 | 35.920.145,3296975 | 0,264500 | 8,640236 |
| B1 | 208 | 30.369.737,3240810 | 9,945765 | 118,940886 |
| H | 208 | 30.369.737,3240810 | 0,206259 | 3,151199 |
| G | 209 | 29.851.060,7113705 | 4,257705 | 44,306208 |
| E | 209 | 30.089.325,5565960 | 3,799732 | 45,096107 |

Cột thời gian B1 là **phần tăng thêm sau P0**. G đã gồm H, tuyệt đối không cộng H lần thứ hai. Ghép từng dòng rồi mới lấy trung vị cho P0 portfolio + B1 được **10,273073 s**, thêm G được **14,397952 s**, thêm E thay G được **14,178838 s**. Tổng ba chuỗi trên 12 đầu vào lần lượt 127,581122, 171,887331 và 172,677230 s. Đây là cộng các khoảng đo của công việc lịch sử rời nhau. Không có số đo từ lúc chạy tiến trình chung đến khi kết thúc. G tốn nhiều thời gian hơn E ở 10/12 ca nhưng tổng thời gian thấp hơn do 001 và 017. Chỉ báo cáo một trung vị hay một tổng sẽ che điều này.

| Mã cuối | P0 đơn / portfolio | B1 / H | G / E | Nguồn cho các lượt sửa G, số bộ đích raw | G / E tăng thêm (s) | Ghi chú |
|---|---:|---:|---:|---|---:|---|
| 000 | 24 / 25 | 27 / 27 | 27 / 27 | 27, 27 | 4,305 / 3,528 | Thiếu ít nhất 12 mảnh |
| 001 | 20 / 21 | 21 / 21 | 21 / 21 | Không có cửa sổ được giữ | 0,155 / 3,606 | B1 giữ P0 |
| 002 | 22 / 22 | 24 / 24 | 24 / 25 | 24, 24 | 4,442 / 3,572 | E thắng |
| 017 | 10 / 12 | 12 / 12 | 13 / 12 | 13 | 0,757 / 4,007 | E hết giờ, G thắng |
| 083 | 6 / 6 | 7 / 7 | 7 / 7 | 7, 7 | 4,224 / 4,007 | Có sửa được một phần, E hết giờ |
| 154 | 14 / 15 | 16 / 16 | 16 / 16 | 16, 16 | 4,284 / 3,994 | Không tăng bộ |
| 250 | 26 / 26 | 31 / 31 | 31 / 31 | 31, 31, 31 | 4,791 / 4,004 | E hết giờ |
| 399 | 10 / 11 | 11 / 11 | 11 / 11 | 12, 12 | 4,208 / 4,007 | B1 giữ P0, E hết giờ |
| 512 | 6 / 6 | 7 / 7 | 7 / 7 | 7, 7 | 4,221 / 3,452 | Đích 7 thất bại hai lần rồi thành công |
| 645 | 21 / 22 | 23 / 23 | 23 / 23 | 23, 23 | 4,232 / 4,007 | B1 có 3 lượt, E hết giờ |
| 800 | 10 / 11 | 12 / 12 | 12 / 12 | 12, 12 | 4,348 / 3,448 | Có tiến bộ cục bộ |
| 999 | 15 / 16 | 17 / 17 | 17 / 17 | 17, 17 | 4,341 / 3,464 | Không tăng bộ |

P0 portfolio so với greedy tăng 9 bộ, giảm 3.730.925,8991735 mm². B1 so với P0 portfolio thắng/hòa/thua 9/3/0, giảm 5.550.408,0056165 mm². H trùng B1 về danh sách đặt trên cả 12. G hơn B1 ở 017, giảm 518.676,6127105 mm². E hơn B1 ở 002, giảm 280.411,7674850 mm². Do đó

$$
WA_G-WA_E=-518676{,}6127105+280411{,}7674850=-238264{,}8452255\ {\rm mm}^2.
$$

G/E là **1 thắng, 10 hòa, 1 thua về WA**. Bỏ 017 thì hiệu thành **+280.411,7674850**. Bỏ 002 thì còn **−518.676,6127105**. Trong 7 ca E có raw, G hòa 6 và thua 1. Không loại 5 timeout khỏi báo cáo chính và không coi so sánh phụ này là ước lượng không thiên lệch. Một lượt chạy trên 12 file đã tái sử dụng không cho phân phối hiệu quả hay độ ổn định nhiều hạt.

### 2.3. Mã thực chạy theo hồ sơ

| Nguồn | Phát hiện khi đối chiếu |
|---|---|
| `P0/solver.py:20–32,34–80,82–112` và `benchmark.py:8–16` | Greedy xếp các hộp bao với 0°/90°, portfolio thêm góc từ cạnh, thứ tự, kiểu chọn khoảng trống và thử đích. `GAP=1.001`, thùng nới một lần để tránh ép khe vào mép cuối. Cận hộp chỉ cho miền hộp. Hạn danh nghĩa 3 s, kiểm đồng hồ giữa bước. Đọc file trước và ghi sau khoảng đo. 017 có 0 lần kiểm hẹp trong diagnostics portfolio. Đây là đối chứng hộp, chưa phải D0 tiếp xúc vector |
| `P1/strong.py:28–40,61–95` | Dùng spyrrow thật theo mã, số worker cấu hình 1, seed 555 cộng chỉ số lượt, khởi chạy tiến trình mới. Khởi điểm $\min(U,\max(b+1,\lfloor0,8U\rfloor))$, sau thất bại có thể hạ đích. Đọc và kiểm P0, lưu bản tốt, giới hạn ngoài ghi 12 s. Không tính thời gian tạo P0. 47 lượt, 45 yêu cầu 2 s, 2 chỉ 1 s ở 002 và 250. Seed 555–558, riêng 645 dừng ở 557. Một lượt danh nghĩa 2 s ở 645 ghi 4,449709 s gồm chi phí ngoài lõi. Không có chứng cứ tách nguyên nhân |
| `strong_results/*/{attempts,meta,raw_*}.json` | 13 lượt ghi `full_valid`, 34 lượt còn lại đều có bề dài thực theo đỉnh lớn hơn 6000 trước khi cắt. Không có raw vượt chiều cao theo cực trị đỉnh. B1 dùng lại P0 ở 001, 017, 399. Thời gian tới tốt nhất bằng 0 trong các ca này là quy ước khởi tạo. `sparrow_only_best=0` là không có lần được nhận trong lịch đích do P0 chi phối, không phải điểm của một hệ Sparrow độc lập |
| `P1/augment.py:26–53,68–126,127–171,173–212` | Cửa sổ lọc theo số bộ, khoảng cách gốc 15 mm và tối đa 4 mỗi raw. Chọn tối đa 3 để sửa. Thử góc trục và hướng từ hai cạnh dài, mẫu hộp, lưới và ngẫu nhiên. Lập danh sách vật cản bằng STRtree, thử đơn hoặc đôi, rồi đặt lại vật cản theo thứ tự tham lam. Phần sửa bỏ qua toàn bộ đầu vào có đĩa. Không có max-flow, clique, giải nguyên, phân nhánh đầy đủ hay học chính sách |
| `P1/ablation.py:12–39` | E dùng đích B1+1, seed 559, 3 s nội bộ, timeout tiến trình 4 s. Không dùng bố trí để khởi tạo. Hết giờ ở 017, 083, 250, 399, 645, đều ghi lỗi timeout và giữ B1. Có 7 extra raw, chỉ 002 có `extra_solution.json`. Chẩn đoán ba chế độ chỉ chạy sau khi G thắng H. Đồng seed không tạo cùng tập ứng viên khi thứ tự tiêu thụ số ngẫu nhiên khác |
| `P1/summarize.py:9–27` | Đọc meta và kiểm lại các file B1, G, E cải thiện qua validator cục bộ với `assert`. Không khôi phục thời gian từ đầu đến cuối. Các trường `extra_sparrow_timeout_or_error` phân loại chung, đối chiếu log mới biết đều timeout. Không dùng assert có thể bị bỏ qua khi tối ưu Python làm cổng an toàn sản phẩm |

Phần `fill` ghi **22 lượt**, 743.632 tư thế được tính trong bộ đếm, 39 lần thử sửa, 2 lần chấp nhận sửa, 1 lần sửa đôi, 25 lần chèn trực tiếp và 1 cải thiện cuối. Không coi các tư thế là mẫu độc lập. Có 19 lượt lấy từ 9 raw vừa đạt số bộ B1, chiếm 36,212498/40,725508 s, tức 88,9185% thời gian `fill`. Ba lượt còn lại từ raw đích cao hơn, ở 017 và 399. Khi G thực sự được gọi sau B1, $b$ lúc đó đã biết. Việc dùng $b$ cuối để gắn nhãn ngược cho quyết định bên trong B1 mới là nhìn trước. Cần lưu $b$ và đích tại từng thời điểm.

**Sai lệch thời gian quan trọng.** `augment.py:175–196` bắt đầu đồng hồ 4 s sau khi đã thu hoạch, lưu, xếp hạng. `extra_elapsed_s` bắt đầu trước thu hoạch. Có 10/12 G vượt 4 s khi tính toàn bước. Riêng 250 ghi 4,790577 s. E đặt timeout cho subprocess, đọc và kiểm kết quả ở ngoài, cũng không phải hạn cứng của cả bước. Hai nhánh bắt đầu từ lợi thế thông tin khác nhau và không có cùng chi phí tiền xử lý. Việc dùng raw của B1 là lợi ích tích hợp hợp lệ nếu trả đầy đủ chi phí, nhưng không đo riêng giá trị graph.


## 3. Mổ xẻ 017 và hai phản ví dụ đối với cách chọn lượt sửa

### 3.1. Từ dải thừa đến bộ thứ 13

Trong `P1/strong_results/set_000017/`, B1 giữ 12 bộ từ P0. Bốn raw đều đòi 13 và không được nhận trọn. `raw_02.json` dùng seed 557, chiều dài báo 6049,871582 mm. Cực trị $x$ của đỉnh đã chuyển là 0,540286 và 6048,266914 mm, tức bề dài thực 6047,726628 mm. Chỉ dịch toàn cục không thể cứu. 15 loại, 29 mảnh/bộ, 377 mảnh đích.

Tôi lấy đúng gốc cửa sổ lưu trong `P1/aug_results/set_000017/meta.json` là −3,2975273437500148 mm, đối chiếu các đỉnh đã lưu theo phép dịch của `shifted` và biên 0,002 mm. Không tìm cửa sổ mới. Còn **372 mảnh**, thiếu ba `piece2`, một `piece0` và một `piece6`. Riêng `piece2` còn 23 với nhu cầu 2 mỗi bộ, nên cửa sổ chỉ cho 11 bộ dù B1 đang giữ 12. Nếu loại mọi trạng thái có ít bộ hơn nghiệm đang giữ sẽ bỏ đúng đường thành công này.

| Chẩn đoán cùng cửa sổ | Chèn trực tiếp | Số tư thế ghi nhận | Sửa được chấp nhận | Kết quả | Thời gian ghi (s) |
|---|---:|---:|---:|---|---:|
| direct | 3 | 18.381 | 0 | Thiếu 2 | 0,344550 |
| single | 4 | 28.033 | 1 đơn | 13 bộ | 0,539068 |
| joint | 3 | 30.224 | 1 đôi | 13 bộ | 0,592824 |

Dữ liệu ở `P1/control_results/set_000017/`. Chế độ direct là chèn cục bộ không dỡ vật cản, **khác D2**. Chế độ joint cho phép cả nhóm đơn. Log xác nhận lượt này có chấp nhận nhóm đôi. Giới hạn hai vật cản là trần cho cả single và joint.

**Bằng chứng sâu hơn tổng số.** So đa tập khóa (loại, toàn bộ đỉnh sau dịch) bỏ qua nhãn bộ, cả hai đầu ra đều giữ chính xác 371/372 mảnh cũ. Cùng mất tư thế của `piece9` có đỉnh đầu xấp xỉ (3369,461442224843, 1499,3445079611242). Cả hai thêm lại một `piece9` ở vị trí mới và thêm đúng 5 mảnh thiếu. Cùng có một `piece2` mới có đỉnh đầu (3256,281270645976, 1482,4733996075647) giao với `piece9` cũ theo khoảng cách miền bằng 0. Hai kết quả cuối chỉ khác vị trí `piece6` và `piece9`. Danh sách `joint.json` trùng `graph.json` sau đọc. Đây là sai khác ròng giữa hai đầu trạng thái, không đủ log để khôi phục mọi chuyển động trung gian.

**Kết luận hẹp nhưng hữu ích.** Tồn tại phương án đạt 13 từ chính cửa sổ này nếu cho thay một tư thế cũ và điền phần thiếu. Ca này không đòi hành động nhận hai mảnh đồng thời. Cũng chưa chứng minh rằng mọi cách chỉ chèn đều bất khả thi. Chế độ direct đã thử tập hữu hạn và dừng sớm. Đối chứng tiếp theo phải có nhánh cho di chuyển tối đa một mảnh cũ, cho lấy lại toàn bộ thời gian chưa dùng để đổi thứ tự hoặc lấy mẫu lại.

### 3.2. Kiểm tra số học trên tọa độ đã lưu

Đo hậu kiểm các file quyết định chênh lệch, dùng phép khớp phức từ đề với chỉ số đỉnh gốc, tính khoảng cách miền đa giác của các tư thế đã khớp bằng GEOS 3.13.1 trên máy kiểm toán. Đây là phép đo tọa độ tĩnh, có chung họ thư viện hình học với P0. Không phải xác nhận của BTC hay bằng chứng độc lập về tính đúng của GEOS. Không tạo hoặc tối ưu tư thế nào.

| Ca và đầu ra | Số mảnh | Dư khớp lớn nhất (mm) | Dư mép nhỏ nhất (mm) | Khe nhỏ nhất (mm) |
|---|---:|---:|---:|---:|
| 017 B1 | 348 | 2,74 × 10⁻¹² | −2,84 × 10⁻¹³ | 1,001000 |
| 017 single | 377 | 2,77 × 10⁻¹² | 0,002000 | 1,006000 |
| 017 joint và G | 377 | 2,77 × 10⁻¹² | 0,002000 | 1,006709 |
| 002 B1 và G | 624 | 2,74 × 10⁻¹² | 0,540024 | 1,039744 |
| 002 E | 650 | 2,74 × 10⁻¹² | 0,540351 | 1,039977 |

Mép âm rất nhỏ của 017 B1 nằm trong dung sai đề. Khe 002 B1 cũng cho thấy tham số tìm kiếm 1,04 không phải chứng nhận dưới dạng số thực rằng mọi khe cuối đều ít nhất 1,04. Không suy ra sai luật 1 mm.

### 3.3. Ca đối nghịch

- **002.** G lấy hai cửa sổ từ `raw_02` đích 24, thiếu 26 và 27 mảnh cho đích 25. Sau chèn còn thiếu 23 và 24. Hai lần B1 từng thử 25 nhưng không thành. E thử mới được 25, chiều dài báo 5994,849609 mm. Cần cho khởi động lại cạnh tranh với sửa khi phải xây gần nguyên bộ. Chưa thể quy công cho seed, thời gian hay một toán tử cụ thể.
- **399.** Cửa sổ tốt nhất chỉ thiếu 4, diện tích thiếu khoảng 33.349,745 mm², ít hơn 017 cả số mảnh và diện tích thiếu. Hai lượt đều không giảm thiếu hụt cuối. Điều đó bác bỏ quy tắc tất định “thiếu ít hơn thì chắc chắn dễ hơn”. Cần xét số tư thế phân biệt, khả năng hoàn trả vật cản và chi phí thay đổi bố trí.
- **083 và 512.** 083 có một lần sửa được chấp nhận nhưng thiếu 40 xuống 36 nên không tăng điểm. 512 thử đích 7 hai lần không thành rồi đạt ở seed 557. Đây là hai lý do không lấy số lần sửa làm phần thưởng cuối và không cắt đích theo một lần thất bại.

## 4. Kiểm toán toán học, hình học và cận

### 4.1. Phần giữ và điều kiện áp dụng

Mô hình R0.5/01 §§1–2 đúng cho đề hiện tại với loại có $q_i>0$, mã duy nhất, số bộ nguyên và không có liên kết vị trí trong cùng bộ. Nếu $F$ sạch có $c_i$ bản, $b=\min_i\lfloor c_i/q_i\rfloor$ vừa là cận trên vừa đạt được bằng xóa dư và chia nhãn. $F(k)\Rightarrow F(k-1)$ do xóa. Tối đa hóa $k$ giảm WA cho một test, còn tổng WA tương ứng tối đa hóa $\sum_t A_t b_t$. Sai khác dưới 0,01 mm² được coi là hòa theo mức quy định, không tự thay bằng so tương đối. Dùng tổng WA là diễn giải phù hợp nhất hiện có, chưa biết quan hệ với thang 100 điểm, ngoại lệ trừ bộ hay phạt test và cách đo thời gian phá hòa. Khi một bộ cực nhỏ nằm trong vùng hòa, tăng $b$ không đương nhiên thắng về thời gian.

R0.4/03 I1–I10 là các bất biến tốt nếu **I3–I6 áp dụng đúng loại trạng thái**. Bố trí vượt khổ hoặc cho chồng tạm không thể đồng thời thỏa các điều kiện xuất. Gắn trạng thái, chính sách số, phạm vi và tập con được kiểm. Dùng tử số trên và mẫu số dưới khi lấy cận. Không tăng kích thước hình gốc, đổi thứ tự đỉnh thẳng hàng hay gộp hai loại đối xứng.

### 4.2. Cận nở và phần bị bỏ sót

Đặt $L'=L+2\varepsilon,\ W'=W+2\varepsilon,\ 0<r<(g-\varepsilon)/2$. Các mảnh sau khớp đáp ứng dung sai hình học, nở mỗi mảnh thêm đĩa $D_r$, cho những miền rời nhau trong hình chữ nhật nới dung sai rồi nở. Do đó

$$
U_r=\left\lfloor\frac{L'W'+2r(L'+W')+\pi r^2}{\sum_i q_i\,l_i(r)}\right\rfloor,\qquad
l_i(r)\le |S_i\oplus D_r|.
$$

Điều kiện nghiêm trong R0.5/01 §3 đơn giản hóa chứng minh. Dùng cùng $r$ hoặc khoảng chứa được kiểm soát cho tử và mẫu. Không lấy cận ở $g+\delta$ hay tấm bị thu nhỏ rồi tuyên bố tối ưu theo checker. Không dùng `floor(ratio+1e-12)` như chứng nhận làm tròn. Ví dụ giá trị thật 17 nhưng máy tính ra $17-2\cdot10^{-12}$ thì nudge đó vẫn cho 16. Với tọa độ gốc tối đa 6 số thập phân, dùng dây giày số nguyên đã nhân thang với bề rộng số đủ, kiểm tràn, lấy khoảng cho căn, chu vi, $\pi$. Nếu cận đã làm tròn ra ngoài vẫn bất định, chọn cận trên lỏng hơn. Khi $U<b$ phải vô hiệu cận và lưu nguyên nhân.

- Đĩa và đa giác lồi có công thức diện tích nở đúng. Brunn–Minkowski trong R0.5 cho $l_{BM}=(\sqrt{a_i}+r\sqrt{\pi})^2$ với miền compact. Đúng nhưng có thể yếu.
- Với đa giác đơn liên thông, giữ $l_H=a_i+r\,p(\operatorname{conv} S_i)+\pi r^2$ của R0.3. Ở hầu hết $s>0$, đạo hàm diện tích nở bằng chiều dài các lớp khoảng cách. Biên ngoài dài ít nhất bằng chu vi bao lồi của miền nở, tức $p(\operatorname{conv} S_i)+2\pi s$. Lấy tích phân từ 0 đến $r$ được cận. Xem [B7]. Do bất đẳng thức đẳng chu cho bao lồi, $p(\operatorname{conv} S_i)\ge2\sqrt{\pi a_i}$, nên $l_H\ge l_{BM}$ trong số học thật. Không suy từ cận mẫu tốt hơn sang chắc chắn giảm phần nguyên.
- Phân biệt với **thay diện tích thật bằng diện tích bao lồi**, việc R0.5 cảnh báo đúng. Ví dụ hình L gồm hai nhánh $10\times1$ chung hình vuông đơn vị, diện tích 19, bao lồi 59,5. Khi $r$ nhỏ, diện tích nở thật gần 19, nên lấy 59,5 làm cận dưới là sai. Tương tự không áp đẳng thức Steiner với chu vi gốc cho mọi hình lõm.
- Tính lại mô tả 4/12 bằng diện tích và chu vi bao lồi trên các hình lưu. 001 từ 28 xuống 27, 002 từ 32 xuống 31, 250 từ 42 xuống 41, 645 từ 30 xuống 29. Tám ca kia không đổi. Giá trị phần nguyên giữ nguyên khi đối chiếu $r=0,499999$ và tấm nới dung sai. Không ca nào chạm cận. Đây là kiểm tra số học mô tả, chưa dùng số học khoảng để chứng nhận tại máy chấm.

Cận bổ sung rẻ cho một loại là kiểm **cùng một góc** có thỏa cả hai chiều. Với bao lồi, chia miền góc tại các lần đổi đỉnh cực trị theo hai trục. Trong từng khoảng, mỗi bề rộng là tổ hợp sin và cos của một hiệu đỉnh cố định. Giao hai tập nghiệm bất đẳng thức chiều dài và chiều cao, gồm cả đầu mút. Chỉ khi mọi khoảng được phủ và bị loại bằng tính toán bảo thủ mới kết luận không thể có một bộ. Cực tiểu hai chiều tại hai góc riêng không đủ.

### 4.3. Hai chỗ dễ làm sai dù công thức gần đúng

**HIGH · Miền cấm ở chỗ vừa khít.** R0.5/02 §4 viết miền nở và gọi các điểm nội thất là vi phạm. Nếu $D_g$ là đĩa đóng thì mệnh đề này sai nói chung. Dùng mảnh chữ U có rãnh thẳng rộng 4 mm, sâu 10 mm, đặt đĩa bán kính 1 ở giữa rãnh, cách xa đáy và miệng. Hai khe bên bằng đúng 1. Dịch ngang chút nào cũng làm khe nhỏ nhất giảm, dịch dọc nhỏ vẫn có khe bằng 1. Cả một lân cận thuộc tập $\{d\le1\}$ nên điểm hợp lệ này ở **nội thất tập đóng**. Dùng trực tiếp $\{d<g_s\}=Q\oplus(-A)\oplus D_{g_s}^{\rm mở}$ hoặc giải quyết bằng phép so khoảng cách. Tập mức $d=g_s$ có thể chứa khe một chiều và điểm cô lập. Lấy mỗi biên ngoài mất ứng viên. Nếu chỉ lấy mẫu thì đây là mất cơ hội, nếu dùng để loại có chứng nhận thì phải chặn chức năng đó. R0.3/02 A1 đã nêu phân biệt dấu, cần giữ đến mã.

**HIGH · Cận góc và chứng cứ phụ thuộc miền.** R0.5/02 §6 đúng theo bất đẳng thức tam giác và độ dài dây cung. Với bán kính tính từ đúng neo, độ dịch Hausdorff tối đa là $H=\sqrt{h_x^2+h_y^2}+2\rho\sin(h_\theta/2)$. Dùng hai cận $d^-,d^+$ tại tâm. Nếu $d^- - H\ge g_s$ thì cả ô qua cặp này. Nếu $d^++H<g_s$ thì loại cả ô. Hai ô động dùng tổng hai $H$. Kiểm tường theo từng cực trị, tách khoảng góc quấn qua 0, giữ điểm biên, làm tròn $H$ lên. Với $\rho=1000$ mm, lệch 0,1° đã cho tối đa khoảng 1,745 mm. Tái dùng cạnh xung đột theo bucket góc không có bảo chứng là sai. Có thể chọn neo gần tâm đĩa bao nhỏ để siết $H$, đồng thời đổi hộp dịch chuyển tương ứng và giữ ánh xạ về đỉnh gốc.

Chiều của bộ lọc AABB, bao ngoài, hình trong ở R0.5/02 §3 đúng. Bao ngoài cách đủ xa chứng minh qua, hình trong cách quá gần chứng minh xung đột. Hai trường hợp đảo chiều chỉ cho chưa biết. Ví dụ đĩa ở hõm U và bao lồi chữ U giao nhau dù hai mảnh thực đủ khe. Raster, EDT, đĩa nội tiếp thưa và khoảng cách GJK trên bao lồi không tự thay thế khoảng cách miền lõm. Cache phải tách cặp tĩnh theo góc tương đối và tọa độ tương đối chính xác khỏi danh sách vật cản theo phiên bản. Đổi biên, đơn vị, neo, độ chính xác, mô hình đĩa hay chính sách khe đều có thể mất hiệu lực.

### 4.4. Kiểm định cũ so với hợp đồng mới

`P0/geometry.py` và bản P1 giống nhau. Dòng 28–41 dùng trung bình đỉnh, tích vô hướng và tích có hướng, $\theta=\operatorname{atan2}(\sum p'_j\times q'_j,\sum p'_j\cdot q'_j)$ đúng dấu. Dòng 74–114 kiểm trên bản khớp, hộp tròn có bán kính, khoảng cách GEOS giữa miền hoặc tâm rồi trừ bán kính, chấp nhận khe từ $1-\varepsilon$, hộp bỏ xa ở $1+\varepsilon$ theo hướng bảo thủ. Khoảng cách sau trừ có thể âm, không ảnh hưởng phép kiểm vi phạm ngưỡng dương. Đếm đúng từng bộ và trả 0 nếu có lỗi. Không nhân bản cách xử lý điểm lỗi chưa được BTC xác nhận.

**BLOCKER khi dùng nguyên trạng làm cổng nộp.** `validate` không kiểm đầy đủ lược đồ. `{"placements":{}}` làm vòng lặp rỗng và có thể được coi như 0 bộ hợp lệ. Tọa độ boolean qua được `math.isfinite` trong Python. `center` và `vertices` thừa không được phân loại. Cần chính sách cho khóa trùng, số cực trị, đầu ra không hữu hạn, hình suy biến sau đọc, lỗi GEOS, đỉnh thẳng hàng, sai số gần biên. Dưới sai số tuyệt đối, khớp gần đúng không chứng minh không hề phản chiếu hoặc biến dạng ở tỉ lệ cực nhỏ. Ví dụ tam giác cao $10^{-6}$ mm bị ép mất một phần chiều cao có thể nằm trong dung sai sau khớp. Không cho lật hoặc scale trong nguồn sinh, tái dựng từ phép quay và dời. So sánh thực tế với checker khi có.

P0 kiểm trước ghi. P1 đọc lại một số đầu ra trong bước tổng hợp sau đó. Chưa có hợp đồng bắt buộc kiểm đúng byte và chỉ phát đúng byte đã kiểm ở mọi đường. 12 test P0 và 18 test P1 là số log lịch sử, 18 đã bao gồm 12, không cộng thành 30. Test adapter dùng đối tượng mô phỏng, test đĩa trong cửa sổ không kiểm đường sửa hỗn hợp. Cần thêm cặp song song sát ngưỡng, chứa nhau không giao biên, đĩa bao đa giác, cùng bộ khác bộ, đảo chỉ số, tọa độ lớn được dịch về gốc, số học gần $10^{-6}$ và xác nhận lỗi theo từng mã checker.


## 5. Graph, flow và mô hình hữu hạn

### 5.1. Kết luận chứng minh

**Giữ định lý thiếu sức chứa của R0.5/05.** Điều kiện quan trọng nhất là xác định đúng bài toán con trước khi nói vô nghiệm. Tôi đề xuất gắn vào từng chứng cứ bộ khóa $(I,F,P,k,d,\Pi,\gamma,\mathcal B)$ gồm đầu vào, các tư thế giữ cố định, danh sách ứng viên cụ thể, đích, vector thiếu, phân hoạch, chính sách hình học và điều kiện nhánh. Ghi cả phiên bản nhân hình học, hạn chế định danh, quyết định đã ép hoặc đã cấm. Chỉ số phiên bản cục bộ có thể trùng giữa hai worker. Dùng định danh snapshot bất biến kèm nguồn hoặc nội dung chuẩn hóa để tránh nhầm.

$F$ phải sạch dưới chính sách đã công bố cho bài con. $P$ gồm tư thế một mảnh hợp biên, tương thích với $F$ nếu tuyên bố tập đã lọc chính xác. $d_i=\max(0,kq_i-c_i(F))$, $D=\sum_i d_i$. Mỗi đỉnh thuộc đúng một clique, mọi đôi trong clique đều có bằng chứng xung đột. Singleton hợp lệ. Đồ thị giống nhau giữa loại, quan hệ ứng viên–vật cản và xung đột ứng viên–ứng viên có ba ý nghĩa khác nhau.

Với mạng nguồn → loại sức chứa $d_i$, loại → clique có ứng viên sức chứa 1, clique → đích sức chứa 1, mọi nghiệm chọn đủ biến thành luồng nguyên $D$ vì mỗi clique nhận tối đa một tư thế. Do đó:

- Có một luồng $D$ là đủ để vượt phép thử cần. Không chứng minh bố trí tồn tại. Hai ứng viên A, B thuộc hai singleton nhưng va nhau cho luồng 2 và không thể cùng đặt.
- Luồng tạm $v<D$ tự nó không chứng minh điều gì. Chẳng hạn mới đẩy 1 trong hai đường độc lập, dừng vì timeout. **Không cần nhất thiết biết giá trị cực đại chính xác** nếu đã có một lát cắt được kiểm độc lập có dung lượng $<D$ hoặc nhóm loại $T$ thỏa $|N(T)|<\sum_{i\in T}d_i$. Đó là cận trên đủ để bác khả thi. Cách diễn đạt rộng hơn này phù hợp R0.5/08 §2. Nếu báo giá trị cực đại và độ thiếu đúng bằng $D-v$, cần chứng minh tối ưu, ví dụ luồng và lát cắt bằng nhau.
- Khi mọi cặp trong nhóm có điểm chung cách **mỗi miền** nhỏ hơn $g_s/2$, bất đẳng thức tam giác chứng minh clique. Dùng dấu không nghiêm là sai ở tiếp xúc vừa đủ. Chuỗi ba đĩa bán kính 1 có tâm thẳng hàng tại $x=1,3,5$, cùng $y=1$, cặp kề xung đột nhưng hai đầu cách miền 2. Gộp thành phần liên thông thành một clique có thể bác oan đích hai bản.
- Nhiều clique cùng chứa một đỉnh có thể dùng làm bất đẳng thức riêng trong mô hình nguyên. Không cộng sức chứa, số thiếu hoặc luồng của nhiều phân hoạch như thể các tư thế độc lập. Nếu có nhiều phân hoạch đúng, chỉ cần một phân hoạch chứng minh thiếu. Mỗi phân hoạch cần kiểm tính phủ, không trùng và hướng của chứng cứ.
- Có thể bỏ cạnh xung đột chưa rõ trong **thư giãn**. Có thể giữ ứng viên chưa rõ với $F$ như một siêu tập có ghi rõ, rồi kiểm khi chọn. Nếu thay vào đó xóa ứng viên chưa rõ để chạy an toàn, vô nghiệm chỉ đúng trên tập nhỏ còn lại. Không suy ra vô nghiệm tập ban đầu. Tương tự, một tư thế ở khe 1,001 có thể xung đột với chính sách 1,003 của tìm kiếm mà vẫn hợp lệ theo đề.

### 5.2. Lọc cạnh hỗ trợ và một cải tiến có thể chứng minh

Với luồng đủ $D$ và $d_i>0$, ép một đơn vị $i\to C$, bỏ $C$ rồi hạ $d_i$ một đơn vị. Nếu có chứng cứ luồng còn lại không đạt $D-1$ thì không tư thế loại $i$ trong $C$ có thể tham gia nghiệm **đúng nhu cầu còn thiếu** trong nhánh này. Ví dụ $d_A=d_B=1$, $C_1=\{a_1,b_1\}$, $C_2=\{a_2\}$. Ép $a_1$ làm B hết chỗ. Nếu sau đó thêm $b_2$ ở $C_3$ và tương thích $a_1$, kết luận cũ hết hiệu lực. Không xóa vĩnh viễn. Với mô hình cho phép dư, phát biểu về tư thế được chọn để thỏa nhu cầu, không phát biểu cấm tư thế trang trí dư ở bài khác.

**Thay thử từng cạnh bằng kiểm chu trình dư nếu chi phí đáng kể.** Sau khi đã có luồng nguyên đủ, một cung loại–clique đang dùng có hỗ trợ. Với cung chưa dùng $i\to C$, nó có hỗ trợ khi và chỉ khi có đường từ $C$ về $i$ trong mạng dư đầy đủ. Có đường thì tăng một đơn vị quanh chu trình, vẫn giữ nguyên giá trị luồng. Ngược lại hiệu của hai luồng đủ là tuần hoàn, cung mới tăng phải thuộc một chu trình dư. Vì đã có cung xuôi, chỉ cần kiểm hai đầu thuộc cùng thành phần liên thông mạnh. **Giữ cả đỉnh đích trong mạng dư.** Với một loại cần 1, hai clique, đang dùng clique thứ nhất, chuyển sang clique rỗi cần đường qua đích và cung ngược về clique cũ. Bỏ đích sẽ loại nhầm. Một lần phân rã tốn $O(|V|+|E|)$ sau luồng, chưa tính dựng clique. Đây là cụ thể hóa gợi ý R0.3 C3 bằng kết quả cùng họ với Régin 1996 [B5]. Đối chiếu với ép từng cạnh trên cùng mạng trước khi dùng.

### 5.3. D5 và trường hợp có tương tác nhiều chiều

Với đúng các tư thế một mảnh và chỉ có luật hiện tại, cặp xung đột đầy đủ, biên và số lượng là đủ. Không có vi phạm hình học bậc ba độc lập khi mọi cặp đã hợp lệ. Tương tác nhiều chiều xuất hiện khi **chọn**. Ví dụ ba loại A, B, C mỗi loại có hai vị trí trái/phải ở hai vùng, mỗi vùng chỉ nhận một mảnh. Từng cặp loại đều có thể cùng đặt nhưng cả ba thì thiếu một chỗ. Các kiểm tra riêng lẻ bỏ sót, Hall bắt được nếu phân hoạch đúng. Trường hợp khác, hai clique $C_1,C_2$ mỗi clique có A và B, hai cặp A–B chéo đều xung đột. Luồng vẫn đủ, thậm chí từng cung được hỗ trợ, song D5 vô nghiệm. Không đưa điều kiện nhóm thành một đỉnh đơn vị khi cụm tiêu thụ nhiều mảnh.

R0.5/05 §4 đúng về hướng thư giãn. Gọi $X$ là tập nghiệm thật trên $F,P$, $\bar X$ chỉ chứa ràng buộc chắc chắn, vậy $X\subseteq\bar X$. Chứng minh $\bar X$ rỗng đủ loại $X$. Nghiệm của $\bar X$ cần kiểm hết cặp đã chọn và biên. Nếu chưa rõ, trả UNKNOWN hoặc tách nhánh hẹp gắn nhãn. Không thêm một cạnh chỉ vì bộ kiểm số học lỗi. Nếu thay đổi $F$ hay tái tạo $P$ khi thêm lát cắt thì không còn lập luận hữu hạn trên cùng tập.

**Thiếu trong giả mã B&B.** Phải quy định kết quả gộp của hai nhánh. Một SAT có nhân chứng đã kiểm thì trả SAT. UNSAT chỉ khi cả hai UNSAT cùng phạm vi. Một UNKNOWN và một UNSAT cho UNKNOWN, kể cả khi tới lá $D=0$ mà kiểm hình học chưa phân định. Nếu $D=0$ với $F$ chưa sạch thì chưa có nghiệm. Phân biệt `FEASIBLE` và `OPTIMAL` khi tối đa hóa số bộ. Chặn miền số nguyên và tràn, lưu trạng thái backend và lý do dừng. Mô hình MILP gắn nhãn tối ưu theo dung sai bộ giải chưa đương nhiên là chứng minh số học chính xác.

### 5.4. D4, khôi phục một ý tưởng R0.3 bị mờ ở R0.5

Công thức đếm sau chuyển trạng thái đúng với $R$ là **tập hợp** mảnh cũ bỏ đi và $A$ là các mảnh mới thực sự còn lại. Với $q=(2,1), k=3$, đã có $(5,2)$, đưa một B vào và bỏ hai A thành $(3,3)$, còn thiếu ba A. Nếu hai mảnh mới cùng đẩy một vật cản, chỉ đếm vật cản một lần. Nếu chuỗi đẩy tiếp một mảnh vừa đưa vào, dùng hiệu ròng giữa hai snapshot hoặc tính lại toàn bộ. Một biến đếm tích lũy sự kiện có thể đếm hai lần. Thử phải giao dịch nguyên tử, thất bại quay về $F_0$. Mọi di chuyển của mảnh giữ lại làm đổi phạm vi.

**Đối thủ tôi muốn đưa trở lại là chọn đồng thời mảnh bỏ và tư thế mới**, đã phác ở R0.3/04 C2, nhưng D4 hiện chủ yếu chọn $R,A$ trước D5. Lấy lõi cố định $F_c$, tập mảnh cũ tùy chọn $B$, ứng viên mới $P$ đã loại xung đột với lõi. Cho $u_j=1$ khi giữ mảnh $j\in B$, $x_p=1$ khi nhận tư thế $p$. Giải

$$
c_i(F_c)+\sum_{j\in B_i}u_j+\sum_{p\in P_i}x_p=kq_i,\qquad
x_p+u_j\le1\ (j\in B(p)),\qquad x_p+x_l\le1\ (p\sim l).
$$

Bổ sung $\sum_{j\in B}(1-u_j)\le r_{\max}$ nếu cần. Lõi không được dư quá đích khi dùng đẳng thức. Cho mảnh dư vào tập tùy chọn hoặc dùng bất đẳng thức đủ số rồi xóa dư, khi đó phải nói rõ giới hạn thay đổi sau xóa. Tối thiểu hóa số mảnh cũ bị thay tại đích cố định để kiểm định tình huống như 017. Với mảnh đồng loại trao đổi được, tránh ràng buộc định danh giả. So với liệt kê $R$ trước trên **cùng tập hợp tất cả tư thế**, cùng ngân sách sinh, cạnh và giải. Chi phí có thể bùng nổ theo $|B|+|P|$, nên áp trước cho vùng nhỏ. Nếu đa số thất bại do không có tư thế phù hợp, thêm vùng và góc trước khi tăng thời gian giải nguyên.

## 6. Kiểm từng động cơ và giao diện với phần mềm ngoài

| Động cơ | Phán quyết và điều kiện sử dụng | Đối chứng quyết định |
|---|---|---|
| D0 · đặt tiếp xúc | Giữ độc lập. Cạnh song song, giao tiếp xúc, góc lệch và hõm lõm có ích hơn hộp trong một số cấu hình. Không bảo đảm đủ tư thế. Đừng để một loại chưa có vị trí làm dừng cả lượt | P0 hộp, trái–dưới nhiều lượt, beam, có và không có điểm giữ chỗ |
| D1 · cụm | Giữ tùy chọn. Chuẩn hóa góc mảnh đầu về 0 hợp lý khi cả cụm còn được xoay tự do. Với đĩa phải giữ đúng tâm. Duyệt lượng tồn, thử mảnh lẻ, kiểm từng mảnh sau tháo | D0, khối tuần hoàn native, khối cứng và khối tháo được, tính cả phát hiện mẫu |
| D2 · tấm cố định | Ưu tiên đối chứng đầu tiên. Dùng một thùng, k lần nhu cầu, feasibility, cấm lật, khe giữa mảnh riêng, khe biên 0 hoặc dư có chủ ý. Lỗi hoặc hết giờ là chưa biết | PackingSolver tree, local search và cấu hình tự chọn theo đúng gói khả dụng. So D3 và D6 ngang ngân sách |
| D3 · dải | Giữ như đối thủ ngang hàng. Tính lại bề rộng thật, dịch toàn cục trước khi cắt, sau đó quét cửa sổ và sửa. Phiên bản cũ có khả năng mất biên, xem dưới | Dải riêng, dải + cắt, dải + cắt + sửa, chạy thêm một lượt mới và tiếp tục từ nghiệm hợp lệ nếu API cho phép |
| D4 · sửa | Ưu tiên chèn lại nhiều thứ tự và dời một vật cản. Mở rộng chuỗi, nhận nhiều mảnh hoặc phá vùng khi còn lỗi cụ thể | Lấy mẫu lại không dỡ, cùng vùng dỡ ngẫu nhiên, đơn/đôi cùng trần dỡ, D5 chọn đồng thời, D2 có thêm thời gian |
| D5 · hữu hạn | Giữ làm đối chứng và công cụ kiểm bằng chứng. Dùng từ toàn tấm nếu tập đủ nhỏ. Đừng mặc định phải dựng graph đầy đủ | MRV và kiểm trước, lazy B&B, CP-SAT/MILP, có và không flow, cùng tập gốc |
| D6 · liên tục | Giữ như đối thủ tự xây và bước sửa vị trí. Đổi góc khi vị trí rời rạc thiếu. Không đồng nhất giảm loss với tăng bộ | Dịch đơn, dịch đồng thời, có/không điều chỉnh góc và trọng số, so khởi động lại |

**D1.** Với ma trận $M=[u\ v]$ khả nghịch, nếu hai cụm bán kính bao $R$ xung đột thì $\|Mz\|\le2R+g_s$, suy ra $\|z\|\le(2R+g_s)/\sigma_{\min}(M)$. Làm tròn $R$ lên, $\sigma_{\min}$ xuống, loại $z=0$ khi kiểm giữa các bản, vẫn kiểm nội bộ riêng. Cơ sở gần song song cho nhiều tổ hợp số nguyên ngắn. Chẳng hạn $u=(100,0),v=(199,1)$ cho $2u-v=(1,-1)$ dù từng vectơ dài. Chỉ xét hàng sát nhau hoặc tám láng giềng là thiếu. Nếu chỉ dùng bản hữu hạn, kiểm đúng các cặp thực giữ là đủ, không cần chứng minh lưới vô hạn.

**D2.** Tài liệu và mã PackingSolver [B2] phân biệt miền góc đầu vào với góc thực đã xét. Cây chọn góc song song trục theo cạnh hoặc bao lồi, direct trigonometry cũng có danh sách hữu hạn. Đừng gọi hai đường này là giải đầy đủ góc liên tục. Chế độ global nonlinear programming có biến sin/cos và đường tách, cần SCIP, không hỗ trợ cung tròn hay fixed items theo trang đã xem. Các động cơ NLP/black-box có phụ thuộc riêng. Tính năng ở lược đồ chung không đảm bảo tổ hợp cụ thể tương thích. Một lệnh nhận nghiệm ban đầu không đồng nghĩa khóa bất động các mảnh cũ khi sửa.

**D3 · phát hiện phiên bản cụ thể.** Công thức tổng quát R0.5/04 §2 đúng với độ lùi thực tế $\mu$ đã biết. Nguồn spyrrow v0.10.0 chuyển `None` không có bước góc thành xoay liên tục và truyền `min_items_separation` trực tiếp. Cargo chỉ Sparrow ở revision `b8ef03312b7a195895f6c5332c6674dd78420ede` và jagua-rs 2.0.0. Ở nguồn jagua-rs v2.0.0 được đọc, importer đặt offset $s/2$, chế độ Inflate cho mảnh và Deflate cho thùng [B3–B4]. Với hình học offset lý tưởng, độ lùi của **mảnh gốc** là $s$, không phải $s/2$.

P1 dùng $s=1,04$, $\delta_w=0,02$, $H'=1501$, dịch $-0,50$. Theo ngữ nghĩa trên, mép vật lý kỳ vọng gần $1,04-0,50=0,54$ mm. Trên 47 raw cũ, giá trị nhỏ nhất của mép dưới là 0,539675 mm và mép trên 0,540105 mm, phù hợp với suy luận. Nếu xác nhận đúng phiên bản và phép nở, thử đối chứng $H'=W+2s-2\delta_w=1502,04$, chiều dài cho phép ngoài $6002,04$, dịch $-1,02$ trên hai trục. Mở lại **1,04 mm tổng chiều cao hữu dụng** theo mô hình so với P1. Không khẳng định thêm bộ, không hardcode cho bản khác. Đo bằng fixture chạm từng tường, cả hai tường đối nhau, cặp mảnh, hướng xiên, tọa độ nguồn âm, đĩa và mảnh lõm. Kiểm lại trên mảnh gốc, không lọc chỉ theo chiều dài backend.

Xấp xỉ đĩa bằng đa giác đều ngoại tiếp $h$ cạnh với bán kính đỉnh $(r+\eta)/\cos(\pi/h)$ bảo thủ trong số học thật nếu không bị đơn giản hóa vào trong. Độ dư theo đỉnh có thể gây mất chỗ. Không thay đĩa kiểm cuối. CLI tạm `sparrow_adapter.py` khác `strong.py` ở tham số và đường gọi. Tài liệu spyrrow cảnh báo xuất warm start với khe hoặc chiều cao khác có thể không hợp lệ và khiến CLI vượt thời gian. Không chuyển bố trí thiếu hoặc vượt biên thẳng vào API đòi nghiệm khả thi đầy đủ.

**Cửa sổ.** Mảnh có cực trị $[l_j,r_j]$ được giữ khi gốc thuộc $[r_j-L+\delta_w,l_j-\delta_w]$ với quy ước trừ gốc khỏi tọa độ. Quét đầu vào trước khi xóa đầu ra tại cùng vị trí cho khoảng đóng. Công thức đúng cho tập cố định sạch giữa các mảnh, kiểm $y$ với cùng phép dịch. Nếu có xung đột sẵn, số đếm quét chỉ là tiềm năng. `augment.py:43` lưu bản sao `tuple(active)` tại nhiều sự kiện, có thể tốn bậc hai cả thời gian và bộ nhớ. Bảng R0.5 $O(N\log N+Nm)$ chỉ đạt nếu giữ đếm và gốc, dựng lại vài cửa sổ được chọn sau. Kiểm H đã xóa dư không xác thực tất cả mảnh trong `w['parts']` chuyển sang G. Cần kiểm tập thực giữ. Nếu nhiều mảnh thừa cả hai chiều, mở rộng sang mỗi mảnh cho một hình chữ nhật gốc cửa sổ $(x,y)$, quét hai chiều cho ca có đủ ngân sách.

**D6.** Với pháp tuyến đơn vị cố định $u$, bất đẳng thức $u\cdot(t_b-t_a)\ge h_A(u)+h_B(-u)+g_s$ đúng dấu và đủ cho cặp đã xoay cố định. Nếu không chuẩn hóa, nhân $g_s$ với $\|u\|$. Phân rã hình lõm thành phần lồi và dùng pháp tuyến riêng cho từng cặp phần, nhưng chung tịnh tiến cho mọi phần cùng mảnh. Hình nằm trong hõm có thể không tồn tại một đường tách toàn hình. Cặp xa chỉ bỏ khi chặn được chuyển động hoặc kiểm và bổ sung lại. LP không khả thi ở một bộ pháp tuyến không bác bố trí khác. Chỉ dùng khoảng cách miền sẽ phẳng khi xuyên nhau, chỉ dùng diện tích giao sẽ bằng 0 khi chạm hoặc còn thiếu khe. Cần phần phạt thiếu khe cả ở tiếp xúc và thước đo xuyên khi chồng. Đồng nhất thang góc bằng bán kính quay, đo số lần vượt ngưỡng bộ thay vì so loss khác thang.


## 7. Điều phối, học chính sách và giới hạn 120 giây

### 7.1. Lỗi vòng đời có thể bỏ lỡ nghiệm

**HIGH · R0.5/07 §1.** Điều kiện `while supervisor.can_allocate_and_finish()` gộp hai quyết định. Giả sử còn 5 s, một tác vụ mới nhỏ nhất cần 6 s, còn một tác vụ đã trả lời đang đợi đọc, kiểm cần 1 s, đóng chương trình cần 2 s. Vòng lặp có thể thoát trước khi đọc kết quả. Nếu chính sách STOP chỉ biểu thị không cấp việc mới, không được mặc định hủy mọi kết quả đã tới. Đây là rủi ro mất điểm, chưa phải bằng chứng từng xảy ra ở P1.

Tách các pha nhận việc, ngừng cấp mới nhưng tiếp tục thu kết quả còn đáng kiểm, đóng nhận kết quả rồi ghi và thoát. Dùng hạn tuyệt đối cho từng pha, dành trước chi phí thu hồi worker và ghi bản tốt nhất. Chỉ nhận thay thế nếu cả **kích thước bản mới** còn đủ ngân sách lưu và ghi. Hàng đợi có giới hạn byte và số sự kiện. Chặn thông điệp lỗi, tràn RAM, ghi dở, kiểm treo, tiến trình con còn cháu, stdout bị giữ mở. Không trả token CPU/RAM ngay khi báo timeout nếu worker chưa thực sự kết thúc. Đừng để chờ thu hồi vô hạn hoặc kiểm đồng bộ không thể ngắt làm kẹt tiến trình sở hữu kết quả.

**BLOCKER cho tuyên bố sẵn sàng thi.** Chưa có số đo chuẩn từ khởi chạy đến thoát, kể cả parser, tạo tiến trình, chuyển đổi, xác minh, xuất, flush, thu hồi và chi phí nhập mô hình. Hạn mềm 120 s ở thư viện không bảo đảm lệnh thi xong trong 120 s. Quản lý tổng luồng thực của backend, Rayon, BLAS, verifier và cha, bộ nhớ sống đồng thời, cache, bản cũ và bản mới. Một worker cấu hình không là chứng nhận một lõi thực. Không ràng buộc bộ nhớ theo 40 mảnh toàn tấm. Bản rỗng chỉ có ích nếu cha kịp phát đúng giao thức. Không dùng p99 của vài lượt làm bảo đảm.

**Bản đã xác thực.** Chỉ cha được thay con trỏ tới gói bất biến gồm byte, số bộ, dấu vết input, phiên bản checker/chính sách, dung lượng và kết quả kiểm. Đọc lại $b$ tại thời điểm commit sau khi xác minh, không chỉ lúc xếp hàng. Ví dụ worker A đang kiểm 6, B chốt 7 trước, A không được ghi đè 7. Snapshot nguyên vẹn cũ có thể đánh giá từ đầu nếu cùng bài. Delta chỉ áp với cha chính xác. Không tái dùng min-cut hay tập cản sau thay đổi. Cho phép nghiệm cùng $b$ có cấu trúc khác vào kho làm việc. Đừng loại trường hợp 017 chỉ vì cửa sổ đang cho 11 trong khi đã có 12.

### 7.2. Chính sách nào đáng dùng?

| Cấp | Đánh giá | Thử nghiệm cần thiết |
|---|---|---|
| E0 | Giữ một động cơ cố định và lịch chia giờ tĩnh. Cả hai là đối chứng | Chọn cấu hình trên tập phát triển, không lấy cấu hình tốt nhất từng test sau khi biết kết quả |
| E1 | Ưu tiên quy tắc rẻ. Tách xây từ $b$ và cứu đích $k$. Không tạo flow chỉ để điền đặc trưng khi chưa cần | Có và không phân tuyến theo loại trạng thái, tính cả phí đọc đặc trưng. Khi chưa có nghiệm, giới hạn số lần lặp của lựa chọn thất bại để tránh bỏ đói phương án khác |
| E2 | Chỉ thử trong nghiên cứu. Công thức UCB trên phần thưởng thay đổi theo trạng thái và thời lượng không có bảo đảm như bandit dừng | Chuẩn hóa đơn vị, ngân sách khám phá, so với quy tắc và lịch tĩnh. Phân biệt thông tin chưa đo với thiếu hụt bằng 0 |
| E3 | Tạm tắt cho sản phẩm. Mô hình thời gian đến tăng bộ có mục tiêu hợp lý nhưng P0/P1 không có tập quyết định phù hợp | Cần nhiều họ, trạng thái tương đương, hành động có xác suất chọn dương, nhãn thời lượng, hiệu chỉnh độc lập và đánh giá cuối có tính thời gian nạp |
| E4 | Hiện chồng nghĩa với E2 cập nhật trong phiên. Giữ như cờ bật/tắt cập nhật trên cùng chính sách gốc | So tham số cố định và cập nhật từ cùng điểm đầu. Reset mỗi JSON, không dùng kinh nghiệm xuyên test khi chưa được phép |

Với nguy cơ rời rạc $h_j$, xác suất sống $S_j=\prod_{\ell\le j}(1-h_\ell)$, quan sát tăng bộ lần đầu trong khoảng $j$ có likelihood $S_{j-1}h_j$. Nếu theo hết khoảng $j$ không tăng thì đóng góp $S_j$ cho mô hình thời gian bị kiểm duyệt. Dừng giữa khoảng chỉ dùng các khoảng trọn hoặc mô hình hóa phần thời gian đã quan sát. Với nhãn nhị phân “có tăng trước $\tau$”, theo hết $\tau$ không tăng là 0 thật. Chưa chạy không có nhãn. Hết giờ tiến trình con, bị dừng vì đối thủ đã thắng, lỗi dữ liệu, và kết thúc bình thường không tạo nghiệm là các sự kiện khác nhau. Hết giờ cả chương trình chịu phạt điểm, không phải một quan sát vô hại bị kiểm duyệt.

**Phản ví dụ cho điểm thưởng ngắn hạn.** Trong 10 đơn vị thời gian, thao tác A dùng 1 và tăng 1 bộ nhưng làm mất cơ hội còn lại, B dùng 4 chưa tăng và tạo bố trí cho C dùng 6 tăng 2. Chọn theo $\Delta WA/t$ tức thì sẽ thiên A. Khi so sánh chuyển trạng thái, đo thêm giá trị sau cùng một chính sách tiếp nối trong ngân sách còn lại. Với nhiều worker, ghi riêng cải thiện so với lúc bắt đầu và phần tăng thực khi được cha chấp nhận. Không ghi công hai lần cho cùng một bộ.

Đối chứng chính sách cần lấy mẫu ngẫu nhiên có kiểm soát ở các snapshot mà nhiều hành động cùng khả dụng. Ghi cả mask, xác suất chọn, nguồn raw, chi phí chuẩn bị, dấu thời gian và lý do ngắt. Không thể suy tác động của hành động luôn có xác suất chọn 0 chỉ qua hiệu chỉnh trọng số. Nếu không thể phục hồi trạng thái nội bộ của động cơ, gọi là khởi động lại từ bố trí và tính chi phí đó. Chia theo họ trước khi tách snapshot. Kiểm hiệu chỉnh bằng Brier/log loss riêng với kết quả WA của cả chương trình. 12 file đã dùng không phải tập xác nhận.

## 8. Kiến trúc thay thế và thứ tự kiểm chứng

**Tôi dùng X5 như tập giao diện thử nghiệm.** Tôi sẽ không buộc các động cơ phải đi qua cùng một biểu diễn graph hoặc cùng một lịch xử lý. Với một đầu vào, phần luôn hoạt động gồm đọc hình gốc, kiểm định độc lập, quản lý đích, giữ bản an toàn và quản lý hạn. Một động cơ đủ năng lực có quyền giải thẳng tới đầu ra. Phần mở rộng đầu tiên là xử lý thống nhất các đề xuất đã bỏ lỡ đích, không cưỡng ép một API bên ngoài phải hỗ trợ khóa mảnh.

| Hợp đồng R0.4 và cơ chế R0.5 | Nơi cần có | Quyết định |
|---|---|---|
| M00, M01, M02, M09, M10, M12 · A1, U1, F2 | Mọi cấu hình | Giữ trách nhiệm, có thể cùng tiến trình. Cận chứng nhận là tùy chọn. Kho làm việc tối thiểu có thể chỉ giữ bản gần nhất |
| M03, M04, D0, D1, M05 · A2–A4, B1–B3, F1 | Xây, sửa, tăng tốc | Tách sinh tư thế khỏi xác thực. D0 có thể chạy không cần mẫu hay ô góc. Không yêu cầu động cơ ngoài dựng chỉ mục lần hai |
| D2, D3, D6 | Tìm kiếm toàn tấm hoặc tinh chỉnh | Chọn theo năng lực thực. D6 có thể là đối thủ toàn cục hoặc gọi trong vùng |
| M06, M07, M08, D4, D5 · C1–C3 | Chẩn đoán, chuyển trạng thái, giải hữu hạn | D4 có thể chỉ truy vấn danh sách vật cản. Không buộc phải dựng phân hoạch hay max-flow. D5 có thể tự chạy trên tập tư thế riêng |
| M11, M13 · E1–E3, X5 | Chọn hành động và ghi dữ liệu | E0 đủ để có đối chứng. Phân biệt cờ cập nhật E4. Giới hạn chi phí ghi nhận và không ghi dữ liệu chấm vào bộ nhớ dài hạn |
| M14, M15 | Kiểm chứng và sản phẩm | Tách khỏi lệnh chấm. Giao diện chỉ gắn nhãn xác thực cho đúng bản đã kiểm |

Đã phân vai đủ 23 mục registry và 22 cơ chế. Không cần 23 dịch vụ hoặc 22 bước bắt buộc. Chín giả thuyết H1–H9 được kiểm theo chức năng bên dưới. Khuyến nghị này dựa vào chi phí trên đường chạy và khả năng quy công, không dựa vào phỏng đoán tốc độ viết mã của đội.

### 8.1. Ba cấu hình cạnh tranh có thể thay nhau

1. **Một động cơ chính.** D2 trực tiếp hoặc D3 dải, dùng chung chọn đích và kiểm. D0 chỉ tạo bản an toàn nếu chi phí được bù. Nếu BTC không cho bộ giải hoàn chỉnh, dùng D0 + D6 tự xây trên nhân hình học được phép. Đây là đối thủ mặc định cần đánh bại.
2. **Tìm toàn tấm rồi sửa có chọn lọc.** Nhận bản đủ, bản bị thừa chiều dài hoặc bản có ít lỗi. Trước tiên dịch, cắt, kiểm và chia nhãn lại. Với bản còn thiếu, so chèn lại, dời một mảnh, chọn đồng thời bỏ–thêm và dịch nhóm bằng LP. Lưu cả những bản có số bộ thấp hơn nhưng thiếu ít mảnh của đích lớn hơn. Phần không có trong lịch sử là kiểm đối chiếu dời đúng một vật cản và mô hình đồng thời trong cùng ngân sách.
3. **Nhiều nguồn nghiệm không phụ thuộc nhau.** D1 theo mẫu, D2 hoặc D3 và D6 cạnh tranh theo lịch tĩnh rồi mới so việc chia sẻ. Không cộng các kết quả tốt nhất của những lần chạy trọn 120 giây riêng như thể một chương trình làm được. Chỉ chia sẻ khi kiểm chứng được lợi ích so với mất thời gian mỗi nhánh. Không có lý do mặc định dùng nhiều tác tử.

**Những đối chứng đáng bổ sung.** Ngoài đối chứng nhóm đã biết, thử lọc hỗ trợ bằng chu trình dư [B5], chọn đồng thời giữ–bỏ từ R0.3 C2 và thước đo thay đổi ròng ở §3. Với ít góc lặp nhiều, có thể dùng tương quan chéo hai chiều [B9] để chấm vị trí trên lưới, sau đó kiểm vector và tinh chỉnh góc. Đối chiếu cùng chi phí với scanline, tiếp xúc và lấy mẫu. Không dùng điểm ảnh làm bằng chứng. GeoNest [B6] là tiền lệ gần cho sinh vùng dựa trên thất bại. Bảng 4 cho mức tăng 0,66 điểm phần trăm ngay khi chọn ngẫu nhiên trên vùng có chẩn đoán, 0,73 với điểm cố định và 0,87 với GNN so với đối chứng tác giả, ngân sách 350+300 s và thùng tròn. Đây là lý do giữ nhánh hình học riêng. Không lấy các số đó dự báo bài thi 120 s.

### 8.2. Thứ tự trên PC khi chuyển sang giai đoạn triển khai

| Giai đoạn | Việc cần chốt và đối chứng | Tiêu chí chuyển quyết định |
|---|---|---|
| W0–W2 và W8 trước, khảo sát W4 song song | Chốt quy tắc BTC, khả năng cài ngoại tuyến, bộ kiểm byte và độ sai lệch với checker. Kiểm I1–I10, T01–T14 cùng các phản ví dụ mới. Đo ngoài tiến trình, giới hạn RAM/luồng, treo, hỏng, ghi chậm, hai worker trả ngược thứ tự | Chỉ gọi sẵn sàng thi khi đường xuất, phép đổi khung và hạn đã kiểm đúng môi trường. Vẫn tiếp tục khám phá nếu chưa có checker chính thức, ghi rõ mức bằng chứng |
| G1 · H1, H2, H7, H9 | D0 nhiều lượt, D1 tự xây và native periodic, D2 tree/local, D3 bản cũ và bù đúng, D6 độc lập nếu đủ điều kiện. Đo cả chi phí cận, chỉ mục và cache | Chọn đối chứng mạnh nhất đủ tư cách trên nhóm phát triển. Không mặc định threshold tự đặt hay tối ưu kiến trúc theo 017 |
| G2 · H3–H5 | Phân tầng xây thêm bộ và cứu đích. Cùng $F,k,P$ so đếm, số clique theo từng loại, flow, lọc SCC, MRV và D5. Cùng vùng và tập ứng viên so dời 0/1/nhiều, nhận đơn/đôi, chọn đồng thời, D6. Thử thêm thời gian cho chính động cơ chính | Báo tỷ lệ có tình huống, tỷ lệ tạo được ứng viên, phần loại đúng, thời gian tiết kiệm và số bộ tăng sau kiểm. Kiểm oracle vét cạn trên tập nhỏ để loại lỗi logic, không dùng làm bằng chứng hiệu năng |
| G2–G3 · H6, H8 | Bật/tắt chia sẻ trên cùng lịch rồi bật/tắt quy tắc trên cùng cơ chế chia sẻ. Thử ma trận 2×2 graph trong xây và sửa. Cố định tổng thời gian, lõi, RAM, ghi cả phí đặc trưng. Sau khi có dữ liệu mới thử E2/E3/E4 | Nếu X5 không thắng, chọn cấu hình độc lập. Nếu chỉ có nhánh sửa thắng, giữ nó mà không gán công cho học hoặc flow |
| G3–G4 | Nhóm hình chưa dùng, tập đĩa và lõm tổng hợp báo riêng, nhiều hạt xác định trước, thứ tự chạy cân bằng, hệ tệp mới mỗi lần, kiểm offline và áp lực tài nguyên. Ghi toàn bộ thất bại | Tổng WA có phạt là chính theo diễn giải hiện tại. Báo chênh ghép cặp, trung vị, p95, cực đại, khoảng bất định theo họ, số lỗi, số lần hết giờ và thời gian hòa. Không tuyên bố hơn nếu dấu chênh mong manh |

Dùng hai loại thử nghiệm riêng. Thí nghiệm cô lập giữ chung snapshot và tập ứng viên để đánh giá quyết định. Thí nghiệm toàn hệ tính lại mọi chi phí kể cả sinh tập đó. Nếu cơ chế đổi miền tìm kiếm thì phải đánh giá ở cả hai. Khi có đối chứng hiệu quả hơn, thử dùng làm lõi hoặc thay đúng phần yếu. Mở lại hướng tạm gác khi có nhóm lỗi mới, dữ liệu hay điều kiện triển khai mới. Không coi chưa được chạy là thất bại.

### 8.3. Đăng ký, giá trị sản phẩm và quyền dùng

Vẫn chuẩn bị S1 song song theo tình trạng chưa đăng ký trong A. Lịch A ghi hạn dự kiến **23:59 ngày 20/12/2026 giờ Việt Nam**. Vòng loại đánh giá ý tưởng và yêu cầu chung kết kế thừa, phát triển thêm. Chỉ ghi P0/P1 là pilot cục bộ trên 12 file huấn luyện, có kiểm tra hậu kỳ và hạn chế. Không ghi R0.5 đã chạy, đã huấn luyện AI, có tốc độ 120 s, hoặc thắng checker. Có thể trình bày một ví dụ dời vật cản cho người dùng hiểu, phân biệt minh họa lịch sử với demo chạy thật trên dữ liệu mới.

Cần BTC giải thích việc dùng solver toàn phần, mã nhóm có trước, nguồn mở, trọng số và mốc tạo kho mới theo Điều 9, 10, 22 và 32. MIT ở spyrrow, Sparrow và PackingSolver, MPL-2.0 ở jagua-rs là thông tin nguồn, chưa đủ để xác nhận quyền nộp hệ kết hợp. Rà cả phụ thuộc, solver thương mại, mã sửa, ghi công, nghĩa vụ phân phối và dữ liệu. Không đưa file đáp án pilot vào chương trình. Tách dữ liệu nghiên cứu khỏi gói nộp. Không dùng nhận diện test hay mạng khi chạy. Khai báo trung thực công cụ hỗ trợ AI và phần tự làm trong 24+ giờ.

Xác nhận thêm bản thể lệ mới nhất, cách tính cả test khi một bộ lỗi, định dạng vào/ra và checker, 120 s tính theo đồng hồ nào, quyền dùng tiến trình con, phần cứng, cách phá hòa, tổng hợp WA và vị trí của bảng kỹ thuật trong thang 100. Điều 15 phân bổ 20/25/20/15/10/10 cho sáng tạo, kỹ thuật và AI, khả thi, sản phẩm, thuyết trình, trách nhiệm và tuân thủ. Không giả định cứ thêm AI là thêm điểm. Mô tả đúng tác dụng đối với người làm sơ đồ, số bộ, phần dư, khe, thời gian và khả năng kiểm tra. Những yêu cầu công nghiệp khác chưa nằm trong đề.

## 9. Nguồn bên ngoài đã đối chiếu

Báo cáo A chứa bảng nguồn nền và định vị đoạn trong đề. Trong B, nguồn nội bộ quan trọng được dẫn ngay trong từng mục và ở CSV. Các mục dưới ghi mức truy cập độc lập, không lấy sổ nguồn R0.3 làm chứng cứ đã đọc toàn văn mọi bài.

| Mã | Nguồn và phần xem | Phạm vi |
|---|---|---|
| B1 | [Kho huấn luyện BTC](https://github.com/miqua2308/ITHackathon/tree/main/train), README và 12 đường dẫn trong `historical/P0/data_manifest.json` | Đối chiếu SHA và JSON, không đọc kho dự án của đội |
| B2 | [PackingSolver irregular](https://fontanf.github.io/packingsolver/irregular.html), [tree](https://fontanf.github.io/packingsolver/internals/irregular/tree_search.html), [periodic](https://fontanf.github.io/packingsolver/internals/irregular/tree_search_periodic_packing.html), [direct trigonometry](https://fontanf.github.io/packingsolver/internals/irregular/local_search_direct_trigonometry.html), [global NLP](https://fontanf.github.io/packingsolver/internals/irregular/global_nonlinear_programming.html), [separator.cpp](https://github.com/fontanf/packingsolver/blob/master/src/irregular/direct_trigonometry/separator.cpp) | Phạm vi góc, khai báo, thuật toán, đọc mã lập hướng. Không xác nhận bản cài trên PC |
| B3 | [spyrrow v0.10.0 Cargo](https://github.com/PaulDL-RS/spyrrow/blob/v0.10.0/Cargo.toml), [lib.rs](https://github.com/PaulDL-RS/spyrrow/blob/v0.10.0/src/lib.rs), [API](https://spyrrow.readthedocs.io/en/latest/api.html), [Cargo của Sparrow theo revision](https://github.com/JeroenGar/sparrow/blob/b8ef03312b7a195895f6c5332c6674dd78420ede/Cargo.toml) | `to_ext_rotation`, `to_ext_instance`, `solve`, worker, warm start và phụ thuộc. Không có hash wheel lịch sử |
| B4 | [jagua-rs v2.0.0 importer](https://github.com/JeroenGar/jagua-rs/blob/v2.0.0/jagua-rs/src/io/import.rs), [Strip](https://github.com/JeroenGar/jagua-rs/blob/v2.0.0/jagua-rs/src/probs/spp/entities/strip.rs), [nguồn và giấy phép](https://github.com/JeroenGar/jagua-rs) | Đọc offset, Inflate và Deflate. Phép bù là hệ quả hình học lý tưởng cần thử |
| B5 | Régin, [Generalized Arc Consistency for Global Cardinality Constraint](https://aaai.org/Papers/AAAI/1996/AAAI96-031.pdf), AAAI 1996 | Bản PDF trích xuất có lỗi OCR, đọc phần flow và thành phần liên thông mạnh. Chứng minh cho mạng cụ thể được trình bày tại §5.2, khác bài all-different 1994 trong S33 |
| B6 | Du và cộng sự, [GeoNest](https://arxiv.org/abs/2609.38863) | Bản văn arXiv, cách sinh hành động, phần ablation, Tables 3–5. Khác thùng, mục tiêu và thời lượng |
| B7 | Chambolle, Lussardi, Villa, [Anisotropic Tubular Neighborhoods of Sets](https://cvgmt.sns.it/media/doc/paper/4397/CLV2020-final.pdf) | Phần công thức coarea và miền nở. Lập luận cận riêng cho đa giác ở §4 |
| B8 | [Run2Survive](https://arxiv.org/abs/2007.02816) | Lần đối chiếu này đọc tóm tắt về dữ liệu kiểm duyệt. Công thức của thiết kế được kiểm bằng quy tắc xác suất có điều kiện |
| B9 | [Optimizing 2D irregular packing via image processing and computational intelligence](https://pmc.ncbi.nlm.nih.gov/articles/PMC11986043/) | Đọc mô tả tương quan chéo chuẩn hóa và đặt mẫu. Chỉ là đề xuất sinh tư thế để đối chứng |

**Kết luận đóng B.** Có đủ căn cứ để chuyển sang thiết kế kiểm chứng trên PC khi được phép. Chưa có căn cứ chốt động cơ chiến thắng, bật sẵn graph/flow hoặc AI, hay công nhận hệ thống đáp ứng môi trường thi. Phần tôi muốn giữ nhất là khả năng thu hồi một phương án gần đạt đích và chứng minh chính xác điều gì đã thay đổi. Bất kỳ cơ chế nào làm được việc đó tốt hơn trong cùng ngân sách đều có thể thay lựa chọn hiện tại.

