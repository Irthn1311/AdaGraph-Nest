# IT Hackathon 2026 · Quyết định kỹ thuật sau phản biện chéo

**ASTRA R0.6 · Vòng C · 17/12/2026 · Gửi Hữu Tri và Sol**

## 1. Quyết định đề nghị

**Duyệt chuyển sang sửa đặc tả và chuẩn bị thực nghiệm trên PC. Chưa duyệt cấu hình nộp.** Tôi chọn kiến trúc có một tiến trình sở hữu kết quả, một đường dựng độc lập và các bộ tìm kiếm có thể thay thế. Cấu hình tham chiếu đầu tiên là **dựng bằng tiếp xúc D0 rồi thử trực tiếp trên tấm D2** nếu bộ giải đủ điều kiện. Cho D0 dùng trọn giờ, D3 trên dải và D6 tự xây quyền thay thế hoàn toàn cấu hình này. Đặc biệt, không bắt D2 sinh dải hay đồ thị cho mô-đun khác.

**Quyết định đầu tư quan trọng nhất là cho phép thay đổi số bộ đích mà vẫn tái sử dụng được bố trí.** Với tấm cố định, có thể giữ một lõi và tái bố trí phần còn lại. Với dải, có thể hoàn thiện đủ bản sao ở phần nối dài rồi thử nén. Cả hai phải cạnh tranh với khởi động mới. Việc sửa sau thất bại là một trong các cách dùng trạng thái. Hiện chưa có cơ sở dành trước thời gian cho nó trên mọi đầu vào.

| Quyết định | Lý do chi phối | Điều có thể làm tôi đổi ý |
|---|---|---|
| Giữ chung nơi nhận dữ liệu, đồng hồ, kiểm định và xuất | Một lỗi định dạng hoặc hết hạn có thể mất toàn bộ thành quả | Quy trình BTC có thể thay cách đóng gói, vẫn cần bảo toàn đầu ra |
| Đưa D0, D2, D3, D6 vào so sánh độc lập từ vòng đầu | P0 chỉ là hộp. P1 chỉ có nền lai. Chưa có cuộc so ngang giờ giữa bốn họ | Dùng ngay đối thủ đủ điều kiện thắng ổn định. Bỏ chi phí khởi tạo D0 trong nhánh thắng nếu không đáng |
| Thử sớm D1 mẫu mềm và điều khiển quy tắc đặt | Chúng thay cách tạo bố trí từ đầu, không phụ thuộc dải hỏng | Nếu chỉ tăng mật độ trung gian hoặc chậm hơn cùng số bộ, giữ làm nhánh nghiên cứu |
| Tách D4 chèn, dời một mảnh, dỡ nhóm và D5 chọn đồng thời | 017 có hai nghiệm giữ cùng 371 vị trí. Chưa có chứng cứ phải dùng nhóm | Cho cơ chế thắng ca nhiều xung đột và thắng toàn trình thay nhánh sửa nông |
| Giữ flow, lọc hỗ trợ, ghép nhiều động cơ, học chính sách ở dạng thử được | Có câu hỏi kỹ thuật rõ, chưa có kết quả xác nhận cho đề | Mở theo từng điểm nghẽn, so với việc cấp toàn bộ thời gian cho đối thủ mạnh nhất |

**Ba việc cần chốt trong tài liệu ngay** là phạm vi chứng cứ hình học, hợp đồng chuyển trạng thái giữa các động cơ và quyền nhận kết quả khi ngừng cấp việc. Bảng sửa ở §6 đủ để chia việc. Có thể chuẩn bị S1 song song theo §9. Kế hoạch này không dựa vào một ước lượng tốc độ lập trình của đội.

**Cách đọc gói bàn giao.** Bảng `ASTRA_R06_DISSENT_AND_DECISIONS.csv` ghi 33 quyết định và điều kiện mở lại. Bảng `ASTRA_R06_C_HISTORICAL_CROSSCHECK.csv` ghi 47 lượt cũ, hai mốc số bộ và cặp đỉnh làm chứng. `ASTRA_R06_SOURCE_REGISTER.md` có nguồn A/B/C và cách kiểm lại từng dòng ở §5.

### Tài liệu nào có hiệu lực?

A là lập trường khi chỉ biết gói trung lập. B là phản biện R0.3–R0.5 và dữ liệu P0/P1. B đã thấy những nhận xét lịch sử nằm trong thiết kế, nên chỉ A là bước độc lập với thiết kế cũ. C giữ nguyên hai bản và bảng B, ghi đính chính ở đây. Tên “Astra cũ” chỉ các file trong `C/previous_astra/`. “Sol chéo” chỉ bản ghi ở `C/previous_sol/AdaGraph-Nest_R03_Sol_Cross_Review_and_Contest_Decision_2026-12-17.md`. Ký hiệu `r05/04` là file bắt đầu bằng `04_` trong `B/design/r05/`. Dùng mã D0–D6 của **R0.5**. D1 dựng tiếp xúc ở báo cáo cũ tương ứng D0 hiện nay, còn D1 hiện nay là mẫu. B1 lịch sử cũng khác mã B1 của bảng cơ chế.

**Giới hạn.** Đã kiểm 38 mục trong manifest C, kiểm lại ba mã băm A/B và ba văn bản BTC. Không truy cập kho dự án, đổi tệp dự án, chạy solver, test, benchmark, huấn luyện, đăng ký hay gửi tài liệu đi. Phép đếm, so sánh và đo khoảng cách dưới đây chỉ dùng kết quả cũ. Các mô hình và giả mã là đề xuất để đánh giá. Sổ nguồn phân biệt nội dung truy cập trực tiếp với nhận xét được kể lại.

## 2. Điều bằng chứng thực sự cho phép kết luận

### 2.1. Có ba thời điểm khác nhau của số bộ tốt nhất

Đối chiếu từng khóa (tên đầu vào, tên raw) của 47 dòng `ASTRA_C_RAW_AUDIT.csv` cũ với `historical/P1/strong_results/*/{attempts,meta,raw_*}.json` và `aug_results/*/meta.json`. Các trường đích, hạt, thời gian, số mảnh, cực trị, số lượt gọi và bộ đếm đối chiếu khớp, sai khác số thực trong ngưỡng so tệp $10^{-8}$ theo đơn vị từng trường. Đây là dung sai so bản ghi, không dùng cho checker. Cả ba báo cáo phân tích **cùng một pilot**.

Đặt $b_j$ bằng số bộ P0 hoặc đích lớn nhất đã được B1 nhận **trước** lượt $j$, lấy số lớn hơn. $b_H$ là số bộ B1 khi bắt đầu thu hoạch. $b_C$ là số bộ đã chốt khi một đề xuất về tới cha. P1 chạy tuần tự nên có thể dựng lại hai mốc đầu theo `strong.py:61–95`. Mốc thứ ba cần ghi trực tiếp trong hệ song song.

| 34 dải không đạt trọn | $k=b_H$ | $k=b_H+1$ | $k=b_H+2$ | Tổng |
|---|---:|---:|---:|---:|
| $k=b_j+1$ | 2 | 24 | 0 | **26** |
| $k=b_j+2$ | 0 | 4 | 0 | 4 |
| $k=b_j+3$ | 0 | 2 | 1 | 3 |
| $k=b_j+7$ | 0 | 0 | 1 | 1 |
| Tổng | 2 | **30** | 2 | 34 |

Vì vậy Astra cũ và Sol chéo đúng khi nói **2/30 dải trượt ở đích kế tiếp tại thu hoạch** đã vào `fill`. Nếu phân loại theo đích kế tiếp tại lúc phát việc, có **2/26** dải trượt sau này vào `fill`. Hai tử số cùng chỉ `raw_02` của 017 và 399. Hai dải 512 trượt trước khi đích 7 thành công thuộc cột đầu. Sáu dải nhảy xa trở thành trượt đúng một bộ khi B1 cải thiện sau đó. Không dùng 2/26 để ước lượng hiệu quả của một bộ điều phối chạy trực tuyến. Bộ điều phối đó chưa từng chạy.

Trong 13 lượt đạt, 9 đạt đúng $b_H$, 4 đạt dưới. Chín lượt đầu cấp 19/22 lần `fill`, dùng 36,212498 trên 40,725508 giây của **riêng bước này**. Đủ $b_Hq_i$ rồi thì dù giữ trọn vẫn phải thêm ít nhất $Q=\sum_i q_i$ mảnh để lên một bộ. Gọi đây là xây tiếp. Không suy ra tiết kiệm chắc chắn 88,9% hay tất cả cách xây tiếp đều yếu. Khi sửa đích $k>b_H+1$, phải cho phép hạ về một đích trung gian nếu có lợi. Ghi lý do mất ứng viên qua từng bước, từ kiểm biên, ngưỡng $n\ge b_H-1$, giãn cách 15 mm, trần 4 cửa sổ mỗi dải, kiểm, chọn 3, hết hạn đến dừng sau thành công. Không quy 28 dải còn lại cho một bộ lọc.

### 2.2. Chứng cứ mới trên 34 bố trí vượt khổ

