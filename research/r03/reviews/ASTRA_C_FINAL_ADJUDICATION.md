# ASTRA C · Phán quyết sau đối chiếu độc lập

**17/12/2026 · IT Hackathon 2026 · Gửi Tri và Sol · Quyết định thiết kế trước khi chuyển sang PC**

## 1. Chốt phương án

**Tôi chọn một bộ giải chính, một đường dự phòng tự đứng được và một phép thử sửa nông có thể tắt hẳn.** Chọn bộ giải chính trên máy đích bằng tổng diện tích thừa (WA) sau kiểm tra, dưới cùng hạn toàn chương trình. Thử PackingSolver khả thi trên tấm trước nếu được phép và dựng được bản phù hợp. Đối thủ bắt buộc là Sparrow giải dải với đúng số bản sao và một bộ dựng xếp xen nhiều bộ bằng tiếp xúc. Nếu một trong hai đối thủ thắng thì dùng nó. Không trả chi phí tích hợp cả hai thư viện vào bản thi chỉ để giữ đủ thành phần R0.2.

| Mặt quyết định | Kết luận hiện tại | Bằng chứng còn thiếu |
|---|---|---|
| Điểm thuật toán | Phần đáng tin nhất của pilot là tăng từ 193 lên 208 bộ khi thêm tìm kiếm toàn cục vào P0. Ưu tiên bảo vệ mức nền này trước khi tìm bộ thứ 209. | So công bằng với dựng hình thật, tấm cố định, dải tiếp tục và khởi động mới ở 120 giây. |
| Hợp lệ và sẵn sàng nộp | **Chưa sẵn sàng.** Có kết quả cục bộ, còn thiếu xác nhận checker, môi trường, quyền dùng và thử ngắt toàn luồng. | Hợp đồng BTC, bản chạy offline có dự phòng, kiểm byte xuất, dấu vết thành phần tự làm. |
| Chất lượng nghiên cứu | Đủ làm phân tích cơ chế một trường hợp và thiết kế thí nghiệm. Chưa nhận quan hệ nhân quả hay khả năng tổng quát. | Họ dữ liệu mới, cùng trạng thái xuất phát, cùng chi phí và đối chứng được phép mạnh nhất. |
| Tính mới | Chưa xác lập. Câu hỏi đáng đầu tư là **khi nào đáng lấy thời gian của bộ giải chính để cứu một phương án gần đủ, sau khi tính cả việc trả lại mảnh bị dời?** | Tách giá trị của chọn trạng thái, chọn mảnh, sinh tư thế, chọn đồng thời và điều phối. |

Ba phát hiện ảnh hưởng ngay đến quyết định là có một mảnh cũ thực sự đổi chỗ trong cả hai nghiệm 017, chỉ **2 trong 30** dải thất bại ở mục tiêu kế tiếp đi vào sửa, và mã PackingSolver có đường riêng cho đĩa nhưng nhánh lượng giác dùng góc rời rạc. Cả ba đều làm giảm lý do xây đồ thị lớn từ đầu. Chi tiết và giới hạn ở §3–5.

## 2. Hồ sơ độc lập và phạm vi

1. A được viết từ ZIP A và nguồn ngoài trước khi xem thiết kế hay log dự án. Có định hướng ban đầu từ danh mục A. A không phải khảo sát mù với đề bài.
2. B được chốt sau khi đọc thiết kế chọn lọc R0.1/R0.2 và bằng chứng thô B, trước khi xem C. B đã biết các giả thuyết của Sol qua thiết kế. Sự đồng ý của B với C không phải hai lần xác nhận độc lập.
3. Trước khi mở C, đối chiếu SHA-256 của hai báo cáo đã lưu. Sau đó kiểm đủ 31 mục trong manifest C, tính lại 19 mã Git blob của snapshot khớp bảng đi kèm. Bảy tài liệu thiết kế có trong B trùng byte với C. Đọc biên bản, lập trường tám điểm, yêu cầu đối chiếu, báo cáo P0/P1 và hai hình, đối chiếu các phần liên quan của 19 tài liệu, trọng tâm là R0.2/01–06. Hai bản `DESIGN_P1.md` và `SOURCE_AUDIT_P0.md` trùng nội dung. Lịch sử là bản tổng hợp, ảnh 017 là minh họa được chọn. Không mở nhánh dự án.
4. Mọi số mới trong C là **kiểm toán hậu nghiệm (post-hoc audit)** trên bản ghi JSON/CSV đã lưu. Chỉ so tọa độ, số lượng, cực trị và ghép log. Không nhập hay chạy mã dự án, dựng lại cửa sổ bằng solver, chạy checker, chạy benchmark, huấn luyện, sửa GitHub hoặc nộp bài. Mã băm xác nhận tính toàn vẹn của bản giao, không chứng minh binary đã tạo log. Bản A/B giữ nguyên, mọi đính chính ở đây.

Quy ước nguồn trong bài và [danh mục tra cứu](ASTRA_SOURCE_REGISTRY.md) dùng T cho BTC, H cho lịch sử dự án, S cho mã/tài liệu kỹ thuật, P cho công trình. Đường dẫn ngắn `P1/` nằm dưới `historical/` trong B. Tên 017 tương ứng `set_000017`. “Đã kiểm cục bộ” chỉ mô tả kết quả ghi trong log của đội.

## 3. Điểm thi, tính khả thi và giới hạn toán học

### 3.1. Tối đa số bộ ở từng test

Với diện tích gốc $a_i$, lượng mỗi bộ $q_i>0$, đặt $A=\sum_iq_i a_i$, $Q=\sum_iq_i$. Từ **một tập mảnh cùng tồn tại hợp lệ** có $c_i$ bản loại $i$, lấy được $b=\min_i\lfloor c_i/q_i\rfloor$ bộ. Đây vừa là cận trên do loại thiếu nhất, vừa đạt được bằng cách giữ $bq_i$ bản mỗi loại và chia thành b nhóm. Bỏ mảnh bảo toàn khoảng cách. Điều này dựa vào luật không buộc thành viên của một bộ nằm gần nhau. Phải gán lại nhãn trước khi xuất. Với tập chồng lấn, phép đếm chỉ là thông tin nội bộ. [T1, H2, H4]

$$
WA_t=9\,000\,000-b_t A_t,\qquad
G=\sum_t(WA_{\mathrm{đối\ chứng},t}-WA_{\mathrm{mới},t}).
$$

$G>0$ có lợi cho phương án mới. Xếp hạng kỹ thuật dùng tổng WA và xét thời gian nếu chênh tổng dưới 0,01 mm² theo đề. Tạm tính mất cả 9.000.000 mm² cho test lỗi hoặc quá 120 giây. Cần làm rõ đoạn trừ riêng bộ vi phạm. Không loại test lỗi khỏi mẫu. Quyết định bỏ một nhánh có lỗi khi phát hành độc lập với cách ghi phạt vào bảng điểm. [T1, H2]

**Đúng và đủ cho mục tiêu k.** Cần đúng $kq_i$ bản từng loại trên một tấm. Khả thi đơn điệu theo k do phép xóa. Dải cùng chiều cao, luật và nhu cầu có chiều dài tối thiểu không quá L là một phát biểu tương đương. Thất bại có hạn giờ chỉ tạo trạng thái chưa biết. Với knapsack có trần $kq_i$ và mọi lợi ích dương, đạt tổng lợi ích của tất cả bản sao tương đương lấy đủ. Dưới ngưỡng đó, thứ tự lợi ích có thể sai hẳn. Chẳng hạn $q=(1,1)$, $k=2$, hai mảnh lớn loại A có thể lời hơn A+B nhưng cho 0 bộ.