B chỉ loại khả năng giữ nguyên hướng rồi tịnh tiến. Tôi kiểm thêm điều kiện bất biến qua mọi phép xoay chung. Gọi $D_\varepsilon^2=(6000+2\varepsilon)^2+(1500+2\varepsilon)^2$, $\varepsilon=10^{-6}$ mm. Nếu hai đỉnh đã lưu $p,q$ có $\|p-q\|^2>D_\varepsilon^2$, không phép dời và xoay cứng chung nào đưa cả hai vào tấm cho phép. Mọi cặp điểm trong hình chữ nhật đều cách nhau không quá đường chéo và phép đẳng cự giữ nguyên khoảng cách.

Tôi lấy hai cặp cực trị của $4x+y$ và $4x-y$ trên các đỉnh đã lưu, giữ cặp xa hơn. Đây là cách lấy nhân chứng, không nhất thiết tìm đường kính thật. Đối chiếu lại bình phương khoảng cách trực tiếp từ số thập phân trong JSON. **Cả 34/34 dải trượt có nhân chứng**. Dư nhỏ nhất khoảng 11,639688 mm ở 399 `raw_02`. Riêng 017 `raw_02`, đỉnh số 2 của mảnh số 340 và đỉnh số 5 của mảnh số 181 cách nhau hơn đường chéo khoảng 45,240751 mm. Chỉ số bắt đầu từ 0 theo mảng raw. CSV hậu kiểm ghi đủ cặp chỉ số và độ dư cho 47 lượt, kể cả 13 lượt đạt.

Đây là chứng cứ về **bố trí tọa độ đã lưu**. Khoảng dư hàng mm vẫn còn nếu mỗi đầu mút chỉ xê dịch trong dung sai khớp. Không loại đích $k$, không loại xoay từng mảnh, thay đổi bù tường khi giải lại, cắt cửa sổ hay sắp lại. Không tìm thấy cặp vượt cũng không chứng minh vừa. Tôi hạ ưu tiên cho việc tìm một góc quay chung trên chính nhóm dải trượt này. Vẫn giữ phép dịch khi span thật vừa, kể cả khi thư viện báo quá dài.

**Suy ra một phép thử đáng làm.** Nếu chọn giữ một phần dải như khối cứng, mỗi cặp mảnh có nhân chứng vượt đường chéo buộc ít nhất một bên rời khối. Với $h$ cặp không chung mảnh, phải thả ít nhất $h$ mảnh khỏi khối. Nếu chỉ được dịch chung, dùng thêm nhân chứng chênh trục lớn hơn chiều tấm. Chỉ dùng chứng cứ từ hình và tọa độ đúng phạm vi, không cộng các cặp chung mảnh. Đây là cận cho số mảnh cần thay đổi quan hệ tương đối. Nó không đếm số vật cản cần dời **sau** khi đã cắt. So chi phí lấy vài cặp với quét cửa sổ trực tiếp. Không dựng mọi cặp theo mặc định.

### 2.3. Cái gì đã được và chưa được xác nhận

| Bằng chứng | Kết luận tôi dùng | Kết luận chưa được phép |
|---|---|---|
| P0 184 → 193, B1 208, H 208, G 209, E 209 | Tổ hợp P0 và nhiều lượt Sparrow đáng làm đối chứng lịch sử. Cải thiện lớn nhất quan sát được là +15 từ portfolio sang B1 | Sparrow thuần thắng, D2 kém hơn hay phân bổ 12 giây tối ưu |
| G so E thắng/hòa/thua 1/10/1. $WA_G-WA_E=-238\,264{,}8452255$ mm² | 017 giúp G, 002 giúp E. Bỏ 017 hiệu thành $+280\,411{,}767485$ mm² | Lợi thế ổn định hoặc đủ bằng chứng học cách phân tuyến |
| G trung vị 4,257705 s, E 3,799732 s tăng thêm. E có 5 timeout giữ B1 | Hai cơ chế ngắt khác nhau. Tổng thời gian G còn thấp hơn E dù G chậm hơn ở 10/12 ca | Hai nhánh ngang 4 s, bỏ timeout cho công bằng, hoặc cộng H hai lần |
| 017 giữ 372/377, chỉ đủ 11 bộ. B1 giữ 12. Single và joint cùng đạt 13, cùng giữ 371/372 | Cả hai mất cùng vị trí `piece9`. Một `piece2` mới có khoảng cách miền bằng 0 với vị trí cũ theo hậu kiểm B. Single cho phép dời đến hai vật cản mỗi lượt | Joint cần thiết, chỉ tồn tại một vật cản khả dĩ, chỉ chèn chắc chắn vô nghiệm, hay đây là chiến thắng của flow |
| Direct chèn 3 còn thiếu 2. Joint có 100/100 cặp được kiểm tương thích | Các cặp này đã qua giới hạn hợp vật cản, nhóm thực thử còn bị cắt ở 8. Direct dừng ở mảnh đầu kẹt | Đã thử toàn bộ cặp, đồ thị không có giá trị nói chung, hoặc direct là D2 |
| 399 thiếu ít hơn 017 nhưng trượt. 083 giảm thiếu 40 xuống 36 | Không có quy tắc tất định dựa riêng vào số thiếu. Kiểm cả chi phí hoàn trả và khả năng đặt | Hai ca bác mọi mô hình xác suất dựa vào độ thiếu |
| Báo cáo P1 §3 kể 017, seed 555, 3 s, dài khoảng 5997,49 | B lưu seed 555 **2 s** dài 6102,364258 và seed 559 **3 s** timeout. Không thấy hiện vật riêng của lượt được kể | Không tính lời kể thành lượt thành công mới, cũng không kết luận nó chưa từng xảy ra |

Các log, mã, trường được so và giới hạn GEOS nằm ở B §§2–3. Đối chiếu 12 JSON bằng giá trị làm giảm nghi ngờ khác dữ liệu. Không khôi phục được binary, máy, lịch CPU, mã trước lần chỉnh iterator hay checker chính thức từ đó.


## 3. Phản biện từng bên và đính chính A/B của tôi

### 3.1. Astra cũ

- **Giữ** phép tách mục tiêu, kiểm byte, đối chứng dựng tiếp xúc, thử tấm cố định, và kết luận hẹp về 017. Lập luận bằng lát cắt và tổng đoạn sinh trong A cũ §3.1 là đường chứng minh khác cho cận ở A mới §2.2. Hai lập luận khớp nhau, không tạo hai mẫu thực nghiệm.
- **Sai về mức kết luận.** A cũ §6 dùng tiêu đề khẳng định lỗi chuyển đổi đủ đảo thứ hạng. Ví dụ vừa khít chỉ cho khả năng bỏ mất nghiệm. C cũ §5 đã đính chính đúng. Tương tự, mức dư tường quan sát được phù hợp với mô hình hai offset, chưa định lượng số bộ mất.
- **Không nhận G5 làm điều kiện chung.** C cũ §8 xếp thử joint, motif, mô hình học sau thi và sau dấu hiệu thiếu của G3. Motif tác động ngay ở khâu tạo bố trí, kể cả khi chưa từng có dải thừa. Khóa nó sau thử sửa tạo phụ thuộc sai. Với joint cũng nên cho so trên trạng thái có tương tác được định nghĩa trước, không chỉ sau khi single đã dùng hết hạn. Đây là bất đồng về thiết kế thí nghiệm, không quy kết tác giả phủ nhận motif.
- **Không dùng ngưỡng bảo trì làm luật chọn.** 0,10 điểm phần trăm trên tấm 9 triệu mm² là 9.000 mm² mỗi test trung bình. Hai trong ba seed dương không tạo mức tin cậy thống kê và một họ hiếm có thể mang phần lớn lợi ích thật. Tôi dùng phân tích bỏ từng họ để đo độ mong manh, rồi kiểm quy tắc chuyên biệt trên dữ liệu khác. Cũ đã nêu đây là ngưỡng kỹ thuật, không phải luật BTC.

### 3.2. Sol qua các phiên bản

- **P1 §3 đi quá dữ liệu** khi suy từ 002 rằng cần chọn theo trạng thái. Một cấu hình cố định mạnh hơn có thể thắng cả 002 và 017. Báo cáo cũng kể probe 3 giây như một kết quả. Sol chéo §3 đã hạ đúng về chưa kiểm chứng. Có thể nói “tìm lý do khi nào thử lại hiệu quả”.
- **R0.2/04 §4 và memo §3** gắn nhận nhiều mảnh với GeoNest quá chắc so với nguồn lúc đó. Tạo nhóm sửa có mảnh đang đặt và mảnh chưa đặt chưa đủ chứng minh cơ chế nhận đồng thời, hợp vật cản và hoàn trả trọn nhu cầu giống đề. Việc mẫu, đồ thị hoặc học đã có tiền lệ không tự quyết định giá trị của kết hợp.
- **Sol chéo §4, điểm 2** đúng khi giữ dải $b$ cho xây tiếp. Câu không dùng $b$ cuối ở runtime chỉ đúng với quyết định diễn ra trước lúc biết nó. Tại bước thu hoạch P1 đã đọc và kiểm B1. Nếu chạy xen kẽ, ghi lại $b_j,b_H,b_C$ và tính lại thiếu hụt trước khi chọn.
- **R0.5 đã tiến xa hơn memo.** `r05/07 §4` cho chạy riêng từng động cơ. `r05/08 §2` cũng đã chấp nhận cận trên cho luồng. Giữ hai điểm này. Sửa điều kiện miền cấm ở `02 §4`, đồng hồ ở `07 §1` và tính nhất quán cận ở `01 §3`. Mẫu `07 §3` cần chỉ rõ đã mở rộng tập ứng viên nào trước khi D5 thành công sau khi flow chứng minh thiếu. Nếu giữ nguyên tập và các điều kiện, hai kết quả đó mâu thuẫn.
- **Mục tiêu trong Sol chéo §2** viết “tổng” bên cạnh $9\cdot10^6-nA$ là công thức một test. Khi so nhiều test phải cộng từng hạng, vì $A$ thay đổi. Đây là vấn đề diễn đạt. Số tổng trong kiểm toán khớp.

### 3.3. Những gì tôi sửa ở chính R0.6

| Vị trí đã khóa | Điều chỉnh có hiệu lực từ C | Nguyên nhân |
|---|---|---|
| A §§4.2, 6 và B §1 | Vẫn ưu tiên đích số bộ. Tách thử D6 di chuyển đồng thời khỏi D4 cứu sau cắt. Đưa D0 toàn thời gian vào cùng vòng sớm với D2/D3 | 19/22 phản ánh chính sách lấy nguồn của P1. Nó không phải thí nghiệm về D6 và không đủ để hạ mọi kiểu sửa va chạm |
| A §4.2 | Chi phí truy vấn dạng $\log M+d$ chỉ là mô hình thuận lợi với chỉ mục tốt. Cần cộng dựng/cập nhật, số cặp đi qua lọc và xét tới quét cả $M$ ở một truy vấn | Hộp chồng dày, hình lõm hoặc chỉ mục kém có thể phá dự tính. Không lấy công thức này làm chặn cho deadline |
| A §5 S13, B §1 và B6 | Rút mức xác nhận “đã đọc bản văn gốc” cho GeoNest khỏi căn cứ ra quyết định. Lần đối chiếu C truy cập được bản diễn giải có Bảng 4, chưa xác nhận độc lập PDF/HTML gốc. Dùng số liệu ở mức thứ cấp. Tương tự hạ độ chắc với tài liệu chỉ có định vị arXiv mà thiếu bản lưu | Bản diễn giải ghi rõ đã viết lại. Không thể nâng thành toàn văn chỉ vì có số bảng. Chưa có chứng cứ phủ định bài báo |
| B-014 và B §6 | Thay giả định bù $s/2$ của P1 bằng phép đo theo từng bản dựng, giữ công thức tổng quát R0.5 và thử cả biên 0 | Tường dư 0,02 mỗi phía vẫn loại hình cao đúng 1500. Đổi chiều cao mà giữ $s=1,04$ vẫn loại các cặp chỉ vừa khe 1 |
| B-038, B-039 | Tách rủi ro điều phối khi ngừng cấp khỏi lỗi đã xảy ra. `07 §1` đã so lại `v.n>best.n` sau kiểm. Với một cha tuần tự, không có bằng chứng tụt nghiệm | Chỉ cần làm rõ tính nguyên tử và kiểm lại ở điểm ghi khi mở kiểm bất đồng bộ. B đã nhấn mạnh tình huống tranh chấp quá rộng |
| B-042, B-043 | Chuyển E2–E4 từ nhãn `PRODUCT_DISABLED` sang **nghiên cứu có điều kiện**. E2/E4 có thể thử ngay trong môi trường kiểm soát. E3 cần dữ liệu | Thiếu số đo không phải chứng cứ vi phạm, vượt tài nguyên hay vô giá trị. Không chọn mặc định khác với cấm đóng gói |
| B-044 | Chuyển `REPLACE` thành **giữ X5 làm giao diện, sửa cách thử** | Câu “mọi cơ chế đều cần” là giả thuyết tôi chủ động bác. Không phải lập trường của R0.5. Không nên ghi thành lỗi kiến trúc của Sol |
| B §5.4 | Bổ sung điều kiện chống đếm lại khi cùng tư thế có cả biến giữ và biến mới, định nghĩa rõ “dời” theo hiệu ròng | Cấm cùng chọn hai bản sao trùng vị trí chưa đủ để chi phí thay đổi phản ánh đúng số tư thế bị mất nếu cho tái chèn tại chỗ cũ |

Bảng B là danh sách **45 mục kiểm toán**, có cả điều được giữ, rủi ro và giả thuyết đối lập. Ba BLOCKER chặn ba kết luận cụ thể. Quyền dùng chỉ chặn phát hành thành phần chưa rõ quyền, bộ kiểm cũ chỉ bị loại khi dùng nguyên trạng làm cổng xuất, thiếu phép đo chỉ chặn tuyên bố sẵn sàng 120 giây.

### 3.4. Những gì đáng lấy lại từ thiết kế đầu

| Dấu vết | Cách dùng bây giờ | Phép thử phân định |
|---|---|---|
| R0.1/06 H1a và H5, 07 §§1, 3, 5 | Nhảy đích rồi hạ, nén để tạo chỗ cho **loại cụ thể**, chuyển bố trí sang đích khác | Cùng động cơ, so khởi tạo mới, tiếp tục cùng đích, bổ sung đủ bản rồi nén, dựng tăng dần |
| R0.1/07 §§2, 4 | Mẫu mềm dùng được một phần, phá mẫu ở biên. Chọn nhóm theo hợp vật cản và giá hoàn trả | So với liên kết cứng, tiếp xúc đơn, periodic có sẵn, cùng bộ sinh và góc. Không đặt cả bộ thành cụm bắt buộc |
| R0.2/03, 04 §§3–6 | Tách tương thích kiểu hình khỏi xung đột vị trí. Đánh giá cả chuỗi thao tác thay vì chỉ lần cuối | Thử quy tắc rẻ và ALNS có trọng số gần đây cùng lượt khởi đầu và tiếp nối. Đặt lại theo JSON |
| R0.3/04 C2–C4 | Cho biến giữ tư thế cạnh tranh với tư thế mới. Dùng thông tin từ lát cắt để mở miền | So với dỡ trước, thêm ứng viên ngẫu nhiên và mở vùng theo hình học. Đo riêng chi phí tìm nhân chứng |
| R0.4/03–06, R0.5/07–08 | Giữ giao diện chung, trạng thái bất biến và các cấu hình đối nghịch | Cho cấu hình độc lập dùng hết ngân sách trước khi quy giá trị cho chia sẻ hoặc điều phối |

## 4. Kiến trúc tôi chọn

### 4.1. Tách tìm lời giải, xác minh và xuất

`best` là gói byte đã kiểm. `work` là kho các bố trí có mục đích tìm kiếm. Hình đủ số nhưng đang chồng, hình sạch thiếu mảnh và dải vượt tấm không có cùng ý nghĩa. Bộ sinh được phép gửi nhiều đề xuất. Chỉ tiến trình cha được thay `best`. Một chế độ chạy đồng bộ cũng phải tuân thủ cùng ranh giới.

```text
Khởi động đồng hồ ngoài, đọc hình gốc, nạp chính sách và giới hạn
Kiểm gói rỗng cho đầu vào hợp lệ, giữ riêng làm phương án cuối
Đặt best, work, cận có phạm vi và lịch của cấu hình được chọn
Trong khi còn đủ thời gian cho một sự kiện và đóng an toàn
    Thu một lô hữu hạn kết quả, lỗi và xác nhận kết thúc
    Với mỗi kết quả đúng đầu vào
        Khôi phục đúng tọa độ, nguồn, đích và trạng thái cha
        Lưu đề xuất làm việc nếu hữu ích và còn bộ nhớ
        Nếu có tập sạch triển vọng hơn best và đủ ngân sách kiểm
            Chọn đúng số lượng, gán nhãn, tạo byte cuối
            Đọc và kiểm độc lập trên byte đó
            Tại điểm ghi, so lại best và dự trữ xuất theo kích thước
            Chốt nguyên gói khi đạt và tăng bộ
    Nếu chạm cận toàn cục đã chứng nhận, chuyển sang đóng
    Nếu còn cấp việc, chọn hành động hợp lệ và giữ tài nguyên trước khi gọi
    Nếu ngừng cấp, tiếp tục thu kết quả còn đủ thời gian kiểm
    Nếu không có việc hữu ích và không còn kết quả chờ, thoát vòng
Khóa nhận, hủy và thu hồi có hạn, phát đúng best một lần, đóng và thoát
```

Không đợi vô hạn giữa các bước. Mọi lượt đồng bộ dài cần có điểm ngắt hoặc chạy cô lập nếu được phép. Khi còn 5 s, việc mới cần 6 s, kiểm cần 1 s và đóng cần 2 s, còn cơ hội thu đề xuất đã tới. Đặt riêng thời điểm ngừng phát, thời điểm cuối được nhận kiểm và hạn hoàn tất. Không hứa đảm bảo tuyệt đối chỉ từ phân vị thời gian.

### 4.2. Bất biến bắt buộc