**Giới hạn của chính câu hỏi nghiên cứu R0.2.** Khi hai phương án cùng đòi đúng $kq_i$, lợi ích cuối của mọi nghiệm đạt đích bằng nhau. Với trạng thái đủ số nhưng còn va chạm, mọi $d_i=(kq_i-c_i)_+$ đều bằng 0. So “có quota” với “không quota” ở bước này không nhận dạng được hiệu ứng. Phải thay duy nhất quyết định trên trạng thái thiếu, hoặc tính thiếu hụt sau một tập giải phóng cụ thể. Chính sách thêm trọn bộ trực tiếp vẫn là đối chứng để thử xem vòng k có đáng chi phí.

### 3.2. Cận dùng để dừng

Giữ cận diện tích lý tưởng $U_0=\lfloor LW/A\rfloor$. R0.1 đã có ý tưởng nới hình. A §3.1 có thêm cận dưới rẻ cho diện tích nới của mỗi miền liên thông, dùng **diện tích thật** và **chu vi bao lồi** $p_i$. Với $r=g/2$,

$$
b\le \left\lfloor\frac{LW+2r(L+W)+\pi r^2}
{\sum_i q_i(a_i+r p_i+\pi r^2)}\right\rfloor.
$$

Các miền nới không đè phần trong và đều ở trong tấm nới. Khi cộng một đoạn, độ tăng diện tích của miền liên thông ít nhất bằng độ tăng của bao lồi qua phép tích phân lát cắt. Lặp với các đoạn sinh đa giác đều nội tiếp đĩa cho cận trên. Không dùng chu vi răng cưa hoặc diện tích bao lồi thay thế tùy tiện. Với checker cho phép sai số $\varepsilon$, thay L,W bằng $L+2\varepsilon,W+2\varepsilon$ ở cả hai cận và dùng $r=(g-\varepsilon)/2$. Chỉ dừng cứng khi đã kiểm làm tròn hướng ra ngoài và ngữ nghĩa checker. Nếu chưa, dùng làm gợi ý. Ví dụ hình vuông cạnh 1500 cho cận diện tích 4 nhưng cận khe 3. Chưa có số đo tần suất tiết kiệm thời gian. [A §3.1, H3, T1]

### 3.3. Vòng thi và trách nhiệm của đội

Sol ghi không tải được thể lệ. Đây là giới hạn truy cập tại thời điểm đó. A đã đọc trực tiếp các điều liên quan qua bản xem. Theo [T2] Điều 7–12, 15–16, 22, lịch **dự kiến** đóng đăng ký 23:59 ngày 20/12/2026 giờ Việt Nam, sơ loại 21/12, thông báo 22/12. Vòng loại có đề cương và sơ tuyển tối đa 10 đội. Chung kết yêu cầu kế thừa, phát triển thêm, kho mới sau công bố đề, cấp quyền đọc, commit thường xuyên và quy định làm bài trong 24+ giờ. Mã đội viết trước phải được công khai trước khai mạc và khai báo đầy đủ, phần đó không được tính điểm sáng tạo và kỹ thuật. Phải làm rõ cách áp dụng các điều này cùng nhau.

Thang BGK gồm sáng tạo 20, kỹ thuật và AI 25, khả thi và giá trị 20, sản phẩm và demo 15, thuyết trình và phản biện 10, AI có trách nhiệm và tuân thủ 10. Thể lệ có quy tắc hòa riêng. Chưa thấy phép quy đổi WA sang thang này. **Không hứa thắng giải theo WA, không suy ra bắt buộc huấn luyện AI.** Ưu tiên ngay đề cương, bảng phân chia phần kế thừa và phần đội sẽ làm mới, cách đo, kế hoạch demo và kê khai công cụ AI gồm cả trợ giúp phân tích nếu dùng. Quyền dùng thư viện công khai đúng giấy phép chưa giải quyết trọn câu hỏi nhúng nguyên bộ tối ưu. Không tự công khai mã hay dữ liệu.

## 4. Kiểm chứng các phát biểu về pilot

### 4.1. Cái gì thực sự được đo?

| Phát biểu | Bằng chứng đối chiếu | Phán quyết |
|---|---|---|
| P0 greedy → portfolio | 184 → 193 bộ, 39,651071 → 35,920145 m², 8 thắng và 4 hòa. 24 dòng có `narrow_checks=0`. [H4] | Đúng trên mẫu. Lọc hộp có thể đủ cho mọi cặp. Không suy hiệu quả riêng của thứ tự, góc hay kiểm hẹp. |
| B1 mạnh hơn P0 | 208 bộ, 30,369737 m², 9 thắng và 3 hòa, thêm thời gian. 001/017/399 giữ 44 bộ của P0. [H5] | Đúng mô tả. Cột `sparrow_only_best` có tổng 164 trên lịch gọi phụ thuộc P0. Gọi đây là Sparrow chạy độc lập sẽ sai. |
| 2 giây mỗi lượt, 1 worker | 45 lượt 2 giây, hai lượt 1 giây, 645 chỉ có 3 lượt. Tổng khai báo trong 92 giây, tổng đồng hồ B1 118,941 giây trên 12 ca, chưa tính dựng P0. [H5, S1–S3] | README mô tả danh nghĩa. Một worker của separator chưa khóa mọi luồng của tiến trình. |
| Harvest tăng số bộ | 12 tệp trùng từng byte với B1. [H6] | Bác bỏ tăng trực tiếp trên mẫu. Đúng là nó cung cấp trạng thái cho 017. |
| G và E đều 209 | G = harvest + sửa đạt 29,851061 m², E = thêm lượt Sparrow đạt 30,089326 m². G thắng/hòa/thua 1/10/1. [H5–H7] | Đúng. G giảm khoảng 16,90% WA so portfolio, 1,71% so B1, 0,79% so E trên mẫu. Không có ước lượng nhân quả. |
| G hơn E nhờ đồ thị | Tại 017, G thêm 518.676,6127 mm² sử dụng trong khi E bị ngắt. Tại 002, E thêm 280.411,7675 mm². Bỏ 017, dấu đảo. [H6–H7] | Bác bỏ suy diễn. Lợi ròng 238.264,8452 mm², khoảng 0,221 điểm phần trăm sử dụng. Hai ca quyết định toàn bộ chênh lệch. |
| Tương đương 4 giây | G bắt đầu hạn sau lọc và xếp hạng, trung vị tăng thêm 4,258 giây. E chạy mới seed 559, 3 giây trong, timeout con 4 giây, trung vị 3,800. G lâu hơn 10/12 dù tổng 44,306 < 45,096 giây. [H6–H7] | Sai nếu coi đồng hạn. Năm timeout con giữ B1, không phải năm bài nộp mất trắng. Không bỏ chúng để chọn nhóm có lợi. |
| 18/18 và kiểm độc lập | `tests_p1.log` ghi 18 OK. `summarize.py:15–19` gọi lại chính `geometry.validate` cho B1, G và E cải thiện. [H4, H7] | Có kiểm cục bộ độc lập với bộ tìm kiếm. Không phải hai trình kiểm độc lập với nhau, chưa biết checker BTC. |
| 12 ca đại diện dữ liệu | 12 blob đầu vào khớp ở B. Bảng R0.1/04 cộng được 151 loại theo từng file, 100 dưới ngưỡng solidity, không có đĩa trong raw. [T4, H3–H5] | Chưa tính lại convex hull của từng đầu vào. Không suy tỷ lệ lõm, tròn hoặc kích thước test ẩn. Train và đề mô tả cận dưới 9 và 8 mảnh khác nhau. |
| Probe 017 seed 555, 3 giây, rộng khoảng 5997,49 | H1 và báo cáo P1 cùng kể lại. B có seed 555 **2 giây** rộng 6102,3643 và seed 559 **3 giây** timeout. Không tìm thấy bản ghi riêng của probe được kể. | **Chưa xác minh**, không mâu thuẫn vì khác thời lượng. Không tính là lần thành công hoặc thất bại thứ ba. Xin raw, cấu hình và kết quả kiểm nếu dùng cho lập luận. |