1. **Nguồn.** Lưu nguyên thứ tự đỉnh, tâm và bán kính, loại, số lượng, đơn vị, chiều trục, chỉ số gốc và phép đổi khung thuận nghịch. Chỉ quay và dịch. Đường xuất dựng lại từ hình gốc. Tách số đo trên hình xấp xỉ và hình gốc.
2. **Trạng thái.** Mỗi bố trí gắn đầu vào, phiên bản, trạng thái hình học, đích, số lượng và nguồn. Bản đầy đủ về muộn có thể kiểm lại. Thay đổi tương đối chỉ áp cho đúng cha. Cấm dùng tên hoặc mã băm để trả bố trí dựng sẵn.
3. **Tồn kho.** Với tập giữ sạch $F$, $K(F)=\min_i\lfloor c_i/q_i\rfloor$ khi $q_i>0$. Chọn đúng $Kq_i$ rồi chia nhãn. Với đích $k$, $d_i=(kq_i-c_i)_+$. Không dùng $d=0$ xác thực hình học. Sau mỗi giao dịch tính lại từ tập cuối, kể cả mảnh nhận rồi lại bị dỡ.
4. **Căn cứ.** Kết luận về tập ứng viên khóa theo đầu vào, $F,P,k,d$, phân hoạch, chính sách hình học và điều kiện nhánh. Phân biệt `UNKNOWN`, `UNSUPPORTED`, lỗi, timeout, chứng cứ phạm vi hẹp và cận toàn cục. Không cho thất bại heuristic giảm cận toàn cục.
5. **Xác minh.** Đọc lại JSON cuối theo lược đồ nghiêm, kiểm số hữu hạn, số nguyên thật, khóa, loại, đỉnh và lượng từng bộ. Khớp quay bằng trung bình đỉnh và tích phức, kiểm dư từng đỉnh rồi dùng hình đã khớp. Xét cả chứa nhau, hõm, khoảng cách đoạn, đĩa giải tích, tường và khe. Nghi vấn số học không được nâng thành đạt. Cần phân biệt tự kiểm, so khớp checker trên tập thử và kết quả chấm thực.
6. **Ghi.** Chỉ thay nguyên gói bất biến gồm byte, số bộ, định danh bài, chính sách, phiên bản bộ kiểm và kích thước. Không dựng lại JSON lần hai. Nghiệm cùng số bộ có thể vào kho làm việc. Đầu ra sạch trước không mất vì lỗi engine sau. Xác nhận giao thức tệp hay luồng trước khi hứa ghi nguyên tử ra ngoài.
7. **Tài nguyên.** Hạn tuyệt đối chung gồm khởi động, đọc, tìm, xử lý sự kiện, kiểm, ghi và thoát. Giới hạn tổng luồng, bộ nhớ sống, hàng chờ theo byte, bản cũ/mới và chi phí hủy. Chỉ hoàn tài nguyên khi thực sự thu hồi. 40 mảnh là hạn mỗi bộ. Không cấp phát trước toàn bộ $UQ$.

### 4.3. Các cấu hình cạnh tranh

| Cấu hình | Đường tới điểm và giá trị sản phẩm | Rủi ro kỹ thuật, AI và hướng nghiên cứu |
|---|---|---|
| D0 tiếp xúc toàn thời gian | Dựng xen kẽ nhiều bộ, đặt trái–dưới, cạnh song song, góc lệch, nhiều thứ tự, ưu tiên loại khan chỗ. Có nghiệm sớm, dễ giải thích và tự xây | Kẹt ở quyết định đầu. So tham lam, quay lui giới hạn, beam, quy tắc đặt thay đổi. Chưa cần mô hình học |
| D2 một tấm | PackingSolver irregular feasibility, một thùng, đúng $kq_i$, cấm lật, tách khe và mép. Tự dừng khi đạt đích và chuyển sang đích khác nếu còn giờ | Cần xác nhận mode, giấy phép, trường góc, đĩa, độ đơn giản hóa và cách đọc lại. So auto, tree và local trên cùng lịch. Không mặc định tìm đủ góc |
| D3 dải | Sparrow/spyrrow, thử vừa thật rồi mới cắt. Tận dụng hình vượt khổ và nguồn tái khởi tạo | Tốn lần khởi động, sai bù biên, làm tròn, thiếu đĩa gốc. Đo D3 riêng trước khi thêm thu hoạch và sửa |
| D6 dịch, xoay và tách đồng thời | Đưa đủ số bản vào trạng thái làm việc, giảm xuyên và thiếu khe, cho đổi nhiều mảnh. Có thể thắng độc lập khi nguồn ngoài bị giới hạn | Dễ kẹt ở cực tiểu, hao truy vấn. So dịch đơn, pháp tuyến cố định, thay góc, trọng số hướng dẫn và khởi động mới |
| D1 mẫu + D0 | Lặp cặp, cụm mềm hoặc mẫu một/hai bộ, tháo tại biên, đặt nốt mảnh lẻ. Dễ cho người dùng xem tác động | Phí tìm mẫu, sai tỷ lệ nhu cầu, lãng phí mép. So periodic có sẵn và D0 có cùng tập góc, tránh gán công cho mẫu khi chỉ đổi bộ sinh |
| D4/D5 trên một nền đã chọn | Chọn mảnh dời theo khả năng hoàn trả, cho mảnh cũ và mới cạnh tranh. Có thể trình diễn chính xác thay đổi trước/sau | Hữu ích khi có vùng cứu được. Nếu tập thiếu góc thì thêm thời gian cho giải tổ hợp vô ích. So thêm giờ cho nền và phá vùng ngẫu nhiên |
| Chia giờ hoặc chọn theo trạng thái | Dùng khác biệt theo họ hay theo giai đoạn nếu có. Học có thể đóng góp ở xếp hạng thao tác | Phí gọi nhiều thư viện, chuyển đổi, chọn sai và thiếu dữ liệu. So một động cơ, lịch cố định, quy tắc và mô hình nhỏ trước GNN |

Tôi giữ D0 như đường có thể đứng độc lập. Trong một nhánh D2 có chi phí khởi động cao, nghiệm rỗng đã kiểm có thể là dự phòng duy nhất lúc đầu. So cả hai lịch có và không chạy D0 trước. Dùng thời gian khởi tạo thật, không tặng sẵn một nghiệm tốt cho riêng một nhánh.

### 4.4. Ba thí nghiệm có khả năng thay đổi kiến trúc

**Nâng đích cho dải.** Từ bản $b$ hợp lệ với **chính cấu hình thư viện** và còn đủ phép đổi khung, nối một cụm một bộ hợp lệ ở bên phải. Nếu mỗi cụm hợp lệ ở cùng chiều cao, sắp sao cho khoảng trống ngang giữa hai hộp thật ít nhất $g_s$ thì mọi cặp chéo đủ khe. Tăng chiều dài ngoài theo dư tường cần có, tính cả sai số xấp xỉ, khôi phục đúng ID và số bản. Kết quả có thể quá dài cho tấm nhưng là ứng viên khởi tạo **đủ** $(b+1)q_i$ trên dải. Phải qua kiểm nhập của thư viện. Không đổi khe hoặc chiều cao ngầm. Nếu bản $b$ chỉ vừa với checker, chưa chắc nhập được. So khởi tạo lạnh, nén lại một dải $k$ đã có, nối một bộ rồi nén, và D2 giải lại. Đây là cách xét khả năng chuyển đích mà không cần giả thiết API nhận bố trí dở. Không gọi thao tác này là phục hồi trạng thái tối ưu nội bộ.

**Dựng theo quy tắc thay đổi.** Nguồn C4 trong sổ nguồn mô tả bộ giải mã giữ thứ tự và chọn quy tắc đặt cùng hướng quay qua các khóa số thực. Thử trên D0 với thứ tự cố định xen tỷ lệ, một khóa chọn quy tắc và một khóa chọn hướng cho mỗi mảnh. So ba biến thể chỉ đổi thứ tự, chỉ đổi quy tắc và hướng, hoặc cả hai, cùng tập tiếp xúc và số lần kiểm ở phép thử cô lập. Hạn toàn trình ở phép thử cuối. Tách đóng góp của bộ giải mã khỏi khung song song hay học tăng cường. Cũng giữ một đối chứng phá vùng lớn theo C5. Bài đó tối thiểu hóa số thùng với góc giới hạn, chỉ chuyển giả thuyết về kích thước vùng.

**Sửa với giới hạn thay đổi ròng.** Thử $r=0,1,$ rồi nhiều vị trí cũ có thể thay ở cùng ngân sách. Khác với giới hạn số mảnh nhận mỗi lượt và khác trần vật cản đồng thời. Thử giữ mảnh cũ cùng lúc chọn ứng viên theo §5 thay vì chọn cố định tập phải dỡ trước. Trên nguồn thiếu vài mảnh nhưng vị trí hoàn trả rất hiếm, tôi dự đoán lựa chọn đồng thời hữu ích hơn chỉ đếm vật cản. Nếu không có tư thế hoàn trả, thử mở vùng hoặc D6. Nếu lấy mẫu bổ sung thắng ngang giờ, dùng nó.


## 5. Phạm vi chứng minh cần khóa trước khi lập trình

### 5.1. Hàm điểm và cận