### 4.2. Đường đi thực tế của 47 dải

[Bảng kiểm toán 47 lượt](ASTRA_C_RAW_AUDIT.csv) ghép theo test và chỉ số tệp của `strong_results/.../attempts.json` với `aug_results/.../meta.json → attempts[].raw`. Gọi b ở đây là số bộ B1 **sau khi chạy xong**. Việc phân tầng là hậu nghiệm. Khi vận hành phải dùng b đã biết tại thời điểm ra quyết định.

| Nguồn | Dải | Dải đã vào fill | Lượt fill | Thời gian fill ghi nhận | Tăng bộ |
|---|---:|---:|---:|---:|---:|
| Đạt b | 9 | 9 | 19 | 36,2125 s | 0 |
| Không đạt b+1 | 30 | 2 | 3 | 4,5130 s | 1 |
| Đạt dưới b | 4 | 0 | 0 | 0 | 0 |
| Không đạt b hoặc b+2 | 2 + 2 | 0 | 0 | 0 | 0 |

Dải đầy đủ b chứa $bq_i$ bản. Lấy bất kỳ tập con nào cũng phải thêm ít nhất Q mảnh để đủ b+1. Dải b+1 bị cắt có thể thiếu ít hơn Q. Nhánh thứ nhất đã tiêu 88,9% **thời gian fill ghi nhận** và 588.666/743.632 tư thế. Không diễn giải con số này thành phần trăm thời gian toàn hệ thống có thể tiết kiệm. Hai trong ba lượt từ b+1 là hai cửa sổ cùng raw của 399. Không dùng 1/3 so 0/19 làm xác suất thắng.

**Phản biện cả B lẫn Sol.** Không thể quy tất cả 28 dải còn lại cho riêng bộ lọc. Từ `augment.py:25–53,173–211`, điều kiện $n\ge b-1$, giới hạn bốn cửa sổ, giãn cách 15 mm, kiểm bản cắt dư, giới hạn ba cửa sổ, thời gian và dừng sau thành công đều có thể làm mất cơ hội. Ví dụ b=12, một loại cần một bản/bộ chỉ còn 10, các loại khác đủ 13. Thiếu ba mảnh vẫn bị loại vì n=10. Cần đếm lý do loại ở từng bước trước khi kết luận sửa không có đất dụng võ.

**Dữ liệu mới so với B.** Tính $e_x=\max x-\min x-6000$ trên đỉnh đã lưu, không xoay hay xếp lại. Cả 34 dải `full_valid=false` có $e_x>0$, cả 13 dải đạt có $e_x\le0$. Không thể cứu nguyên 34 dải bằng một phép tịnh tiến chung. Kết quả này không kiểm khe và không loại khả năng một cách bù biên khác làm thay đổi quá trình tìm kiếm. Ở 399, $e_x=12,959$ mm nhỏ hơn 47,727 mm của 017, thiếu 4 mảnh với 33.349,745 mm² cũng ít hơn 5 mảnh với 34.945,067 mm² ở 017, nhưng 399 không tăng bộ. Cả ba đại lượng đều chưa đủ để quyết định có nên sửa.

### 4.3. Tái dựng dấu vết 017 từ dữ liệu đầu cuối

Nguồn là [H5–H7], `raw_02.json` seed 557, k=13, 377 mảnh, chiều dài solver 6049,871582 mm. Dịch hoành độ bằng $x'=x-o$, với $o=-3,2975273437500148$ lấy từ meta. Đối chiếu chính xác cặp (piece_id, dãy đỉnh theo thứ tự), bỏ set_id. Có 377 khóa phân biệt ở mỗi phía. Đây là so trùng bản ghi, không chạy lại thao tác hình học.

| Đối chiếu | Quan sát | Kết luận có giới hạn |
|---|---|---|
| Raw đã dịch với graph, single và joint | Mỗi đầu ra giữ 371 tư thế. Năm tư thế vượt mép phải thuộc `piece0` ×1, `piece2` ×3, `piece6` ×1. Vị trí thứ sáu mất đi là `piece9` nằm trong cửa sổ. | Có 372 mảnh ban đầu trong cửa sổ, **một vị trí cũ trong cửa sổ đã được thay** ở cả hai cách sửa. |
| Vết của `piece9` | Hộp cũ x≈3351,923–3370,332 và y≈1471,132–1499,347. Hộp mới single bắt đầu tại (0,002, 210,125), joint tại (28,529, 73,859). Cả hai có cùng một `piece2` mới ở dải trên x≈3173,072–3548,140. | Phù hợp với dời và chèn lại. Hộp bao giao nhau chưa chứng minh cặp đa giác nào chặn nhau. Không tuyên bố đây là vật cản duy nhất khả dĩ. |
| Ba cách sửa cùng cửa sổ, seed 555 | Direct còn thiếu 2 sau 18.381 tư thế. Single đạt 13 với 28.033 tư thế trong 0,539 s. Joint đạt 13 với 30.224 trong 0,593 s. Hai kết quả trùng 375/377 tư thế, khác vị trí `piece6` và `piece9`. | 100/100 cặp đã thử của joint tương thích sau lọc. Không có cặp nào bị loại bởi kiểm xung đột giữa hai ứng viên tại bước đó. Joint không cần thiết cho nghiệm 13 đã thấy. |

B đặt đúng câu hỏi về `repair_accepts` vì mã có thể sinh lại tư thế không vướng. Nay có thêm bằng chứng dịch chuyển thật từ đầu đến cuối. Tôi rút phần bất định đó riêng cho 017. Tuy nhiên “single-block” trong README dễ gây hiểu sai. `ablation.py:31–34` truyền tối đa **hai** vật cản cho cả single và joint. Single giới hạn số mảnh **nhận vào cùng lúc**. Áp hạn 2 giây nhưng direct dừng khi kẹt, không dùng hết 2 giây để lấy mẫu lại. Hơn nữa chỉ ca graph thắng được chẩn đoán. Không suy dời mảnh là điều kiện cần, hay single nhanh hơn nói chung.

## 5. Phán quyết về mã nguồn, hình học và tài liệu

| Luận điểm của Sol | Đối chiếu nguồn gốc | Phán quyết sau C |
|---|---|---|
| Sparrow giải dải, Jagua xử lý va chạm | Bài v4 §6.2–6.3, thuật toán 3–4 xác nhận suy giảm theo độ xuyên và hệ số dựa trên bao lồi nhân căn proxy. Jagua §5–8 mô tả chỉ mục, poles, piers và giản lược có hướng. [P1–P2] | Đúng về cơ chế. Va chạm giữa các tập con chứng minh đụng, không đụng giữa chúng chưa chứng minh an toàn. Hàm mất mát không chứng nhận khe. |
| Có thể tiếp tục Sparrow và giới hạn bằng tham số thời gian | [S1–S3] khởi tạo trước thời gian hai pha, wrapper yêu cầu đủ bản sao và dải hợp lệ theo cấu hình. Blob optimizer của revision ghim khác blob ghi trong khảo sát P0. | Giữ **khởi động ấm cùng k** nếu có pose gốc trong hệ thư viện. Đó là lần tối ưu mới từ nghiệm cũ, chưa xác nhận phục hồi được RNG, trọng số và quần thể. Không truyền thẳng b cho b+1 hay dùng đồng hồ trong làm watchdog. |
| Bù khe ở P1 cho phép sát tường | `strong.py:10–12,21,36–39`, [S2]. Với s=1,04, w=0,02, H′=1501, dịch −0,50. Mô hình nới mảnh và thu thùng mỗi bên s/2 cho miền y gốc xấp xỉ [0,54,1499,46]. | Chưa bù đủ. Trong 47 raw, khoảng hở dưới nhỏ nhất/trung vị là 0,539675/0,541299 mm, trên là 0,540105/0,547204. Phù hợp dự đoán B. Đây là hạn chế miền tìm kiếm, chưa biết thiệt bao nhiêu WA. |
| PackingSolver có thể làm đối chứng trực tiếp | Tài liệu và mã [S4–S6] có feasibility, hai khoảng cách, đĩa và chế độ xoay. `direct_trigonometry/separator.cpp:382–409,728–748` nhận diện đĩa, phân nhánh đĩa–đĩa và đĩa–đa giác. Header dòng 16–17 quy định góc rời rạc. | Nâng ưu tiên thử nghiệm. Không ghép thành lời hứa “mọi hình, mọi góc liên tục, mọi engine”. Đa giác có thể đã giản lược. Global NLP có giới hạn với cung và vật cố định. |
| Warm start và khóa mảnh của PackingSolver | `local_search.cpp:164–185,269–346` nhận và chuyển solution, gồm fixed item. `sequential_feasibility.cpp:595–599` truyền nghiệm trước. `optimize.cpp:514` truyền nullptr cho lệnh local search đang xét. [S5] | Có cơ sở ở tầng nội bộ. Cần thử đường tích hợp cho cửa sổ dở, nhận dạng pose và khóa thật. Không gắn nhãn baseline mặc định cho bản sửa API. |
| Mixed periodic và tự chọn đã có | [S4,S6] có motif L/U ôm lõi, framing, cache, ngưỡng chọn periodic. Mã mặc định đếm số bản tự do **trên 16**, so diện tích nhóm đó với 80% diện tích trống **hoặc** 80% diện tích vật, còn xét ngưỡng 64. | Đúng, có điều kiện. Bác bỏ diễn giải mọi tổ hợp đa loại đều được xét. So default và forced nếu hỗ trợ. Ghi thuật toán thực chạy vì thay k có thể đồng thời đổi thuật toán. |
| GeoNest đã giải joint giống thiết kế | Abstract [P4] xác nhận ghép target–pocket, pose giải thích, blocker, sửa vùng giới hạn và chính sách đồ thị trên thùng tròn. Nguồn chỉ mục gợi ý nhiều mảnh được nhận. | R0.2/02 có cảnh báo đúng. Câu khẳng định multi-admission ở memo §3 và R0.2/04 mạnh hơn mức kiểm trực tiếp. Chưa xác minh luật hợp vật cản, trả đủ, các bảng ablation hay chênh GNN. Hạ xuống **chưa xác nhận chi tiết**. |
| Smart Nesting, hybrid và PoT cung cấp tiền lệ cho ML | [P5–P7] xác nhận lần lượt nhóm bằng CVRP với môi trường thưởng mô phỏng, PPO chọn hướng có thử 45°, và mã PoT chọn delta góc rồi dùng NFP cho dịch. | Sol đúng về giới hạn chuyển giao. Số +0,11/+0,72 trong README PoT so hai cách định nghĩa hộp bao. Không dùng chúng để xác minh số so với Sparrow trong bản tóm lược. |
| Mẫu, bộ, sửa nhóm, đồ thị hay chọn thuật toán đủ tạo novelty | [P3,P8–P11] có ví dụ bộ giày, cụm tương đối cố định, thay vật cản, mẫu lặp, cutting stock và đối chứng thích nghi. [S4–S6] còn có đối thủ phần mềm trực tiếp. | Bác bỏ tính mới ở mức tên gọi. Nguồn giày trong A gần mục tiêu hơn nhiều nguồn knapsack của Sol. Các thiết lập vẫn khác luật và ngân sách thi. |

**Hai đính chính cho Astra.** A §6 viết lỗi chuyển đổi “đủ làm đảo thứ hạng”. Ví dụ khít tường chứng minh khả năng mất nghiệm, chưa chứng minh đã đảo thứ hạng pilot. B §5.2 nêu $H'=W+2(s-w)$, dịch $w-s$. Đây là công thức cho đệm w trong mô hình lý tưởng. Nếu w=0,02 thì chiều cao đúng 1500 vẫn bị loại. Phải có đường xét chạm tường riêng và xác minh phép đổi trên bản chạy. B §8 đặt ngưỡng 0,10 điểm phần trăm cho **độ phức tạp tăng thêm**. Tôi giữ nó làm tiêu chí kỹ thuật có thể chốt trước thí nghiệm, không dùng nó để bác sửa lỗi hay quy đổi điểm thi.

**Một đính chính về đối chứng.** Tôi đã đặt nặng so dải tiếp tục với sửa trong B. Trên một máy có PackingSolver hợp lệ, cả hai có thể cùng thua tấm cố định. Bằng chứng về đĩa và khởi tạo nội bộ khiến tôi đưa tấm cố định lên cổng đầu, đồng thời bỏ giả định rằng mọi bộ giải chính đều sinh ra dải vượt khổ. Nếu tấm cố định thắng, không chạy thêm dải chỉ để nuôi module sửa mà chưa tính phí.

## 6. Dissent log

Các mã P1/P2/P3 trong cột A là **phương án của A**, tách khỏi pilot lịch sử. Dòng ghi “chưa xét” không được tính là đồng thuận.