Với $A_t=\sum_i q_i a_i$ trên đầu vào $t$, dùng $WA_t=9\,000\,000-b_tA_t$ cho đầu ra hợp lệ, tạm tính toàn tấm cho lỗi hoặc quá giờ. Giữ cả kết quả checker nếu có. Mỗi test tối đa $b_t$ là đúng hướng. Tổng số bộ không cho thứ tự giữa các hệ trên nhiều test. So $\sum_t WA_t$ theo phần cuối đề, giữ riêng từng test và thời gian chương trình. Hai tổng chênh **dưới** 0,01 mm² là hòa theo văn bản. Quan hệ này không bắc cầu, ví dụ ba mức cách nhau 0,006 liên tiếp. Không dùng nó làm quan hệ tương đương khi sắp xếp nhiều cấu hình. Lưu số thô và đối chiếu từng cặp theo cách BTC xác nhận.

Khả thi $F(k)$ kéo theo $F(k-1)$ bằng xóa. Chỉ nhị phân hóa khi có chứng cứ cho nhánh âm. Dưới cùng quy tắc, dải tối ưu $\ell^\star(k)\le L$ tương đương $F(k)$, nhưng dải hợp lệ dài $\ell>L$ chỉ cho $\ell^\star(k)\le\ell$. Knapsack có trần $kq_i$ và lợi ích dương đạt tổng lợi ích của mọi bản sao thì đạt đích. Dưới mốc này, hai mảnh A đắt giá có thể thắng A+B trong knapsack dù nhu cầu một A một B cho số bộ ngược lại. Vì thế giữ knapsack có trần làm đối chứng tạo trạng thái dở.

Dùng $L'=L+2\varepsilon,W'=W+2\varepsilon$ và $0<r<(g-\varepsilon)/2$ trong chứng minh bao dung sai. Đặt $p_i$ bằng chu vi bao lồi **của một hình liên thông** và $a_i$ bằng diện tích thật. Khi đó

$$
U=\min\left\{\left\lfloor L'W'/A\right\rfloor,
\left\lfloor\frac{L'W'+2r(L'+W')+\pi r^2}{\sum_i q_i(a_i+r p_i+\pi r^2)}\right\rfloor\right\}.
$$

Miền nở rời nhau và nằm trong tấm nở. Tích phân chu vi các lớp nở cho cận dưới mẫu theo A §2.2 và B §4.2. Không áp công thức cho hợp rời của cả bộ như thể nó liên thông. Không thay diện tích thật bằng bao lồi. Ở bán kính giới hạn có thể lấy giới hạn từ dưới. Số học cần tử chặn trên, mẫu dương chặn dưới, tỉ số làm tròn ra ngoài, kiểm tràn và bất định. Kết quả 282 xuống 278 trên tổng 12 cận mô tả chưa đủ cho dừng cứng. Ngừng vì tối ưu chỉ khi $b=U$ cùng phạm vi với bộ kiểm. Nếu $U<b$, gỡ cận và điều tra. Với từng loại, xét **cùng góc** thỏa hai chiều.

### 5.2. Hình học và biên

- Ở góc cố định, miền cấm đúng là $\{t:\operatorname{dist}(Q,A+t)<g_s\}=Q\oplus(-A)\oplus B^\circ_{g_s}$. Tập dùng đĩa đóng là $\le g_s$. **Lấy nội thất của tập đóng không khôi phục được mọi điểm đúng khe.** Đĩa bán kính 1 ở giữa rãnh chữ U sâu rộng 4, cách đáy đủ xa, có khe 1 cả hai bên. Mọi dịch nhỏ vẫn ở miền $\le1$, nhưng dịch dọc tim có thể vẫn hợp lệ. R0.5 chưa định nghĩa rõ $D_{g_s}$ mở hay đóng. Sửa định nghĩa, kiểm cả điểm và đoạn vừa khít. Nếu dùng đường biên xấp xỉ chỉ để gợi ý, đừng nâng thành chứng cứ loại.
- Với cận ô góc dùng sai lệch góc ngắn nhất $h\in[0,\pi]$, bán kính quanh đúng neo $\rho$ và nửa độ rộng dịch $h_x,h_y$. Lấy $H=\sqrt{h_x^2+h_y^2}+2\rho\sin(h/2)$ làm tròn lên. Hai ô cộng hai $H$. Khoảng cách tâm có cận $[d^-,d^+]$ thì qua nếu $d^- - H\ge g_s$, loại nếu $d^++H<g_s$. Còn lại giữ chưa biết. Bao ngoài xa cho qua, hình trong quá gần cho xung đột. Ô chưa phủ không được coi đã tìm hết.
- D3 dùng độ lùi đo được trên **hình gốc**. Với hai phía đối xứng $\mu$, dùng $H'=W+2\mu-2\delta_w$, dịch $\delta_w-\mu$, tương tự trục dài. Nếu $\mu=s=1,04$, $\delta_w=0,02$ thì $H'=1502,04$ và dịch $-1,02$ mm. Đó là một cấu hình thử. Cần thêm nhánh $\delta_w=0$, $g_s=1$ và kiểm sai số. Một nhánh chỉ dùng đệm dương có thể bỏ hai hình $2999,5\times1500$ đặt cách đúng 1. Đĩa ngoại tiếp bằng đa giác chỉ là proxy tìm kiếm. Chứng nhận bằng tâm và bán kính gốc.
- D6 dùng cho mỗi cặp phần lồi đã xoay một pháp tuyến đơn vị $u$. Điều kiện $u^\top(t_j-t_i)\ge h_i(u)+h_j(-u)+g_s$ đủ cho cặp, với $h$ là hàm đỡ. Dùng cùng biến dịch cho mọi phần của một mảnh. Kiểm lại cặp mới phát sinh, tránh phạt phẳng khi xuyên. Vô nghiệm với các pháp tuyến hoặc góc đã chọn không bác cách chọn khác.

### 5.3. Khi nào dùng đồ thị, luồng và giải hữu hạn?

Với $F$ sạch và bất động, $P$ hữu hạn các tư thế riêng lẻ, chia $P$ thành clique rời có chứng cứ từng cặp. Dùng cung nguồn–loại sức chứa $d_i$, loại–clique sức chứa 1 nếu có tư thế, clique–đích sức chứa 1. Mọi hoàn thành phải cho luồng $D=\sum d_i$. Lát cắt nhỏ hơn $D$ đủ bác nhánh, kể cả khi chưa cần biết cực đại. Luồng tạm nhỏ không đủ. Luồng đủ vẫn có thể chọn hai tư thế thuộc hai clique khác nhau nhưng va nhau. Tập liên thông không mặc nhiên là clique. Một điểm chung phải có **khoảng cách nghiêm** nhỏ hơn nửa khe tới từng miền nếu dùng làm nhân chứng.

Khi có luồng nguyên đủ, với cung loại–clique chưa dùng, kiểm đường trở về trong mạng dư, gồm cả đích. Có đường thì thêm chu trình đơn vị. Chiều ngược lại theo hiệu hai luồng là tuần hoàn. Một lần phân rã thành phần liên thông mạnh lọc được mọi cung chưa dùng trong thư giãn. So với ép từng cung để kiểm logic. Không xóa vĩnh viễn tư thế. Thêm ứng viên, đổi quy tắc, thả mảnh hoặc đổi nhánh có thể đổi kết luận.

**Quy tắc ra quyết định.** Đếm ứng viên từng loại, rồi số clique khả dụng từng loại. Chỉ thử flow khi nhiều loại cùng tranh chỗ. So chi phí dựng clique và kiểm với giải trực tiếp ưu tiên loại ít lựa chọn (MRV). Nếu thiếu ở tập hiện tại, thử mở vùng và góc đúng loại so với mở ngẫu nhiên. Nếu nhiều tư thế mà flow đủ vẫn xung đột, so D5 và D6. Không gọi flow chỉ để điền đặc trưng. D5 có thể chạy độc lập khi $P$ nhỏ.

**Mô hình giữ hoặc thay.** Cố định lõi sạch $F_c$. Tạo tập $V$ các tư thế cũ tùy chọn $O$ và tư thế mới tương thích với lõi. Hợp nhất tư thế trùng chính xác theo loại và hình đặt có cùng ý nghĩa, lưu nguồn. Không làm tròn gần đúng để gộp khi cần chứng minh. Với $x_v\in\{0,1\}$,

$$
c_i(F_c)+\sum_{v\in V_i}x_v=kq_i,\qquad
x_v+x_w\le1\quad (v,w)\in E,\qquad
\sum_{v\in O}(1-x_v)\le r.
$$

Đưa phần dư ra khỏi lõi. Định nghĩa $r$ đếm **mọi vị trí cũ tùy chọn không còn**, kể cả xóa dư. Nếu cần miễn xóa dư thì chọn tập mốc hoặc định nghĩa chi phí khác trước khi so. Mỗi tư thế cũ chỉ có một biến giữ, không đếm biến mới khi thêm lại đúng vị trí cũ. Với đối xứng và sai khác số, ghi rõ đây là chỉ số theo biểu diễn hay theo miền hình học. Hai bản cùng loại trao đổi được, không ràng buộc UID giả. Có thể tối thiểu hóa số mất ở $k$ cố định. Tách nhánh theo $r$ khỏi số lần tháo trung gian.