| Vấn đề | Astra A | Astra B | Sol R0.2 | Bằng chứng và giới hạn | Astra cuối | Điều phân định |
|---|---|---|---|---|---|---|
| Đích tối ưu | F(k), ưu tiên b+1 | Cho nhảy có lùi | Thường b+1 | Xóa bộ chứng minh đơn điệu, heuristic có thể thất bại ở k nhỏ | Đồng ý toán, chưa chọn lịch thắng | Cùng engine, so tăng trực tiếp, b+1 và nhảy |
| Chọn hệ thống | P1 chính, P2 xây trước | Dải tiếp tục đối đầu sửa | Pool global, motif, repair, controller | P1 lịch sử chưa đo tấm cố định | Một engine thắng trên dev, một fallback | So toàn luồng ba họ trước khi phối hợp |
| Solver tấm và đĩa | API hứa hẹn | Cần kiểm engine | B1P đối thủ gần nhất | [S5] có nhánh đĩa, góc rời rạc | Ưu tiên kiểm B1P, chưa gọi mạnh nhất | Cùng cấu hình đĩa, khe, xoay, xuất |
| Bù biên | Bù g khi có hai offset | Dự đoán dư 0,54 | Đã có bù, cần thử | Log 47 raw ủng hộ B, không có ca tròn | Sửa hệ tọa độ trước so điểm | So biên 0, đệm và bản gốc với checker |
| Giá trị harvest | Chưa xét pilot | Tách b và b+1 | Nguồn trạng thái gần đủ | 9 raw đạt b nhận 19 lần sửa, 2/30 raw kế tiếp được dùng | Không chạy fill đồng loạt | Đo luồng loại và giá trị cơ hội bị bỏ |
| 017 có dời mảnh? | Chưa xét | Log đếm chưa đủ | Mô tả gỡ và trả | 371 pose chung, đổi một `piece9` | Nâng mức tin cho Sol về hành vi đã xảy ra | Log ID blocker, giao dịch và tư thế trung gian |
| Joint có cần? | P3 khi cạnh tranh tư thế | Hoãn, thêm quay lui | Tùy chọn sau single | Single cũng đạt, 100/100 cặp qua | Loại khỏi bản thi đầu | Thắng lấy mẫu lại và quay lui cùng phí trên họ mới |
| 002 và 017 đòi router? | Chưa cần ML | Chưa đủ tín hiệu | Báo cáo P1 gợi ý cần chọn theo trạng thái, memo thận trọng hơn | Chỉ 2 ca đổi hạng, timeout và nguồn khác | Không suy nhu cầu router từ hai ca | Lợi ích chọn đúng có dự đoán trước trên dev tách họ |
| Mẫu lặp | P2b đối thủ giá rẻ | Sau baseline | H2 motif mềm nhiều loại | [P3,S6] có tiền lệ, chưa biết chi phí | Chỉ thử mẫu nguyên bộ khi lặp nhiều | Cùng builder ± mẫu, so native periodic |
| Mô hình xung đột | IP nhỏ có điều kiện | Quy tắc trước | H1 có release, admission, quota | Pool hữu hạn, có thể thiếu pose | Chỉ lập mô hình sau khi chứng minh khâu chọn bị nghẽn | Cố định pool, rồi tính lại tiền sinh pool |
| Nguồn GeoNest | Abstract | Chỉ mục | Nêu joint admission có sẵn | PDF gốc chưa đọc được | Giữ tiền lệ tổng quát, treo phát biểu chi tiết | Kiểm thuật toán và phụ lục bản gốc |
| Phát hành và tính mới | Phân biệt WA và BGK | Điều 9 quan trọng | Thể lệ còn 403, novelty treo | [T1,T2] mở được phần cần thiết, chưa có checker | Lập hồ sơ đóng góp ngay, không tuyên bố ưu tiên học thuật | Trả lời BTC và thí nghiệm xác nhận riêng |

## 7. Kiến trúc chốt để chuyển sang PC

### 7.1. Đường dữ liệu

```mermaid
flowchart TD
    A["Đọc đề và hình gốc"] --> B["Dựng nhanh và dự phòng"]
    B --> V["Gán bộ, xuất thử, đọc lại và kiểm"]
    V -->|Đạt và tốt hơn| I["Bản JSON tốt nhất trong tiến trình cha"]
    I --> K["Chọn k và hạn còn lại"]
    K --> M["Một bộ giải chính đã chọn"]
    M -->|Đủ hoặc cắt dư được| V
    M -->|Gần đủ và còn giờ| R["Sửa nông tùy chọn"]
    R --> V
    M -->|Kẹt hoặc lỗi| K
    V -->|Loại phương án| K
    K -->|Đến hạn mềm hoặc chạm cận| O["Trả bản đã kiểm gần nhất"]
    I --> O
```

Tiến trình cha sở hữu sẵn `{"placements":[]}` và thời hạn tuyệt đối ngay khi bắt đầu. Khi không có cải thiện, tiếp tục từ bản tốt nhất hoặc trả nó đúng hạn. Không cần module sửa nếu backend chỉ cung cấp nghiệm hoàn chỉnh. Việc chọn engine để phát hành diễn ra **trước khi chạy test**, dựa trên dev. Chỉ phân luồng lúc chạy khi có điều kiện tương thích rõ, chẳng hạn engine không hỗ trợ đĩa.

| Giao diện | Hợp đồng và cách phục hồi |
|---|---|
| `Problem → Geometry` | Giữ nguyên id, q, thứ tự đỉnh, đĩa, đơn vị, $A,Q$ và nguồn cận. Mảng pose lưu id bản sao, góc, tịnh tiến, tên hệ tọa độ và phiên bản. Lưu giản lược riêng. Kiểm miền đầu vào trước cấp phát, không dựng sẵn $UQ$ mảnh. |
| `Build(problem, until) → proposal` | Dựng hộp nhiều thứ tự có đĩa, hướng trục và hướng căn cạnh. Khi đủ bộ, lưu ngay. Bản mạnh hơn dùng tiếp xúc, trượt, đổi thứ tự, thử thêm góc và đặt xen kẽ các bộ. Có thể dùng hết ngân sách khi bộ giải ngoài bị cấm hoặc lỗi. |
| `Search(problem, k, start, seed, until) → proposal` | Trả trạng thái đủ, dải vượt, dở, va chạm, hết giờ hoặc lỗi. Kèm số lượng, hệ quy chiếu, bản gốc, thời gian, cờ hợp lệ nội bộ. Ghi riêng khả năng nhận đủ/dở/khóa và có trả trạng thái giữa chừng hay không. Hạn con không vượt hạn cha. |
| `Extract(proposal, b, k) → working` | Tách bản đã bỏ dư ra khỏi tập đầy đủ. Kiểm y và khoảng gốc $[x_{max}-L+w,x_{min}-w]$ của từng mảnh. Quét hai đầu kể cả tiếp xúc, xử lý đầu vào trước đầu ra. Chỉ vật chất hóa vài cửa sổ sau xếp hạng. Nếu dải có đủ k và span vừa thì thử dịch cả dải trước. |
| `Repair(working, deficit, until) → proposal` | Chỉ chạy trên phần giữ lại đã kiểm hoặc có danh sách lỗi cụ thể để xử lý. Ghi ID bị thả, nguyên nhân, pose trước/sau, mảnh trả không được và chi phí từng lượt. Thử trên bản tạm, hủy nếu thất bại. |
| `Verify(bytes, original) → verdict` | Đọc lại JSON đúng byte dự định trả, kiểm schema, số hữu hạn, không nhận boolean như số, nhóm 1…b có đủ q từng loại, đúng hình và khe. Phân biệt đạt cục bộ, checker chấp nhận, lỗi định dạng, sai hình và không xác định. Lỗi thư viện làm loại đề xuất. |
| `Commit / Emit / Trace` | Chỉ thay nguyên tử bản tốt nhất khi đạt và b tăng. Cách ly thư mục theo lần chạy, không glob tệp cũ. Dừng worker, thu hồi, ghi đúng một kết quả theo giao thức. Log nằm ngoài stdout nếu stdout là lời giải. Ghi thời gian qua từng ranh giới, CPU, RAM, lỗi và lý do bỏ trạng thái. |

**Kiểm hình học.** Kiểm đa giác đơn có thể lõm, giữ đỉnh thẳng hàng, không phản chiếu hay co giãn. Khớp quay thuận bằng tích vô hướng và tích chéo sau khi trừ trung bình đỉnh, kiểm từng sai số tối đa $10^{-6}$ mm. Nếu tương quan suy biến hoặc số học không đáng tin thì chuyển phép kiểm chính xác hơn hoặc bỏ bản mới. Kiểm chính hình đã khớp trong biên nới ε và mọi cặp cách ít nhất $1-\varepsilon$ mm. Hộp bao chỉ loại cặp chắc chắn xa. Đa giác phải xét cả chứa hoàn toàn, không chỉ giao cạnh. Đĩa dùng tâm–tâm trừ hai bán kính hoặc tâm–miền đa giác trừ bán kính. Đa giác ngoại tiếp 96 cạnh của P1 có thể làm mất chỗ sát biên. Dùng bán kính thật khi kiểm. Ưu tiên in đủ độ chính xác double, ít nhất theo khuyến cáo 9 chữ số thập phân của đề. [T1, H4–H6]

**Chính sách mặc định để thử.** Bắt đầu từ b+1. Nếu b quá thấp, đối chứng nhảy tới $\max(b+1,\lfloor0,8U_0\rfloor)$ có giới hạn cận và chi phí, rồi lùi khi hết lát. Không hạ cận chứng minh. Dải chưa đạt cùng k có thể khởi động lại từ pose đầy đủ hợp lệ nội bộ hoặc đổi seed. Khi b tăng, tính lại k và toàn bộ thiếu hụt. Nếu dải có $r_i$ bản, $\min_i\lfloor r_i/q_i\rfloor\le b$ thì bỏ bước tìm bộ tăng chỉ bằng cắt. Điều kiện mạnh hơn $r_i\le bq_i$ với mọi i khiến mọi cửa sổ thiếu ít nhất Q mảnh. So riêng phép xây thêm từ b, không tính nó là cứu dải sát đích.

**Sửa nông.** Khởi đầu thử nhánh $0<\sum_i d_i<Q$ và còn thời gian trả vật cản, đây là bộ lọc thử nghiệm. So ưu tiên diện tích với ít lựa chọn trước trên cùng tập pose. Sau khi chèn thẳng kẹt, thử lấy mẫu bổ sung, quay lui một bước, rồi giải phóng tối đa một hoặc hai vật cản để nhận từng mảnh và trả lại đầy đủ. Không đánh giá thành công bằng số lần thả. Nếu thiếu hụt không giảm hoặc chi phí vượt lát, trả quyền cho bộ giải chính. Đo riêng giây bị lấy mất của nhánh đó.

**Hạn chạy và công nghệ.** Dùng mốc $D=t_0+120$ theo giả định thời gian thực, đồng thời ghi CPU cho đến khi rõ luật. Hạn nội bộ $D-R$ với R bao trùm đuôi phân bố thời gian dừng con, IPC, kiểm cuối còn phải làm, ghi/flush và bất định của môi trường. Trước khi có số đo có thể thử dừng tìm ở 110 giây, chừa 10 giây, rồi hiệu chỉnh theo tệp lớn và thử ngắt. Đây là giả định lập kế hoạch. Không dựa riêng vào p99 hay tác vụ con tự dừng. Nếu không được phép subprocess, chọn API có ngắt hợp tác với đơn vị công việc bị chặn thời lượng. Không phát lệnh không thể thu hồi sát hạn. Không giả định lưu file cứu được bài nếu tiến trình ngoài bị giết.

Dùng Python làm công cụ phân tích và điều phối nếu chi phí biên, đóng gói và khởi động đạt yêu cầu. Khi PackingSolver thắng và lớp cần dùng nằm ở C++, ưu tiên đường gọi native đã kiểm. Nếu Sparrow thắng, dùng wrapper đã ghim trước khi cân nhắc Rust. Chỉ chuyển điểm nóng đã đo như tạo lại STRtree, chuyển WKT và sao chép toàn bộ active set. Không gánh đồng thời ba bộ công cụ biên dịch trong chung kết. [H4–H7,S1–S6]

### 7.2. Bảng quyết định theo cấu phần

Chi phí tương đối tính từ nguyên mẫu hiện có. Thấp là đổi logic hoặc bổ sung đo, vừa là một đường tích hợp, cao là thêm backend hoặc quy trình dữ liệu mới. Đây là ước lượng kỹ thuật, chưa phải số giờ trên máy Tri.

| Cấu phần | Quyết định | Lý do và tác động dự kiến | Chi phí và phương án đơn giản | Đổi quyết định khi |
|---|---|---|---|---|
| Mục tiêu k, cận, gán bộ | KEEP | Bảo toàn WA, tránh mua mảnh lẻ | Thấp, b+1 | Cho phép chính sách dựng trực tiếp thay vòng k nếu thắng |
| Kiểm hình, dự phòng, watchdog | KEEP | Một lỗi có thể mất trọn test | Vừa, bản rỗng rồi hộp | Sai checker thì chặn phát hành và sửa |
| P0 | MODIFY | Hộp rẻ nhưng mất hõm | Vừa, thêm góc căn cạnh và tiếp xúc | Dựng mạnh không bù chi phí thì giữ hộp cho fallback |
| B1S và B1P | MODIFY | Hai giả thuyết về engine, lệch biên có thể làm sai so sánh | Vừa–cao, thử riêng | Cấm, không tương thích hoặc thua thì loại khỏi bản thi |
| Pool R0.2 trên đường chạy | REPLACE | Ít lần khởi động và chuyển trạng thái hơn | Thấp sau chọn baseline, một engine | Chỉ phối hợp nếu thắng cả từng nhánh dùng toàn hạn |
| Harvest và ưu tiên cửa sổ | MODIFY | Bỏ tác vụ không thể tăng bằng cắt, giảm mất trạng thái gần đủ | Thấp–vừa, lọc theo nguồn và thiếu | Tắt khi nguồn hiếm hoặc WA không tăng |
| H1a chèn và trả vật cản | MODIFY | Một ca dời thật, chưa có hiệu ứng ròng | Vừa, resample và quay lui trước | Không thắng tiếp tục và restart thì tắt |
| H1b đồ thị toàn cục, IP/joint | DROP khỏi bản đầu, DEFER nghiên cứu | Chưa thấy khâu chọn cặp làm nghẽn | Cao, quan hệ cục bộ tính khi cần | Cùng pool, cùng giờ mà chọn đồng thời tăng bộ bền |
| H2 mẫu | DEFER | Có thể nhanh ở nhóm nhiều bản sao | Vừa, lặp 1–2 bộ, lấp đuôi | Hơn dựng xen kẽ và periodic sau tính tiền mẫu |
| H3 điều phối học, GNN/RL, nhiều tác tử | DROP khỏi lịch thi | Không có dữ liệu phản thực đủ tin | Cao, lịch cố định và quy tắc tương thích | Chỉ mở nghiên cứu khi chọn theo trạng thái có giá trị ngoài mẫu |
| H4 chỉ mục và cache | KEEP chỉ mục, DEFER tối ưu sâu | Chi phí cây và bộ nhớ có thể chi phối | Thấp–vừa, lưu hình theo loại, cập nhật theo phiên bản | Bỏ tối ưu nào sai khi di chuyển hoặc không tiết kiệm toàn luồng |
| H5 tách va chạm tự viết | DEFER | Rủi ro trùng engine và chi phí cao | Cao, thử feasibility có sẵn | Cần khi không được dùng solver ngoài và dựng đơn giản còn khoảng cải thiện |

## 8. Các cổng thực nghiệm trên PC

Đây là kế hoạch, chưa khởi chạy. Chọn một quyết định lớn sau mỗi cổng. Không cần hoàn tất hướng nghiên cứu mới có thể thi.