Giải với cạnh đã chứng minh là thư giãn nếu bỏ các cạnh chưa biết. Vô nghiệm có chứng cứ của thư giãn bác bài con. Có nghiệm phải kiểm toàn bộ rồi thêm xung đột đúng. Xóa ứng viên chưa rõ lại thu hẹp miền. Khi ấy chỉ được bác miền còn lại. Hai nhánh cùng vô nghiệm mới trả vô nghiệm cho cha, một nhánh chưa biết và nhánh kia vô nghiệm cho chưa biết. Không dùng mô hình clique cũ với $F$ khóa toàn bộ $O$ để bác mô hình cho phép thay $O$. Có thể tạo lại bài luồng trên $F_c,V$ với nhu cầu tính từ lõi, bỏ điều kiện $r$ để thư giãn.

## 6. Sửa cụ thể cho Sol trước khi code

Các đường dẫn sau là đích đề xuất sửa trong bản kế tiếp. Chưa sửa bản nào. Ký hiệu P0 và P1 trong bảng là mức ưu tiên sửa đặc tả.

| Ưu tiên và vị trí | Thay đổi chốt được ngay | Điều chỉ PC hoặc BTC mới giải quyết được |
|---|---|---|
| P0 · `r05/01 §§1–3` và `r04/03 §§1–2` | Tách $b_j,b_H,b_C,K(F),k$. Ghi WA từng test, tổng, hai diễn giải lỗi, ngưỡng hòa và trạng thái bằng chứng. Thêm cận $p_\mathrm{hull}$, chặn theo chính sách | Kiểu set_id, lỗi từng bộ, làm tròn, thời gian hòa, số học phù hợp checker |
| P0 · `r05/02 §§1–4,6` | Định nghĩa miền cấm mở, tiếp xúc cô lập, chuẩn hóa neo và góc, lỗi số trả chưa biết, kiểm byte bằng hình gốc | So giao thức với checker, sai lệch float, vùng lõm, hỗn hợp đĩa |
| P0 · `r05/04 §§1–2` | Phiên bản hóa bảng năng lực. Tách đọc nghiệm, nhập đủ, nhập dở, khóa, tiếp tục trạng thái và trả kết quả giữa chừng. Ghi rõ `allowed_rotations` là danh sách, trường khe mảnh ở `parameters`, khe biên theo thùng trong tài liệu hiện đọc | Bản cài nào hỗ trợ đồng thời, nguồn mở nào đủ quyền dùng, offset và hệ trục thực |
| P0 · `r05/05 §§1–5` | Phân biệt tập ứng viên trực tiếp và có cản, khóa chứng cứ, điều kiện lát cắt, ba trạng thái lá, hiệu ròng và biến giữ cũ | Chi phí MRV, flow, SCC, D5, dỡ theo nhóm và đối chứng không graph |
| P0 · `r05/06 §§1,5–6` và `07 §§1–2` | Tách ngừng cấp và đóng nhận. Định nghĩa chủ ghi, giới hạn byte, thời điểm thu hồi thực, dự trữ theo bản mới, kết quả đang kiểm, xử lý `UNSUPPORTED` | Cách khởi chạy, trần tài nguyên, quyền dùng tiến trình con và chi phí xấu nhất quan sát |
| P0 · `r05/07 §3` | Thêm sự kiện đổi từ $P_0$ thiếu sang $P_1$ mở rộng trước khi D5 giải được. Ghi phiên bản và vô hiệu chứng cứ cũ | So log với bản kiểm vét cạn của bài hữu hạn nhỏ |
| P1 · `r05/03 §§2–5` và `04 §3` | Đưa mẫu mềm, lưới, quy tắc đặt thay đổi, nén có mục tiêu, nối dải và so khởi động lạnh vào danh mục | Chọn họ hình và chính sách quay theo dev, tính cả phí tạo mẫu |
| P1 · `r05/06 §§2–4` | E0 động cơ đơn và chia tĩnh, E1 luật, E2 bandit, E3 mô hình học, E4 cờ cập nhật. Ghi hành động khả dụng, xác suất chọn, trạng thái trước, chi phí và lý do dừng | Độ hiệu chỉnh, thiên lệch ngắt, chênh WA còn lại sau phí, quyền dùng trọng số |
| P1 · `r05/07 §4` và `08 §§1–5` | Tách chia sẻ và điều phối theo ma trận 2×2. Thêm D6 độc lập, D2/D3 có và không D0. Độ phức tạp quét cửa sổ chỉ tính đếm và gốc, tách phí dựng lại và kiểm | Đường triển khai đồng bộ hay nhiều tiến trình, chi phí chuyển trạng thái |
| P1 · `r05/08 §6`, `09` và `MECHANISM_MATRIX.csv` | Thêm ca T15–T22 bên dưới. Ghi cột trạng thái bằng chứng, phép bác, phiên bản nguồn, điều kiện mở lại, phân biệt P1 đã chạy với D4/D5 thiết kế | Điền kết quả sau chạy thật, không chuyển trạng thái theo tên thuật toán |

| Ca thêm | Kết quả mong đợi trên giấy |
|---|---|
| T15 · Đĩa trong rãnh vừa khít và dịch lệch | Tim rãnh qua chính sách khe 1, dịch lệch đủ lớn trượt. Miền cấm đóng không được xóa tim |
| T16 · Hai cặp vượt đường chéo chung một mảnh rồi hai cặp rời | Trường hợp đầu chỉ suy ít nhất 1. Trường hợp sau ít nhất 2 phải rời khối |
| T17 · Một loại cần 1, hai clique, một rỗi | Cung chưa dùng vẫn có hỗ trợ qua đích trong mạng dư |
| T18 · D5 nhánh hết giờ và nhánh vô nghiệm, sau đó thêm ứng viên | Cha chưa biết. Sau đổi tập không được tái dùng vô nghiệm cũ ngoài phạm vi |
| T19 · Một vật cản cho hai mảnh, đưa lại trùng vị trí và xóa dư | Hợp UID tính một lần. Chi phí đếm theo tập cuối, đúng chính sách xóa dư |
| T20 · Hết quyền cấp còn đủ kiểm, hai kết quả về ngược, bản lớn sát hạn | Nhận bản còn kịp, không tụt bộ, không chốt bản không còn ngân sách xuất |
| T21 · Bản $b$ vào API $b+1$, bổ sung đủ rồi đổi cấu hình | Từ chối nhập thiếu. Bản đã bổ sung cần kiểm đúng cấu hình. Không suy khóa mảnh từ warm start |
| T22 · Hai đích có cùng $d=0$ nhưng một bố trí chồng, một nguồn về sau khi $b$ tăng | Chỉ bản sạch đi tiếp. Tính lại mục tiêu với $b$ mới, giữ nhãn nguồn cũ để kiểm toán |


## 7. Kế hoạch PC và tiêu chí quyết định

### 7.1. Tổ chức song song sau khi được duyệt

Dùng G0–G4 của R0.5 để tránh nhầm với G0–G5 cũ. Thứ tự này là phụ thuộc bằng chứng. Các nhóm việc có thể tiến hành đồng thời khi hợp đồng đủ rõ.

| Luồng | Sản phẩm cần có | Có thể tiến hành độc lập |
|---|---|---|
| W0, W1 | Đầu vào gốc, chính sách hình học, bộ kiểm byte, mẫu đúng/sai và quy trình đối chiếu BTC | Kiểm các ca có đáp án giải tích trước khi có binary BTC |
| W2, W8 | Chủ kết quả, đồng hồ, hạn, bộ đo ngoài tiến trình và danh mục đầu vào cố định | Dùng sự kiện mô phỏng để kiểm lỗi và giao thức trước khi động cơ hoàn chỉnh |
| W3, W4 | D0/D1 và chuyển đổi D2/D3, danh mục khả năng theo phiên bản | Tách quyền sử dụng khi nghiên cứu với quyền phát hành. Chuẩn bị D6 tự xây cùng lúc |
| W5, W6 | Bộ sinh tư thế, va chạm, phép dỡ, D5 hữu hạn, D6 cục bộ hoặc toàn tấm | Kiểm logic trên tập nhỏ có đáp án, sau đó nhận trạng thái từ mọi nguồn đủ điều kiện |
| W7 | Lịch tĩnh, điều phối, đo cổ chai, song song, dữ liệu cho lựa chọn hành động | Định nghĩa log ngay từ đầu. Ưu tiên tối ưu điểm nghẽn đã đo |
| W9 | Xem JSON cuối, số bộ, WA, khe, thời gian, đóng góp và giới hạn | Dùng ngoài lệnh chấm. Demo phân biệt trạng thái thử, bản cục bộ đạt và kết quả BTC |

**Cấu hình thử.** Ghi CPU, số lõi vật lý, RAM khả dụng, hệ điều hành, trình biên dịch, phiên bản thư viện và giới hạn BTC trước khi chọn con số. Đề xuất một nhánh thử với một lõi cấp cho toàn cây tiến trình, và một nhánh dùng đúng trần đích khi có. Nếu máy không hỗ trợ cưỡng chế trần, ghi mức thực đo và giới hạn khả năng so sánh. Khóa cùng bộ nhớ, luồng ẩn, điều kiện lạnh/ấm, tải nền, I/O, quyền GPU, phiên bản kiểm và chính sách lỗi. Không giả định một worker là một lõi. Chỉ cho phép chạy đồng thời các lượt thí nghiệm khi tách được tài nguyên và kiểm tác động tranh chấp. So thời gian thực từ trước khi khởi chạy đến sau khi thoát, đồng thời lưu CPU khi BTC chưa chốt cách đo.