| Cổng và ưu tiên | Thực hiện và sản phẩm bàn giao | Tiêu chí dừng hoặc chuyển |
|---|---|---|
| **G0 · Ngay** | Chốt câu hỏi §10, chuẩn bị đề cương, bản kê mã và AI. Ghim đầu vào, phiên bản, tham số hiệu lực, lệnh offline và tài nguyên. Lưu sơ đồ thành phần được phép. | Chưa rõ solver ngoài thì thiết kế đường tự dựng chạy độc lập. Chưa có checker thì chỉ đánh dấu đạt cục bộ. |
| **G1 · Hợp lệ trước điểm** | Bộ ca đĩa–đĩa, đĩa trong đa giác, lõm, cạnh thẳng hàng, trùng/thiếu id, hình bất đối xứng bị lật, góc xiên, 1 mm và hai phía ε, chạm tường, đĩa đường kính W, hai hình 2999,5 × 1500, JSON lớn, ngắt giữa ghi và lỗi worker. So JSON xuất lại với checker khi có. | Sai một ca có đáp án rõ thì chặn cấu hình. Tách false reject do margin khỏi false accept. Lập bảng hỗ trợ theo từng engine và mode. |
| **G2 · Nền mạnh nhất** | Kiểm kê train, gom họ gần trùng trước xem điểm. Khóa 12 ca và họ liên quan cho phát triển. Sàng lọc 20–30 ca mới đa dạng, một seed, 15/30 giây. Kiểm ứng viên lọt vòng ở 120 giây trên dev trước khi chọn. | Chọn đối thủ theo tổng WA hợp lệ, xét CPU, thời gian hòa và tính đóng gói. Không loại engine khởi động chậm chỉ bằng lát 15 giây. |
| **G3 · Quyết định có sửa** | Lưu trạng thái trước khi chọn hành động, cả thất bại và plateau. So cùng k tiếp tục, restart, xây từ b, chèn lại, single và quay lui. Tính cả thời gian trích, lấy mẫu, trả vật cản và kiểm. | Nếu gần như không có trạng thái phù hợp hoặc thêm sửa không hơn dồn giờ cho nền, dừng ở G2. Nếu engine chỉ trả nghiệm cuối thì bỏ thí nghiệm dải trong bản thi hoặc tính đủ tiền tạo dải. |
| **G4 · Xác nhận và đóng gói** | Khóa hai chương trình, tập giữ lại và seed trước chạy. Chạy tách tiến trình từ đầu, hạn 120 giây, đối chiếu đầu ra, luyện demo trên ca đã công bố, thử khôi phục. | Có lỗi cuối hoặc quá hạn thì sửa rồi xác nhận mới. Chọn bản gọn hơn nếu bản phức tạp chưa có lợi đáng tin. Không tune trên bảng giữ lại. |
| **G5 · Sau thi** | Chỉ chạy joint, motif, mô hình học và thí nghiệm tương tác khi G3 cho thấy cơ chế thiếu. | Không chứng minh được hiệu ứng riêng thì công bố giới hạn và kết quả âm, bỏ claim mới. |

### Bộ baseline tối thiểu

- **D0** gồm hộp dự phòng và **D1** dựng tiếp xúc nhiều thứ tự, đổi hướng và xây lại dùng đủ thời gian. D1 có biến thể trực tiếp thêm theo tỷ lệ, phân bổ tới một hoặc hai bộ kế tiếp, lưu mỗi lần b tăng. Đây là đối chứng không cần vòng giải khả thi từ đầu.
- **F** là PackingSolver feasibility một tấm, đúng $kq_i$, không lật, khe vật–vật 1, vật–biên 0. Ghi engine thực, góc, seed, luồng. Thử default và local search riêng nếu có. Knapsack capped là đối chứng dựng dở. Chỉ ép periodic khi thử H2.
- **S** là Sparrow nhắm đúng k với biên đã kiểm, có cùng dự phòng như F. So restart lạnh với khởi tạo lại từ dải đủ cùng k. Chạy riêng cấu hình lịch sử để gỡ sai khác nếu cần, không buộc baseline mạnh giữ lỗi cũ.
- **R** là thêm sửa vào nền đã chọn. So đầu cuối với nền nhận toàn bộ giờ. Ở cấp cơ chế, so phá ngẫu nhiên và theo hình học cùng số mảnh, vùng sửa dựa vào vật cản, tiếp theo mới thay ưu tiên thiếu hụt. Không gọi biến thể lấy cảm hứng là tái lập GeoNest.

**Hai phép so phải tách.** So cơ chế dùng cùng snapshot, tập pose và giới hạn bộ sinh, phân luồng ngẫu nhiên theo giai đoạn. Sau đó cho mỗi thuật toán tự phân bổ toàn bộ ngân sách với cùng chi phí đầu vào và đầu ra. Nếu giải thích hiệu ứng của k, giữ cố định engine nội bộ của F rồi mới so với auto. Nếu giải thích joint, dùng cùng giới hạn số blocker và cả đối chứng single được lấy mẫu thêm. Báo cả tỷ lệ trạng thái có cơ hội sửa và tỷ lệ thành công có điều kiện. Kết quả trên cửa sổ được chọn không thay được hiệu quả toàn test.

**Xác nhận.** Nhóm theo tập hình gần đồng dạng, tỷ lệ nhu cầu và biến thể kích thước. Ảnh gương có thể gom họ chống rò rỉ, tuyệt đối không cho phép lật lúc xếp. Tách stress tổng hợp khỏi điểm train. Mục tiêu 50–100 test giữ lại nếu đủ họ, ba seed định trước cho nhánh ngẫu nhiên, cùng seed ghép cặp, không lấy best-of-three. Đảo thứ tự chạy, khóa tài nguyên cả thư viện và tiến trình con, cùng điều kiện khởi động. Ghi từng test, b, WA, lỗi, lượt con bị ngắt, thời gian đến bản tốt nhất và các mốc 5/15/30/60/120 giây, CPU, RAM và chi phí xuất. Snapshot ở 30 giây của một lịch 120 giây không thay thí nghiệm có deadline 30 giây.

Hai nhánh × 50–100 test × 3 seed × 120 giây tương ứng **10–20 giờ chạy tuần tự** nếu dùng hết hạn, chưa tính chuẩn bị. Không hứa hoàn tất toàn ma trận trong 24+ giờ. Nếu gấp, ưu tiên đối chứng tốt nhất và một ứng viên, kiểm an toàn với ca lớn, chạy số cặp dự tính trước trong giờ còn lại và ghi rõ là sàng lọc. Không hạ chuẩn bằng chứng sau khi thấy kết quả.

Giữ quy tắc B §8 cho module phức tạp. Tính trung bình seed của $100G/(9\,000\,000T)$ với T test. Đề xuất giữ nếu đạt ít nhất 0,10 điểm phần trăm, ít nhất hai trong ba seed dương, không đảo dấu khi bỏ từng họ và không họ từ 10 test trở lên giảm quá 0,50 điểm. Báo cả họ nhỏ, số họ độc lập, chênh theo test, W/T/L và khoảng bất định bằng lấy mẫu lại theo họ nếu đủ họ. Nếu ít họ hoặc kết quả bị một họ chi phối, đánh dấu chưa kết luận. Ngưỡng này là quyết định bảo trì của reviewer. Không thay luật hòa BTC hay tự biến thành kiểm định ý nghĩa.

## 9. Nhánh nghiên cứu và các claim bị loại

**Giả thuyết hẹp nhất còn đáng giữ.** Với cùng thời gian còn lại và nguồn bố trí gần đạt, dùng khả năng hoàn trả mảnh bị dời để chọn lần sửa có giảm tổng WA so với chỉ dùng số thiếu, diện tích, số blocker và độ lọt hốc hay không? Giả thuyết đối nghịch là giá trị chủ yếu đến từ chất lượng dải và sinh pose, quy tắc phức tạp không thêm lợi ích.