### 7.2. Kế hoạch theo giai đoạn

| Cổng | Nội dung và đối chứng | Bằng chứng để chuyển |
|---|---|---|
| G0 · Đúng và đo được | T01–T14 của R0.5, T15–T22 ở §6. Kiểm xấp xỉ hai chiều, tọa độ âm/lớn, gần suy biến, boolean, khóa trùng, lật, chạm biên, khe đúng 1 và hai phía $1-\varepsilon$, xuất lại, IPC lỗi, treo, hết RAM. So cả trường hợp bộ kiểm tự từ chối nhầm | Có bảng năng lực, phân loại lỗi, bản an toàn và nhật ký đúng. Cho nghiên cứu cục bộ khi chưa có checker, ghi rõ chưa đối chiếu chính thức |
| G1 · Nền độc lập | D0 nhiều lượt và biến thể quy tắc, D1 mềm, D2 auto/tree/local, D3 cũ để chẩn đoán và D3 hiệu chỉnh, D6. So thêm trực tiếp, $b+1$, nhảy có lùi, nối dải và khởi động mới | Chọn cấu hình mạnh trên dev ở hạn thật. Ghi rõ góc, mode, đĩa, nguồn nghiệm và tổng chi phí. Nhánh chậm khởi động không bị loại chỉ bằng hạn ngắn |
| G2 · Cơ chế | Cùng trạng thái và đích, đối chiếu cấp thêm giờ cho nền, khởi động lại, chèn lại nhiều thứ tự, quay lui, dời 1, dỡ cùng kích thước ngẫu nhiên, dỡ theo vật cản, nhận nhóm và chọn đồng thời. Thêm kiểm MRV, clique, flow, SCC, D5, D6 | Đo cả tỷ lệ có dịp, tỷ lệ được chọn, tỷ lệ thành công có điều kiện, số bộ thực nhận, thời gian lấy và xử lý trạng thái. Xác minh kết luận hữu hạn trên bài nhỏ |
| G3 · Toàn hệ | So đối thủ mạnh đã khóa với cấu hình ứng viên, trên dữ liệu chưa dùng để chọn. Chạy sạch từng JSON ở hạn 120 s, đối chiếu ngoài lệnh. Số liệu ngắn chỉ để chẩn đoán | Đánh giá tổng WA có phạt, lỗi thật, thời gian khi hòa, độ nhạy theo họ/hạt, chi phí bộ nhớ và giải thích được phần tăng. Nếu ngang nhau, ưu tiên cấu hình có ít điểm hỏng và đóng nhanh hơn |
| G4 · Sẵn sàng thi | Cài ngoại tuyến từ gói nộp, thử máy đích, nhiễu hệ thống, bản xuất lớn, ngắt worker, kiểm thẩm quyền dùng, chạy checker và demo từ byte cuối. Bổ sung thử khi biết yêu cầu phát triển thêm | Chỉ xác nhận trong môi trường, dữ liệu và phiên bản đã qua. Có lỗi phải sửa, ghi phiên bản mới, dùng dữ liệu xác nhận mới nếu thay đổi quyết định kỹ thuật |

### 7.3. Đối chứng và đo tác động

- **Tách họ trước khi chọn.** 12 ca đã dùng và các biến thể gần trùng dành cho phát triển. Gom theo đường viền sau chuẩn hóa tịnh tiến, quay, tỷ lệ và cấu trúc nhu cầu, kiểm cả nhóm ảnh gương để chống rò rỉ. Không dùng lật khi đặt. Giữ đĩa, hõm sâu, trường hợp chỉ vừa khít, số lượng cực lớn và dữ liệu tổng hợp thành các tầng riêng. Không suy phân bố test kín từ 12 file.
- **Kế hoạch mẫu đề nghị.** Nếu có đủ họ, thăm dò 20–30 đầu vào mới ở 15/30 giây, đo lại các ứng viên đại diện ở 120 giây trước khi khóa. Xác nhận 50–100 đầu vào giữ riêng, ba hạt chọn trước cho mỗi nhánh ngẫu nhiên. Hai nhánh dùng hết 120 s cần 10–20 giờ tuần tự, chưa kể chi phí ngoài. Đây là kế hoạch tính tài nguyên, không phải tính đủ lực thống kê hay yêu cầu của BTC. Nếu ít họ, báo đúng số họ và giữ kết luận ở mức thăm dò. Không gộp các hạt như test độc lập.
- **Đơn vị phán quyết.** Ghép cùng đầu vào, hạn và chỉ số hạt, đảo thứ tự chạy cân bằng, không lấy tốt nhất của ba. Hạt giống nhau không đảm bảo cùng tập tư thế. Ở phép thử cơ chế lưu tập tư thế hoặc tách dòng ngẫu nhiên theo giai đoạn. Ở phép thử toàn hệ tính lại toàn bộ chi phí kể cả sinh tập đó. Không dùng mốc giữa lịch 120 giây thay cho chạy với hạn 30 giây.
- **Không đánh tráo chính sách với chia sẻ.** Trên cùng nhóm động cơ, chạy lịch tĩnh và quy tắc, mỗi lịch có và không chia sẻ. Nếu chia sẻ bị tắt, dùng cùng kiểu gọi độc lập hoặc khởi tạo lại có chi phí. Ghi cả hành động không khả dụng. Thử ma trận khác có và không dùng thông tin graph trong xây và trong sửa. Khi thay đổi miền hành động, chỉ kết luận ở mức cấu hình. Không lấy oracle chọn động cơ thắng từng test làm điểm thực.
- **Log tối thiểu.** Từ danh mục cố định, mỗi lần gọi phải có trạng thái cuối kể cả thiếu file, lỗi chuyển đổi và timeout. Thư mục mới từng lượt. Ghi $b_j,b_H,b_C$, đích và chính sách tại quyết định, lịch, chi phí đặc trưng, nguồn, số mảnh trả được, cặp bị cắt, thời điểm có bản đầu/tốt nhất, WA, mã lỗi, CPU, đỉnh RAM và thời gian thoát. Không dùng glob của thư mục cũ thay danh sách đầu vào.
- **Báo cáo.** Tính $G=\sum_t(WA_{\rm nền,t}-WA_{\rm mới,t})$ trên cả mẫu cho từng hạt, dương có lợi. Ghi cả thắng/hòa/thua, số lỗi, tỷ lệ quá hạn, trung vị, đuôi và cực đại thời gian, chênh bỏ từng họ, khoảng bất định bằng lấy mẫu lại theo họ khi có đủ họ. Với timeout tiến trình con nhưng cha kịp xuất, dùng bản thật được chấm. Nếu bản cuối lỗi hoặc cả chương trình quá hạn, không xóa dòng. Ngưỡng kỹ thuật nếu cần phải đặt trước khi mở tập xác nhận.
- **Nếu đối thủ thắng.** Đưa thẳng cấu hình đủ quyền vào đường chính. Nếu bị hạn chế khi nộp, giữ làm đối chứng nghiên cứu trong phạm vi được phép. Nếu tác dụng chỉ ở một họ, kiểm chính sách nhận biết bằng đặc trưng hình học có sẵn trước quyết định trên họ mới. Không chọn theo ID. Chưa đủ bằng chứng thì giữ cấu hình tham chiếu và nêu điều chưa biết.

### 7.4. Khi nào điều phối hoặc AI đáng trả chi phí?

Tôi ưu tiên một luật rẻ. Khi chưa có bộ, đặt sớm hoặc gọi thẳng động cơ phù hợp. Khi có dải sạch thiếu ít, đo khả năng trả vật cản trước khi mở vùng lớn. Khi có nghiệm đủ $b$ và thiếu cả bộ, cho dựng tiếp, thử đích mới và nén cạnh tranh. Khi có chứng cứ thiếu ở $P$, mở miền hoặc đổi lõi, không lặp trên cùng miền. Đây là giả thuyết để đối chiếu lịch tĩnh.

Với cùng một trạng thái, thời gian còn $T$, so hành động $a$ và $a'$ theo **kết quả sau cùng một chính sách tiếp nối** trong phần giờ còn lại. Đo chi phí thất bại, khởi tạo lại và kiểm. Trạng thái không sao chép được phải gắn nhãn khởi động mới. Với nhiều worker, phân biệt tăng so với lúc phát và tăng thật ở điểm chốt. Không cộng cùng một bộ hai lần.

E2 có thể thử EWMA, ALNS hoặc bandit như heuristic. Không áp bảo đảm của phần thưởng dừng. E3 cần dữ liệu hành động có xác suất chọn dương từ nhiều họ, có quyết định trước và lý do dừng. Không chọn thì không có nhãn. Không tăng khi đã theo hết hạn là 0 cho nhãn nhị phân theo hạn. Đối với thời gian đến lần tăng, một lần dừng có thể là kiểm duyệt phải, chưa chắc độc lập nếu chính sách hủy khi đối thủ vừa thắng. Với nguy cơ $h_j$ và $S_j=\prod_{\ell\le j}(1-h_\ell)$, sự kiện ở khoảng $j$ góp $S_{j-1}h_j$, theo hết khoảng mà chưa có sự kiện góp $S_j$ dưới giả định kiểm duyệt phù hợp. Ghi lỗi chương trình riêng. Phải xét cả độ lớn bước nhảy khi $k>b+1$. So hiệu chỉnh dự báo trên họ mới và WA khi dùng thật sau nạp/suy luận. Chỉ thử GNN nếu còn giá trị quan hệ sau khi so cùng tập hành động với luật, lựa chọn ngẫu nhiên và mô hình bảng. E4 là tùy chọn cập nhật, đặt lại theo từng JSON.

## 8. Những hướng chưa nên bỏ và điều kiện dừng

| Phân loại | Cơ chế | Khi mở hoặc dừng |
|---|---|---|
| Giữ và cải tiến cho sản phẩm | Kiểm hình gốc, gói byte, ngân sách, D0 độc lập, quản lý đích, giao diện X5 | Thay cách hiện thực khi có cách nhanh và tin cậy hơn với cùng hợp đồng |
| Đối chứng có thể làm lõi | D2, D3, D6, D0 toàn hạn, D1 có và không periodic, knapsack có trần làm nguồn | Nhận thẳng phương án tốt nhất đủ quyền. Thay nếu giảm WA đáng tin hoặc hòa mà nhanh hơn |
| Nghiên cứu theo dấu hiệu | Phá cụm, học quy tắc đặt, mở vùng lớn, ảnh và scanline, NFP theo nhu cầu, đa luồng | Thử khi chi phí truy vấn, chỗ trống bỏ lỡ hoặc giới hạn góc còn chi phối. Tắt từng biến thể nếu mất nhiều hơn được |
| Nghiên cứu theo dấu hiệu | D4 nhóm, D5, luồng, SCC, tương tác chia sẻ và E2–E4 | Điểm nghẽn quyết định tư thế hoặc chọn hành động có thể đo. Có thể mở lại khi thêm dữ liệu hoặc thay bộ sinh |
| Bác mệnh đề cụ thể | Dải dài suy vô nghiệm, nội thất offset đóng luôn vi phạm, luồng đủ suy nghiệm, 017 cần joint, 209 bằng 209 là hòa WA, giờ danh nghĩa ngang nhau | Muốn phát biểu khác phải thay miền chứng minh hoặc thiết kế so sánh. Không loại cả họ phương pháp |
| Không đưa vào bản nộp trong điều kiện nêu | Tra cứu sẵn đáp án, gọi mạng khi chạy, phát bản chưa kiểm, dùng bộ kiểm P0 nguyên trạng làm chuẩn, thành phần bị cấm hoặc không đáp ứng quyền dùng, cấu hình thực sự vi phạm tài nguyên | Loại đường vi phạm. Chỉ xét lại đường thay thế tuân thủ và được xác nhận. Thành phần còn thiếu thông tin ở trạng thái chờ, không gắn nhãn thất bại |

**Khảo sát tiếp có mục tiêu.** Ưu tiên đọc bản gốc GeoNest và phụ lục để định nghĩa chính xác hành động nhận nhiều mảnh. Kiểm bài về giải mã bằng khóa số thực và bài phá vùng lớn trong sổ nguồn C4–C5 nếu chọn D0/D4. Tìm thêm mô hình tiêu hao đúng tỷ lệ trong sơ đồ may và cắt da nếu muốn phát biểu đóng góp học thuật. Nguồn C3 đã có so số bộ giày và số mảnh dư. Các ví dụ và bảng của nó khác nhau ở vài con số nên chỉ dùng ví dụ xác định được. Không cần chờ rà toàn bộ văn liệu để sửa đặc tả. Nghiên cứu học thuật sau đó cần chứng minh hoặc đối chứng riêng. Không dùng yêu cầu công bố làm điều kiện loại một phương án thi hiệu quả.

## 9. Hồ sơ đăng ký và những điều BTC phải xác nhận

**Luồng đăng ký độc lập.** A ghi trạng thái chưa đăng ký tại thời điểm đóng gói. Tôi không xác minh tình trạng mới. Theo bản Điều 7–8 được cung cấp, hạn dự kiến **23:59 giờ Việt Nam ngày 20/12/2026**, vòng loại 21/12, công bố danh sách 22/12. Đề nhấn mạnh chất lượng sản phẩm vòng loại, Điều 8 ghi đánh giá ý tưởng sơ bộ. Chuẩn bị S1 theo mẫu hiện có ngay, kiểm kênh chính thức và yêu cầu tệp. Không đợi mô hình hay động cơ thắng cuộc.

- S1 B1–B2 trình bày nhu cầu xếp đủ bộ, tiền lệ, cơ chế tái dùng bố trí và trách nhiệm của nhóm. Ghi tính sáng tạo ở cách giải và bằng chứng dự định, tránh khẳng định ưu tiên khoa học.
- B3 dùng đúng P0/P1 trên 12 train, 017 cùng phản ví dụ 002, trạng thái kiểm cục bộ, không ghi hệ R0.5 đã chạy. B4 trích nguồn thật và khai vai trò AI. B5–B6 mô tả cách đo, sản phẩm giải ngoại tuyến, kiểm kết quả, hiển thị và phần dự kiến phát triển thêm.
- Điều 9 nêu phát triển trong 24+ giờ, kế thừa vòng loại, kho mới sau công bố đề, quyền đọc BTC và commit thường xuyên. Mã tự viết trước cần thỏa điều kiện công khai và khai báo, phần đó không được tính điểm sáng tạo và kỹ thuật theo bản nhận. Điều 10 và 22 yêu cầu minh bạch AI, quyền dùng và trách nhiệm của đội. Chuẩn bị bảng nguồn, ngày, phiên bản, phần kế thừa và phần tự làm. Không mặc định một giấy phép phần mềm giải quyết điều kiện thi.
- Điều 12 ghi repo và README, slide tối đa 12 trang, video tối đa 3 phút, thuyết trình 5 phút và hỏi đáp 3 phút, tag mã khi hết giờ. Điều 8 có mốc nộp dự kiến trước 11:15 ngày 27/12 còn thời gian thi dự kiến kết thúc 11:00. Điều 12 lại ghi nộp trước khi hết giờ. Hỏi rõ mốc, không coi 15 phút là thời gian viết thêm mã.
- Điều 15 chấm 20 sáng tạo, 25 kỹ thuật và AI, 20 khả thi và giá trị, 15 sản phẩm, 10 trình bày, 10 trách nhiệm và tuân thủ. Điều 16 hòa điểm giám khảo theo tiêu chí 2, 1, 6 rồi Trưởng ban. Không có công thức trong bản nhận để đổi WA sang 100 điểm. Tách AI hỗ trợ phát triển khỏi mô hình chạy trong sản phẩm.

**Câu hỏi BTC cần trả lời theo quyết định liên quan**

1. Khi đăng ký cần S1, mã, demo hay bản chạy nào? Kiểm thử kỹ thuật áp dụng vòng nào và theo tổng WA hay tổng hạng? Cách quy đổi vào rubric và cách so hòa?
2. Quy tắc kế thừa cụ thể là gì, mốc tạo kho và khóa tag nào, hạn nộp chính xác, phần phát triển thêm và điều kiện dùng mã cũ, thư viện, solver đầy đủ, CLI, binary, bản sửa, trọng số và AI hỗ trợ? Mẫu khai báo nào áp dụng?
3. Checker và runner phiên bản nào, JSON qua tệp hay luồng, trần kích thước, ID, làm tròn, ngưỡng epsilon, lỗi bị trừ từng bộ hay cả test? Có bản checker ngoại tuyến cho đối chiếu không?
4. 120 giây tính trên mỗi JSON theo đồng hồ nào, gồm startup, I/O, tiến trình con và checker ngoài ra sao? OS, CPU, luồng, RAM, GPU, thư viện và cách đóng gói được phép? Yêu cầu mới chung kết có thay đổi hàm điểm hay tính hợp lệ không?

## 10. Kết luận cho Sol

**Chốt hợp đồng ngay, để thực nghiệm chọn động cơ.** Cấu hình tôi sẽ đưa ra đối đầu đầu tiên là D0 rồi D2, D0 toàn hạn, D3 có bù biên đúng và D6 tự xây. Thử sớm mẫu mềm, chuyển đích bằng dải đủ bản và sửa tối đa một vị trí cũ. Nếu một động cơ độc lập thắng và không còn lợi ích khi phối hợp, dùng nó. Nếu một nhánh cứu khó có giá trị, đo tần suất và phí tạo đúng trạng thái đó trước khi giữ trong sản phẩm.

Tôi ủng hộ tiếp tục dự án và sửa R0.5 theo §6. Chưa có bằng chứng chốt hiệu năng trên PC, kết quả test kín, tương thích chính thức hay quyền nộp một cấu hình cụ thể. Không có thay đổi repository hoặc hành động đăng ký trong vòng này.