Nếu giải phóng tập B từ phần đang hợp lệ, nhu cầu mới là $d'_i=\max(0,kq_i-c_i+|B_i|)$ với $B_i$ là các bản loại i bị thả. Trả được một mảnh nhỏ nhưng khó đặt có thể đắt hơn hai mảnh dễ đặt. Ghi số lựa chọn trả lại sau khi chèn và mức cạnh tranh cùng một hốc. Nếu hai mảnh đều chỉ còn cùng một vị trí thì mỗi mảnh có một lựa chọn nhưng không thể trả đồng thời. Đây là lý do có thể cần xét xung đột, không phải bằng chứng cần IP.

Với xác nhận trên pool hữu hạn, gọi $f_i$ là số bản cố định, $J_i$ là các bản có quyền dời, $z_j$ bật khi bỏ pose cũ và $x_p$ bật khi nhận pose mới hoặc trả lại. Phải có

$$
f_i+\sum_{j\in J_i}(1-z_j)+\sum_{p\in P_i}x_p=kq_i.
$$

Loại pose sai tường hoặc đụng phần cố định, yêu cầu $x_p\le z_j$ khi j chặn p, cấm đôi xung đột và với bản có ID vật lý, $\sum_{p\in P(j)}x_p\le z_j$ cho bản tái chèn, tối đa một tư thế cho mỗi bản mới. Cho phép biến thiếu chỉ khi đo tiến độ. H2 của Sol dùng dấu ≤ để chặn số lượng, nghiệm rỗng cũng thỏa. Cần đẳng thức ở đích và kiểm hình đã mở rộng. A §4 dùng ≥ cho mẫu ghép theo chiều dài vì có thể bỏ dư sau khi đã chứng minh ghép vừa. Hai mô hình khác điều kiện. [H2, A §4, B §5]

**Dự đoán có thể bác bỏ.** Tôi dự đoán phần lớn lợi ích nếu có sẽ đến từ chọn đúng trạng thái và trả được một vật cản. Tôi đổi ý nếu joint thắng ổn định trên cùng pool sau cả đối chứng quay lui và thêm mẫu, rồi vẫn thắng khi trả chi phí sinh pool. Với H2, nếu mẫu một hoặc hai bộ lặp và lấp đuôi thắng cả F mặc định trên họ nhiều bản sao ở hạn thật thì nâng mẫu lên làm đường chính cho họ đó sau xác nhận mới. Với H3, chỉ học khi đủ trạng thái có nhiều hành động hợp lệ, quan sát được kết cục của những lựa chọn khác và dự đoán ngoài họ thắng cả lịch tĩnh lẫn quy tắc đơn giản.

| Loại khỏi kết luận | Lý do |
|---|---|
| 209–209 là hòa điểm, G thắng nhờ joint, E timeout chứng minh 13 bất khả thi | Sai mục tiêu hoặc bị phản chứng tại 017 và 002. |
| H1 ưu tiên khan hiếm đã được thử | P1 xếp thiếu theo diện tích. Chưa cô lập ưu tiên loại và chi phí hoàn trả. |
| Bộ lọc cửa sổ, hộp, margin, pose hữu hạn hoặc heuristic thất bại có thể chứng minh vô nghiệm | Mỗi phép thu hẹp đều có thể loại tư thế thật. |
| Có đủ bộ theo count thì có thể nộp, hoặc GEOS đạt là checker đạt | Còn phải xét hình, nhãn, byte xuất và ứng xử checker. |
| Có đồ thị, multi-admission, lặp mẫu, quota hoặc AI là đóng góp đầu tiên | Nhiều tiền lệ gần. Chưa có đối chiếu đủ sâu để nhận quyền ưu tiên. |

**Chưa có bằng chứng** cho thứ hạng 120 giây, phân bố ẩn, tốc độ trên PC, hiệu năng tròn hỗn hợp, lợi ích biên sau chỉnh, tính cần thiết của chọn học, tính đầy đủ của nguồn GeoNest/PoT, xác nhận probe hay quan hệ WA–giải thưởng. Một bản thi đáng tin vẫn có giá trị ngay cả khi mọi giả thuyết nghiên cứu bị bác.

## 10. Câu hỏi cần chuyển đi

| Khi nào | Hỏi ai và nội dung | Quyết định phụ thuộc |
|---|---|---|
| Ngay trước nộp đề cương | BTC xác nhận mốc, biểu mẫu và tệp vòng loại nào? Khi nào chạy test, WA tác động ra sao tới sơ loại, chung kết và bảng điểm Điều 15–16? | Nội dung hồ sơ và phân bổ thời gian demo |
| Ngay trước chọn mã | BTC cho phép nhúng solver hoàn chỉnh, wrapper, binary và mã sửa từ OSS tới đâu? Điều 9 áp dụng thế nào cho repo cũ, phần kế thừa và mã đội viết trước? Phải chứng minh mốc công khai, lập kho mới và khai AI bằng gì? | Chọn D1 hay F/S, bảng đóng góp, giấy phép và mốc commit |
| Trước khóa validator | BTC có checker bản nào, giao thức vào/ra, giới hạn dung lượng, quy tắc set_id, làm tròn, đĩa, khớp quay và ngưỡng bằng đúng ε ra sao? Một bộ lỗi bị bỏ riêng hay mất test? | Kiểm độc lập và chấm rủi ro |
| Trước đo hiệu năng | 120 giây là CPU hay thời gian thực, có tính startup, I/O, con, tải thư viện và đo hòa thế nào? OS, ISA, RAM, lõi, luồng, subprocess, GPU và cài gói offline được phép gì? | Watchdog, stack, công bằng tài nguyên |
| Khi chuyển PC | Tri cung cấp cấu hình thực dùng và thời gian chạy khả dụng. Sol cung cấp bản ghi probe 017, mã băm wheel và bản chạy P0 nếu còn. | Chốt phạm vi đo, tái lập và mức tin cậy nguồn |
| Có thể chờ | BTC cho dùng dữ liệu ngoài, trọng số học sẵn, huấn luyện trước và những thay đổi nào của đề chung kết? | Chỉ chi phối nhánh mở rộng nếu có nhu cầu |

**Bàn giao cho Sol.** Việc đầu tiên trên PC là chứng minh cùng một bộ kiểm có thể nhận đầu ra đúng luật từ đường tự dựng và các engine được phép, rồi chọn nền theo WA toàn luồng. Chỉ sau đó đầu tư vào một phép sửa có thể đánh bại việc trả lại đúng khoảng thời gian ấy cho nền. Không có điều kiện nào buộc phải giữ chữ Graph trong kiến trúc.

## 11. Tra nguồn

[ASTRA_SOURCE_REGISTRY.md](ASTRA_SOURCE_REGISTRY.md) ghi đường dẫn, phiên bản, phần thực sự đọc, giới hạn và phương pháp tính hậu nghiệm. [ASTRA_A_INDEPENDENT_POSITION.md](ASTRA_A_INDEPENDENT_POSITION.md) §6–7 và [ASTRA_B_EVIDENCE_REVIEW.md](ASTRA_B_EVIDENCE_REVIEW.md) §2–5, §9 giữ hồ sơ gốc. Dissent log nằm tại §6 của báo cáo này. Bảng CSV và danh mục nằm cùng ba báo cáo trong ZIP.

