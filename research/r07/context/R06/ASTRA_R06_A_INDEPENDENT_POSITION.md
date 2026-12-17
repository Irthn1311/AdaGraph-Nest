# IT Hackathon 2026 · Lập trường độc lập trước khi xem thiết kế

**ASTRA R0.6 · Vòng A · 17/12/2026 · Bản chốt để đối chiếu với B**

**Tôi chọn tìm trực tiếp cách xếp đủ số bộ tiếp theo trên tấm vải cố định.** Tạo sớm một sơ đồ hợp lệ bằng cách đặt lần lượt, sau đó thử đưa đủ các bản sao còn thiếu vào bằng cách di chuyển cả những mảnh đã đặt. Luôn giữ riêng tệp JSON tốt nhất đã kiểm tra lại. Nếu được phép dùng bộ giải hoàn chỉnh, tôi sẽ thử **PackingSolver ở chế độ feasibility** trước khi quyết định tự xây phần tìm kiếm. Tôi vẫn giữ phương án đặt đơn giản như một đối thủ có thể thắng độc lập.

Quyết định này dựa trên cấu trúc điểm. Khi một sơ đồ đã đủ 5 bộ, thu ngắn nó 100 mm vẫn cho cùng WA. Chỉ cần đặt được mảnh cuối để hoàn thành bộ thứ 6 thì toàn bộ diện tích một bộ được ghi nhận. Ngược lại, mải tìm bộ thứ 6 đến quá giờ có thể làm mất cả 5 bộ. Ví dụ này minh họa cơ chế chấm, không dự báo số bộ thực tế.

| Ưu tiên hiện tại | Phương án có thể đứng riêng | Khi tôi đổi lựa chọn |
|---|---|---|
| 1 | Giữ nghiệm hợp lệ, tìm khả thi cho số bộ đích bằng sửa va chạm và tái bố trí cục bộ | Bộ giải có sẵn hoặc cách đặt đơn giản đạt tổng WA tốt hơn, hoặc hòa và nhanh hơn sau khi tính đủ chi phí |
| 2 | Dùng bộ giải có sẵn với lớp chuyển đổi bài toán và kiểm định độc lập | Đưa lên đầu nếu BTC cho phép, qua kiểm tra hình học và thắng trong cùng ngân sách. Nếu không được nộp nguyên bộ giải, vẫn dùng làm đối chứng nghiên cứu khi được phép |
| 3 | Đặt tuần tự nhiều thứ tự và nhiều góc, luôn giữ hình học hợp lệ | Đưa lên đầu nếu thường chạm cận sớm hoặc khâu sửa không đổi được số bộ |
| Nhánh chuyên biệt | Ghép cặp và lặp các cụm mảnh, sau đó tháo cụm ở vùng khó | Chỉ giữ nếu số bản sao đủ nhiều và có lợi so với cả thuật toán lặp mẫu sẵn có |

Thứ tự trên là ưu tiên thiết kế trong điều kiện hiện biết. Chưa có xếp hạng hiệu năng. Tôi chưa chọn phần cứng, bản phát hành, số luồng hay cấu hình nộp. Không cần giả thiết trước về đồ thị, học máy hoặc nhiều tác tử.

**Phạm vi độc lập.** Đã đọc ba file hướng dẫn, kiểm tra 9 mục có trong manifest, đọc nội dung hai DOCX gốc gồm cả bảng và đối chiếu mẫu S1 từ văn bản trong DOC với bản trích. Chỉ dùng ZIP A cho ngữ cảnh dự án. Nguồn ngoài là tài liệu BTC, README dữ liệu huấn luyện công khai, bài nghiên cứu và mã công khai của các tác giả khác. Không xem kho dự án, thiết kế cũ, đánh giá cũ hay ZIP khác. Không viết bộ giải, huấn luyện, chạy thử, nộp web hay đăng ký. Các con số thực nghiệm dẫn dưới đây thuộc nguồn được dẫn. Các ví dụ tự suy ra là phép tính trên giấy. Không thể xác nhận nguồn nào trùng danh mục cũ khi chưa xem B.

## 1. Các quyết định mà đề và thể lệ thực sự chi phối

### 1.1. Ba lớp đánh giá

| Lớp | Căn cứ trong A | Hệ quả |
|---|---|---|
| Một đầu vào | Đề, mục Đề bài, Xếp hạng, Quy ước hình học và Giới hạn | Tối đa số bộ trọn vẹn. WA chênh dưới 0,01 mm² được coi là bằng, khi đó xét thời gian. Tối đa 2 phút. |
| Nhiều đầu vào | Đề, mục Công bố và chấm điểm | Văn bản vừa xếp từng test vừa nói tổng WA và phá hòa bằng thời gian. Tôi dùng tổng WA làm chỉ số chính để nghiên cứu, đồng thời lưu kết quả từng test. Test không hợp lệ hoặc quá giờ chịu WA bằng cả tấm. |
| Cuộc thi | Thể lệ, Điều 8, 15, 16, 32 | Vòng loại đánh giá ý tưởng sơ bộ, chọn tối đa 10 đội. Điểm giám khảo là trung bình làm tròn hai chữ số. Nếu hòa, ưu tiên tiêu chí 2, rồi 1, rồi 6, sau đó Trưởng BGK quyết định. Chưa có công thức đổi WA thành điểm giám khảo. |

Đề đoạn 24 nói trừ các bộ bị vi phạm, đoạn 88 cảnh báo một vi phạm khe có thể cho 0 bộ, đoạn 102 phạt cả test không hợp lệ. Có thể BTC phân loại lỗi, nhưng chưa đủ căn cứ để tự lập bảng phân loại. **Chính sách của tôi là chỉ xuất toàn bộ sơ đồ sạch.** Khi đánh giá sau này, giữ cả danh sách lỗi và điểm BTC nếu có. Không tự cứu điểm bằng cách giả định checker sẽ bỏ hộ một bộ.

### 1.2. Hợp đồng dữ liệu

- Một tấm $R=[0,L]\times[0,W]$, $L=6000$, $W=1500$ mm. Gốc dưới trái, trục $x$ theo chiều dài, góc dương ngược chiều kim đồng hồ. Đọc trường `L`, `W` của JSON theo đề. Demo hiển thị kích thước ở ô riêng, nên không suy định dạng file chấm từ riêng vùng soạn thảo của demo.
- `pieces` có tối đa 30 loại, tổng số mảnh **mỗi bộ** tối đa 40. Mỗi loại có `id`, `quantity` và hoặc `vertices` gồm 3–256 đỉnh ngược chiều kim đồng hồ, hoặc `radius` nguyên từ 1 mm. Đa giác đơn, diện tích dương, có thể lõm, không lỗ, đỉnh kề khác nhau, được thẳng hàng, tọa độ tối đa 6 chữ số thập phân. Tôi giả sử mã loại duy nhất và số lượng nguyên dương, cần xác nhận nếu dữ liệu có ngoại lệ.
- `{"placements":[]}` hợp lệ, được 0 bộ. Khi có mảnh, mỗi phần tử mang `set_id` nguyên, `piece_id` đúng mã gốc và `vertices` sau xoay dời giữ đủ đỉnh đúng thứ tự, hoặc `center` cho hình tròn. Dùng nhãn 1 đến $n$ theo ví dụ, không xuất góc, bán kính thay thế, ảnh hay dữ liệu phụ trong luồng JSON.
- Xoay tự do $[0,2\pi)$, tịnh tiến, cấm phản xạ và co giãn. Hai loại đối xứng gương vẫn có nhu cầu riêng. Chạm mép được phép. Khe Euclid giữa hai **miền kín** bất kỳ ít nhất 1 mm, cùng bộ cũng vậy. Được lọt vào hõm nếu đủ khe. Chứa nhau hoặc giao nhau có khoảng cách 0.
- Đề đoạn 93–96 mô tả 1.000 file huấn luyện, 6–16 loại, 8–40 mảnh, 4–96 đỉnh. README công khai ghi **9–40** và chỉ mô tả đa giác. Hai nguồn lệch ở cận dưới. Chưa thống kê file. Không bỏ hình tròn, mảnh 3 hoặc 256 đỉnh hay số loại ngoài dải huấn luyện. Mẫu demo 4 loại cũng cho thấy cần tách mẫu minh họa khỏi phân bố huấn luyện.

### 1.3. Những câu cần BTC trả lời trước khi chọn bản nộp

1. Lỗi nào chỉ trừ một bộ, lỗi nào vô hiệu cả test, đặc biệt khi hai bộ xung đột? Checker nào và phiên bản nào được dùng? Quy tắc số cho mảnh rất nhỏ, đỉnh thẳng hàng, nhãn bộ và tên trùng ra sao?
2. Tổng WA thô hay tổng hạng từng test quyết định bảng kỹ thuật? Xét ngưỡng 0,01 trước hay sau cộng và làm tròn? Thời gian phá hòa tính thế nào? Bảng kỹ thuật đi vào Điều 15 ở đâu và áp dụng vòng nào?
3. Hai phút cho mỗi JSON có gồm khởi động, đọc, ghi, nạp mô hình, tiến trình con và checker ngoài không? Tính thời gian thực hay CPU? Giới hạn luồng, RAM, GPU, dung lượng đầu ra, giao thức tệp/luồng, môi trường cài ngoại tuyến và cơ chế dừng là gì?
4. Điều 9 cho dùng mã nguồn mở phù hợp đến mức nào với một bộ giải hoàn chỉnh, thư viện liên kết, tiến trình ngoài, trọng số tự huấn luyện trước thi và mã tự viết đã công khai? Kế thừa vòng loại phải giữ ý tưởng, giao diện, kết quả hay cả mã? Mốc công bố đề nào cho phép tạo kho chung kết?
5. Vòng loại cần nộp những gì ngoài S1? Mốc kết thúc viết mã, gắn tag và tải hồ sơ theo Điều 8 và 12 có trùng nhau không? Có bản sửa chính thức nào thay cho bản trong A còn chỗ trống tên trường và chữ ký không?

## 2. Mô hình và những hệ quả dùng được ngay

### 2.1. Bài toán khả thi theo số bộ

Gọi $P_i$ là miền của loại $i$, $q_i$ là số bản cần trong một bộ, $a_i$ là diện tích tính từ đường bao gốc bằng công thức dây giày hoặc $\pi r_i^2$. Đặt $Q=\sum_i q_i$, $A=\sum_i q_i a_i$ và $S=LW=9\,000\,000$ mm². Với số đích $k$, tạo $kq_i$ bản của mỗi loại. Mỗi bản $j$ có miền sau biến đổi $X_j=R_{\theta_j}P_{i(j)}+t_j$, bỏ biến góc cho đĩa.

$$
F(k)\ \Longleftrightarrow\
\exists\{X_j\}_{j=1}^{kQ}:\quad
X_j\subseteq R\ \forall j,\qquad
\operatorname{dist}(X_j,X_l)\ge g=1\ \forall j<l.
$$

$$
n^\star=\max\{k\in\mathbb Z_{\ge0}:F(k)\},\qquad
WA=S-nA,\qquad u=nA/S .
$$

**Có thể gán bộ sau cùng.** Nếu một sơ đồ sạch có $c_i$ bản loại $i$, số bộ trích được chính xác là $b=\min_i\lfloor c_i/q_i\rfloor$. Không thể vượt $b$ vì thiếu ít nhất một loại. Ngược lại, giữ $bq_i$ bản từng loại, chia thành $b$ nhóm mỗi nhóm $q_i$ bản và ghép theo nhãn. Bỏ bản thừa không tạo vi phạm mới. Ví dụ $q=(2,1)$, $c=(5,3)$ cho 2 bộ. Nếu $c=(6,2)$, thêm 10 bản loại thứ nhất vẫn chỉ có 2 bộ. Điều này loại bỏ nhu cầu đặt liền nhau theo từng bộ, trừ khi chung kết thêm quan hệ giữa các mảnh.

**Tính đơn điệu chỉ đúng cho tính khả thi thật.** Bỏ một bộ cho $F(k)\Rightarrow F(k-1)$. Một lần tìm thất bại là “chưa biết”. Tìm kiếm nhị phân dùng thất bại heuristic làm cận trên có thể loại nghiệm tốt nhất. Tương tự, một sơ đồ không chèn thêm được bộ nào khi giữ nguyên vị trí chỉ là cực đại theo phép chèn đó.

**Tổng điểm.** Với test $t$, đặt $\hat n_t$ bằng số bộ được công nhận và bằng 0 khi test bị phạt toàn phần. Khi cộng WA thô, tối đa hóa $\sum_t A_t\hat n_t$ tương đương tối thiểu hóa tổng WA. Vì diện tích tấm chung, trung bình $u_t$ cũng tương đương. Tổng số bộ và số test thắng có thể đảo thứ tự. Ví dụ thắng một bộ diện tích 2.000.000 mm² và thua hai bộ 300.000 mm² mỗi bộ vẫn tiết kiệm ròng 1.400.000 mm². Giữ số liệu chưa làm tròn cho đến bước so sánh. Với đa giác cực nhỏ, một bộ tăng thêm về lý thuyết vẫn có thể nằm trong vùng hòa.

### 2.2. Hai cận trên và phép dừng có chứng cứ

Cận diện tích thô là $U_0=\lfloor S/A\rfloor$. Để tính cả khe mà không thu hẹp mép, nở mỗi mảnh thêm đĩa bán kính $\rho=g/2$. Nội thất các miền nở đôi một rời nhau và chúng nằm trong **tấm cũng đã nở**. Với $B_\rho$ là đĩa bán kính $\rho$ và $\oplus$ là tổng Minkowski, ta có

$$
k\sum_i q_i\,|P_i\oplus B_\rho|
\le |R\oplus B_\rho|=LW+2\rho(L+W)+\pi\rho^2.
$$

Một cách tính cận rẻ hơn dựng đường nở là dùng $p_i$, chu vi **bao lồi** của $P_i$, và giữ $a_i$ là diện tích **mảnh thật**. Với đĩa, $p_i=2\pi r_i$.

$$
U_g=\left\lfloor
\frac{LW+2\rho(L+W)+\pi\rho^2}
{\sum_i q_i(a_i+\rho p_i+\pi\rho^2)}
\right\rfloor,\qquad U=\min(U_0,U_g).
$$

**Lập luận cho hình lõm.** Ở hầu hết bán kính $s>0$, tốc độ tăng diện tích miền nở là tổng chiều dài các đường mức khoảng cách (công thức đồng diện tích, xem [M1]). Mảnh liên thông nên biên ngoài của miền nở đi quanh toàn bộ bao lồi. Chiều dài của nó ít nhất bằng chu vi bao lồi vì nối thẳng giữa các điểm cực trị theo thứ tự không tăng chiều dài. Bao lồi của miền nở là bao lồi ban đầu nở thêm $s$, có chu vi $p_i+2\pi s$ do các cung ngoài quay tổng cộng một vòng. Tích phân từ 0 tới $\rho$ cho cận dưới trong mẫu số. Với mảnh lồi hoặc tròn đạt đẳng thức. Không thay bằng chu vi đa giác lõm gốc trong công thức đẳng thức, vì các phần nở có thể lấp chung một rãnh. Đây là suy diễn cho đề, chưa có tuyên bố về tính mới hay mức cải thiện.

**Ví dụ phân biệt hai cận.** Một bộ chỉ có một hình chữ nhật $3000\times1500$. $U_0=2$ nhưng hai mảnh sau nở cần $9\,009\,000+\pi/2$ mm², lớn hơn $9\,007\,500+\pi/4$ mm² của tấm nở. Một mảnh đặt được, vậy tối ưu là 1. Đổi chiều dài mảnh thành 2999,5 mm thì hai mảnh vừa khít khi bắt đầu ở $x=0$ và $x=3000,5$. Khe đúng 1, cả hai chạm biên. Mọi chính sách luôn chừa thêm biên dương theo chiều cao sẽ bỏ lỡ nghiệm này.

**Điều kiện dừng.** Cận trên vừa nêu áp dụng cho mô hình chuẩn. Nếu cần bao cả dung sai BTC, dùng $L+2\varepsilon,W+2\varepsilon$ trong diện tích tấm và $\rho=(g-\varepsilon)/2$ trong phép nở, với $\varepsilon=10^{-6}$ mm. Tính tử chặn trên, mẫu chặn dưới, làm tròn ra ngoài trước khi lấy sàn. Nếu còn bất định số, giữ cận lỏng hơn hoặc chỉ dùng để ưu tiên. Không lấy khoảng đệm tự chọn làm ràng buộc khi chứng minh. Cận khớp với số bộ đã xác thực cho phép dừng sớm trong mô hình tương ứng. Cận chưa khớp chỉ cho khoảng $[b,U]$.

Có thể phát hiện thêm trường hợp 0 bộ nếu một đĩa có đường kính quá khổ hoặc một đa giác có bề rộng nhỏ nhất trên mọi hướng vượt $W$. Bề rộng nhỏ nhất lấy từ bao lồi. Qua phép thử này chưa đủ để kết luận vừa cả hai chiều. Với $v$ đỉnh, tính bao lồi và chu vi mất $O(v\log v)$ cho mỗi loại trước khi nhân số bản.

## 3. Phần dùng chung quyết định một nghiệm có đáng giữ hay không

### 3.1. Từ vị trí nội bộ đến JSON đã kiểm tra

1. Giữ nguyên dữ liệu đầu vào và thứ tự đỉnh. Mọi bộ tìm kiếm chỉ trả về danh sách loại, vị trí, góc và thông tin đổi hệ tọa độ. Có thể dùng tâm cục bộ để giảm sai số, đơn giản hóa hình hoặc bỏ đỉnh thẳng hàng trong tìm kiếm. Dựng lại toàn bộ đỉnh từ hình gốc trong hệ trục của đề mỗi lần kết xuất. Không nối tiếp các phép xoay đã làm tròn. Hình tròn luôn quay về tâm và bán kính gốc.
2. Lọc miền, rà số bản, gán nhãn theo §2.1 nếu tập còn lại sạch. In số hữu hạn, ít nhất 9 chữ số thập phân như đề khuyến nghị, ưu tiên đủ để đọc lại chính xác ở thang tọa độ này. Đọc lại chính chuỗi byte sẽ xuất. Kiểm tra lược đồ, số đỉnh, thứ tự tương ứng, số lượng và mã từng bộ.
3. Mô phỏng phép khớp của đề bằng double. Với các tọa độ phức $p_j,z_j$ tương ứng trước và sau khi in, dấu trung bình ký hiệu bởi $\mu$, tính

$$
h=\sum_j (z_j-\mu_z)\overline{(p_j-\mu_p)},\qquad
u=h/|h|,\qquad z'_j=\mu_z+u(p_j-\mu_p).
$$

   Yêu cầu $\max_j|z_j-z'_j|\le\varepsilon$. Không dùng trọng tâm diện tích thay trung bình đỉnh ở bước khớp. Nếu $h$ suy biến hoặc không hữu hạn, không công nhận tự động. Kiểm tra tiếp trên $z'_j$, với đĩa dùng đúng tâm đã đọc. Một hình đối xứng có thể trùng hình học sau hoán vị, vì vậy vẫn xuất theo chỉ số gốc.

4. Kiểm tra biên bằng tất cả đỉnh hoặc tâm cộng trừ bán kính. Dùng hộp bao song song trục để bỏ cặp chắc chắn đủ xa, làm tròn hộp ra ngoài và xét lại mọi cặp nghi ngờ. Đa giác–đa giác cần kiểm tra cắt, chạm và chứa cả hai chiều, rồi lấy cực tiểu khoảng cách đoạn–đoạn. Đĩa–đĩa cần khoảng cách tâm ít nhất $r_i+r_j+g$. Đĩa–đa giác cần tâm ở ngoài và cách miền đa giác ít nhất $r+g$. Chỉ xét đỉnh–đỉnh sẽ bỏ sót trường hợp một đỉnh gần giữa cạnh. Chỉ xét giao biên sẽ bỏ sót hình nằm trọn trong hình khác.
5. Đích tìm kiếm thông thường có biên dự phòng lớn hơn $\varepsilon$, xác định sau khi đo sai số chuyển đổi. Có nhánh riêng cho tiếp xúc biên và khe đúng 1, kiểm lại kỹ bằng phép tính ổn định, đối chiếu checker BTC khi có. Không chủ động khai thác phần dung sai để xếp dày hơn. Trường hợp kết quả nội bộ mâu thuẫn hoặc sai số chưa giải được thì quay về bản sạch trước đó.

Chỉ thay bản lưu tốt nhất sau khi **toàn bộ** các bước trên qua. Giữ bản rỗng từ đầu. Nếu bản mới cùng số bộ, có thể giữ riêng bản dễ phát triển tiếp và bản có sai số an toàn hơn. Thời gian phá hòa là thời gian chạy chương trình. Giữ thời điểm phát hiện bản sớm không hoàn lại thời gian đã tiêu.

### 3.2. Hạch toán chi phí và cơ chế dừng

Gọi $M=kQ$, $v$ là số đỉnh tối đa, $V$ là tổng số đỉnh của sơ đồ, $P$ là số cặp hộp gần. Quét hộp bằng cấu trúc báo giao hình chữ nhật có thể đạt $O(M\log M+P)$, kiểm chi tiết trực tiếp tốn tối đa $O(Pv^2)$, xấu nhất $P=O(M^2)$. Xử lý tròn–đa giác tuyến tính theo số cạnh, tròn–tròn hằng số. Có thể truyền tuần tự các cặp để tránh lưu toàn bộ. Kết xuất và khớp cần ít nhất bậc $V+M$. Không cấp phát sẵn $UQ$ bản. Đề thiếu cận diện tích tối thiểu hữu dụng cho đa giác. Ngay cả một loại đĩa bán kính 1 cũng có cận diện tích thô trên 2,8 triệu bản. Cận này không dự báo số bản thực tế. Dung lượng JSON và bộ nhớ lưu bản an toàn cần được tính từ đầu.

$$
T_{\rm end}=T_{\rm start}+T_{\rm read}+T_{\rm prep}
+T_{\rm search}+T_{\rm convert}+T_{\rm validate}+T_{\rm write}+T_{\rm exit}.
$$

Đây là phân rã theo đường thời gian thực, không cộng chồng các luồng chạy đồng thời. Tính cả nạp thư viện, tạo bảng hình học, mô hình, khởi động tiến trình, ghi và đóng luồng. Dùng đồng hồ đơn điệu từ lúc sớm nhất có thể và đo thêm từ tiến trình cha khi kiểm chứng. Trước một tác vụ, so thời gian còn với chi phí chặn của tác vụ, kiểm lại, ghi bản lưu và dự phòng dao động. Nếu không đủ, dừng tìm kiếm. Tác vụ dài phải hủy được hoặc chia thành lượt ngắn. Không giao trọn 120 giây cho API bộ giải. Chỉ ghi một JSON hoàn chỉnh theo giao thức BTC, nhật ký đi riêng. Nếu cách chấm cấm tiến trình phụ, dùng điểm dừng hợp tác trong cùng tiến trình.

Về sau ước lượng dự phòng theo cỡ đầu ra và đuôi thời gian trên máy thật, thử cả lúc máy chịu tải. Phân vị quan sát không bảo đảm chặn trên. Nếu đã có $b$ bộ, thử thêm một lượt chỉ tăng tối đa một bộ với xác suất thành công đúng hạn $p$ và xác suất mất cả test $r$, thay đổi kỳ vọng theo diện tích là $A(p-br)$ khi các trường hợp còn lại giữ nguyên. Với $b=10$, rủi ro mất test 1% đòi hỏi xác suất thêm bộ vượt 10% chỉ để dương về kỳ vọng. Đây là phân tích độ nhạy, không phải ước lượng xác suất hay lý do chấp nhận trễ giờ.

## 4. Các đối thủ thiết kế

### 4.1. Đặt tuần tự nhiều lần, luôn giữ phương án hợp lệ

**Ý tưởng.** Dùng một bộ đặt trái–dưới có lấp hõm (left-bottom fill), thay thứ tự và góc qua nhiều lượt. Đối chứng rẻ nhất là một lượt theo diện tích giảm dần. Đối thủ đáng đánh bại là nhiều lượt có cùng ngân sách với phương án phức tạp. Thuật toán này cũng tự tạo được bản nộp hoàn chỉnh.

- Duy trì số bản sạch theo loại. Luân phiên hai cách xếp thứ tự. Một cách ưu tiên mảnh dài hoặc ít hướng vừa khổ, cách kia nhắm loại đang thiếu để đạt $b+1$. Cho phép các bản cùng loại nằm cạnh nhau. Không dùng mỗi bộ như một hộp chữ nhật bắt buộc.
- Thử góc trục, góc cho cạnh dài hoặc cạnh bao lồi song song biên, góc bù cho cạnh mảnh bên cạnh và một số góc lệch. Với một góc, miền tịnh tiến hợp biên suy ra trực tiếp từ cực trị $x,y$. Tạo vị trí ở góc tấm, dọc mép, tại điểm tiếp xúc cách cạnh hoặc đỉnh lân cận 1 mm, thêm mẫu trong hõm. Với đĩa, lấy giao giữa đường song song mép và đường tròn cách tâm khác đúng tổng bán kính cộng khe, hoặc giao hai đường tròn đó.
- Chấm các vị trí hợp lệ theo mức tăng chiều dài sử dụng, khả năng chừa chỗ cho loại khó kế tiếp, rồi tọa độ. Trượt tới biên khả thi gần nhất theo hướng đã chọn. Miền khả thi trên một đường có thể đứt đoạn, nên không tìm nhị phân trên toàn đường như thể chỉ có một lần chuyển trạng thái. Khi kẹt, đổi thứ tự, góc hoặc đặt lại một đoạn cuối. Sau mỗi mốc đủ bộ, chuyển vị trí sang §3.

**Chi phí và giới hạn.** Với $D$ lượt, $H$ góc, $C$ vị trí mỗi góc, $d$ láng giềng trung bình, phần thử vị trí trực tiếp cỡ $O(DMHC(\log M+dv^2))$ nếu truy vấn chỉ mục hiệu quả. Phải cộng chi phí sinh tiếp xúc và cập nhật chỉ mục. Có thể chặn $C$ nhưng mất tính đầy đủ. Sắp theo diện tích dễ khóa các khe dài. Mảnh nhỏ lấp kín chỗ đẹp quá sớm cản mảnh lớn cuối cùng.

**Dự đoán có thể bác bỏ.** Cách này sẽ thường đạt nghiệm đầu sớm hơn sửa va chạm toàn cục, đặc biệt khi $U$ nhỏ hoặc có nhiều góc vuông. Nếu chậm hơn và không cứu test nào, chỉ giữ phiên bản tối thiểu để dự phòng. Nếu hòa WA và nhanh hơn, chọn nó. So với một lượt cố định, nhiều lượt ngẫu nhiên có kiểm soát và cây beam của [S5]. Nâng cấp bằng bảng vùng cấm theo góc chỉ khi đo thấy cùng cặp hình được hỏi lại nhiều.

### 4.2. Tìm khả thi cho số bộ đích bằng sửa va chạm — lựa chọn chính

**Khác biệt quyết định.** Phương án trên chỉ đi qua các trạng thái đặt hợp lệ. Ở đây cho phép một bản làm việc có đủ $kq_i$ bản nhưng tạm vi phạm để nhiều mảnh có thể đổi vị trí cho nhau. Bản làm việc cách ly với bản xuất. Không tối ưu một tổng có trọng số tùy ý giữa diện tích thừa và vi phạm.

**Chọn đích và điểm xuất phát.** Lấy $b$ từ bản sạch. Ưu tiên $k=b+1$. Nếu còn rất nhiều chỗ, dùng tốc độ tăng chiều dài của các bộ đã đặt hoặc số lần lặp của cụm hợp lệ để thử nhảy nhiều bộ. Dùng $U$ làm trần chứng minh, không dùng làm dự đoán mật độ. Nếu nhảy thất bại, quay về đích gần, vẫn cho phép thử lại đích lớn với bố trí khác. Nếu $b=0$, thử một bộ cả bằng xếp tuần tự lẫn dàn đủ bản trên tấm. Không để phép ngoại suy từ 0 chi phối.

**Một lượt sửa.**

1. Từ bố trí hợp lệ, tạo danh sách thiếu $d_i=\max(0,kq_i-c_i)$. Thử vị trí cho từng bản thiếu ngay cả khi bị cản. Ghi vị trí, mảnh cản, sai lệch mép, độ sâu vi phạm và các lựa chọn khác. Ưu tiên loại có ít vị trí khả dĩ, sau đó ưu tiên chỗ có thể giải phóng cho nhiều bản thiếu. Khi hai mảnh cùng đòi một hõm, giữ phương án thay thế để không đếm chỗ đó hai lần.
2. Chọn một nhóm mảnh thiếu cùng các mảnh cản có thể di chuyển. Cố định phần còn lại như vật cản. Xét đồng thời vài vị trí của từng mảnh, dùng lại vị trí cũ, thử cả dịch xa, xoay nhỏ, trao đổi vị trí và đẩy dọc biên. Nếu sửa cục bộ chỉ chuyển va chạm sang mảnh kế bên, mở rộng nhóm hoặc dựng lại từ thứ tự mới. Không cần lưu một đồ thị toàn cục để làm bước này.
3. Phân biệt **thiếu khe** và **xuyên nhau**. Hai miền rời nhau bị phạt theo phần thiếu $\max(0,g-\operatorname{dist})$. Khi đã chồng nhau, khoảng cách miền bằng 0 dù chồng sâu tới đâu. Với góc cố định, vùng cấm của dịch chuyển tương đối là $\{t:\operatorname{dist}(P_i,P_j+t)<g\}$, tương ứng nở tổng $P_i\oplus(-P_j)$ bằng đĩa mở bán kính $g$. Khoảng cách đến phần bù cho độ dịch tối thiểu để đủ khe. Nếu dựng vùng này quá đắt, dùng va chạm các phần lồi hoặc đĩa nội tiếp để xếp hạng, cộng phạt dương cho mọi va chạm thật bị đại diện bỏ sót. Không suy tính hợp lệ từ giá trị phạt gần 0.
4. Ưu tiên giảm vi phạm nặng, dùng tổng bình phương độ vi phạm có trọng số để so các bước, tăng trọng số cặp tái phạm và hạ dần khi đã gỡ. Cho phép quay lui hoặc khởi động lại khi kẹt. Ghi riêng số cặp lỗi và mức phạt không trọng số để so tiến bộ khi trọng số thay đổi. Nghiệm sạch qua §3 mới nâng $b$. Không tiếp tục nén một đích đã đủ nếu không phục vụ lần tăng bộ tiếp theo.

**Một phép sửa đồng thời có thể kiểm tra bằng toán.** Khi nhiều mảnh chỉ thiếu khe nhỏ, cố định góc, chia hình lõm thành các phần lồi nội bộ. Cho mỗi cặp phần lồi thuộc hai mảnh khác nhau, chọn hướng đơn vị $u$ theo cặp điểm gần nhất hoặc hướng tách đề xuất. Ký hiệu $h_C(u)=\max_{x\in C}u^\top x$ với $C$ đã xoay. Điều kiện đủ sau đây tuyến tính theo các tịnh tiến $t_i,t_j$ khi giữ $u$ cố định.

$$
u^\top(t_j-t_i)\ \ge\ h_{C_i}(u)+h_{C_j}(-u)+g.
$$

Với đĩa tâm cục bộ ở gốc, hàm đỡ bằng bán kính. Dùng cùng một tịnh tiến cho mọi phần của một mảnh. Đặt ràng buộc biên riêng, giới hạn dịch chuyển, tối thiểu hóa tổng biến bù không âm rồi độ dịch. Nếu bỏ cặp xa để giảm kích thước, cần chứng minh chúng không thể chạm trong giới hạn dịch hoặc bổ sung các cặp mới sau kiểm tra. Với đủ mọi cặp, nghiệm bù bằng 0 trong số học lý tưởng bảo đảm khe bởi khoảng cách chiếu. Chọn sai pháp tuyến có thể khiến bài toán tuyến tính vô nghiệm dù có cách bố trí khác. Khi ấy đổi hướng, đổi góc hoặc quay lại sửa rời rạc. Đây là biến thể đề xuất từ đường phân tách [S8], không mặc định cần bộ tối ưu tuyến tính.

**Chi phí và rủi ro.** Với $m$ mảnh động, $J$ lượt quét và $C'$ tư thế thử mỗi mảnh, chi phí truy vấn cỡ $O(JmC'(\log M+dv^2))$ ngoài dựng vùng cấm, cập nhật và kiểm cuối. Nếu mỗi mảnh có tới $f$ phần lồi, số ràng buộc một vùng có thể đến bậc $mMf^2$. Giới hạn phạm vi, số lượt và thời gian mỗi lần gọi. Cấu hình dày có thể đòi phá lại gần như toàn tấm. Khi nhiều lần sửa giảm phạt nhưng không tăng $b$, quay về dựng mới. Chưa có chứng minh hội tụ trong 120 giây.

**Điều có thể làm tôi bỏ ưu tiên này.** So cùng nghiệm đầu và cùng thời gian còn lại với đặt lại ngẫu nhiên, sửa chỉ mảnh cuối, sửa nhóm chọn ngẫu nhiên, tìm theo chiều dài dải và bộ giải trực tiếp. Dự đoán lợi thế của chọn nhóm theo vật cản tập trung ở các test sát ngưỡng, nhiều lần thiếu cùng một loại. Nếu chỉ giảm số lỗi trung gian, chỉ cải thiện chiều dài dải, hoặc không hơn chọn ngẫu nhiên khi tính chi phí chẩn đoán, bỏ phần chọn nhóm đó. Vẫn giữ tìm theo số bộ nếu nó thắng riêng.

### 4.3. Giao việc tìm kiếm cho một bộ giải mạnh

Có hai phép chuyển đổi khác nhau, cùng chịu chi phí đọc, lập đích, chuyển hệ tọa độ, kiểm và xuất.

| Lựa chọn | Bài toán gửi đi | Chuyển kết quả về | Rủi ro quan trọng |
|---|---|---|---|
| PackingSolver irregular [S4–S6] | Một thùng $6000\times1500$, mục tiêu `feasibility`, đúng $kq_i$ bản, khe mảnh–mảnh 1, mảnh–thùng 0, không lật, cho phép toàn miền góc | Đọc loại, điểm tham chiếu, góc, cờ lật. Khôi phục hình gốc, kiểm đếm và kiểm lại. So cây dựng với tìm kiếm cục bộ | Khai báo góc liên tục vẫn có động cơ chỉ thử hữu hạn góc. Khả năng đọc hình tròn ở cấp định dạng không bảo đảm từng động cơ xử lý giống nhau |
| Sparrow và jagua-rs [S1–S3] | Dải cao 1500 theo mô hình đề, yêu cầu đủ $kq_i$ bản, tối thiểu hóa chiều dài. Thích nghi hình học ở biên như bên dưới | Tính lại chiều dài từ cực trị hình gốc sau khi bù hệ tọa độ. Nếu vượt 6000, thử tái bố trí hoặc trích tập đủ bộ trong cửa sổ hợp lệ | Sai số float, hình tròn, khe tới biên, chi phí nhiều lần chạy, nghiệm vừa khít. Kết quả tốt trên dải vẫn có thể trượt đích chỉ vài phần mm |

Trong mô hình hình học chuẩn, gọi $\ell^\star(k)$ là chiều dài ngắn nhất trên dải cao $W$ với đúng nhu cầu và khe. Khi đó $F(k)\Leftrightarrow\ell^\star(k)\le L$. Một chiều dài tìm được lớn hơn $L$ là **cận trên** cho $\ell^\star(k)$ nếu dải đó hợp lệ, không thể dùng nó chứng minh $F(k)$ sai. Nếu sơ đồ dải hợp lệ dài quá tấm, với mỗi mảnh có khoảng chiếm $[l_j,r_j]$, cửa sổ $[x,x+L]$ giữ được mảnh khi $x\in[r_j-L,l_j]$. Bỏ khoảng rỗng, quét các đầu mút, thêm trước khi xóa tại cùng tọa độ, duy trì số bản mỗi loại và công thức §2.1. Dịch cửa sổ tốt nhất về gốc. Chi phí $O(M\log M+M T)$ nếu quét lại $T\le30$ loại tại mỗi sự kiện. Đây là cách thu hồi nghiệm từ một lần thử quá tham vọng, không bảo đảm tối ưu ngoài các vị trí dải đã có.

**Ba kết quả kiểm tra nguồn làm thay đổi cách dùng thư viện.**

- Trong mã jagua-rs đã đọc, `with_min_item_separation` nở mảnh $g/2$ và co thùng $g/2$ ở mỗi phía. Với offset lý tưởng, đặt tham số 1 trực tiếp tạo cả khe mảnh–mép 1. Cách chuyển đổi cần thử là tăng chiều cao đầu vào thành $W+2g$, cho phép chiều dài ngoài đến $L+2g$, rồi dịch $(-g,-g)$ trong hệ có gốc ở góc thùng. Hoặc sửa riêng quy tắc biên nếu được phép. Phép bù chỉ đúng khi hai offset đúng như mô hình, không được tự động áp dụng cho phiên bản khác. Luôn kiểm cực trị thật sau đổi hệ, thử hình vừa khít và trường hợp biên.
- `ExtShape` đã xem không có đĩa nguyên thủy. Có thể dùng đa giác đều ngoại tiếp để tìm kiếm, bán kính đỉnh $r/\cos(\pi/h)$ với $h$ cạnh. Phần dư $r(\sec(\pi/h)-1)$ cho biết cái giá của xấp xỉ. Hình nội tiếp có thể cho va chạm giả âm. Ưu tiên kiểm đĩa giải tích, đặc biệt khi cần khít. Tọa độ và biến đổi ngoài dùng `f32` trong nguồn đã xem. Bước biểu diễn quanh 6000 xấp xỉ $2^{-11}$ mm, lớn hơn nhiều lần $\varepsilon$. In thêm chữ số không khôi phục thông tin đã mất. Phải dựng lại từ hình gốc và tinh chỉnh ở độ chính xác cao hơn nếu cần.
- README Sparrow mô tả 0.3.0 với jagua-rs 1.0.0, trong khi `Cargo.toml` trên nhánh chính quan sát được ghi `=2.0.0`. Không trộn mô tả bài báo, bản đã phát hành và nhánh hiện tại. PackingSolver có cả chế độ phi tuyến toàn cục cần SCIP, loại trừ cung tròn trong tài liệu đã xem. Một số động cơ khác cần Knitro. Không giả định các phụ thuộc đó có sẵn hoặc được phép.

**Đánh giá.** Bộ giải thư viện là đối thủ mạnh ngay cả khi bên ngoài chỉ có một bộ điều khiển nhỏ. Chi phí là tổng thời gian mọi lời gọi theo $k$ cùng cả tiền xử lý lặp. Cây với bề rộng $B$ giữ tối đa $B$ trạng thái mỗi tầng, vẫn phải sinh và đánh giá các nhánh cho từng trạng thái. Tìm toàn cục có thể bùng nổ theo số cặp. Chỉ cân nhắc chứng minh cho bài nhỏ có hỗ trợ đúng miền và kiểm được trạng thái kết thúc. Nếu cả hai công cụ thắng từng nhóm khác nhau, trước tiên thử quy tắc chọn một công cụ rẻ theo hình học, rồi mới thử chia thời gian. Nếu BTC chỉ cho dùng thư viện cấp thấp, chuyển phần tìm kiếm về §4.1–4.2 và ghi nhận công cụ ngoài ở cột tham chiếu.


### 4.4. Dùng sự lặp lại khi có đủ bản sao

Một phương án độc lập cho đầu vào lặp nhiều là dựng các cụm 1–2 mảnh, có thể thuộc hai loại khác nhau, từ cạnh dài hoặc hõm bổ sung. Thử dịch lặp cùng hướng, hàng lệch hoặc quay cả cụm 180°. Với cụm $j$ lưu tư thế tương đối, số bản $a_{ij}$ theo loại, bao ngoài và các dịch chuyển đã kiểm. Tạo các khối hữu hạn trong tấm từ đầu vào hiện tại, kiểm cả hàng xa nếu hình dài vươn qua hàng kế. Đặt khối và mảnh lẻ bằng cây bề rộng nhỏ, trừ nhu cầu theo loại rồi tháo các bản gần biên để sửa. Không sao chép một bộ quần áo trong hộp rồi nhân bản cố định.

Có thể thay cây bằng tập hữu hạn các khối ở vị trí cụ thể. Loại khối vượt biên hoặc tự vi phạm. Chọn biến nhị phân $x_j$ với $\sum_j a_{ij}x_j=kq_i$ cho mọi loại và $x_j+x_l\le1$ cho từng đôi khối xung đột. Bổ sung các mảnh lẻ, có thể tối đa hóa $k$ nguyên. Các bản trong một loại hoán đổi được. Nghiệm hợp lệ chứng minh được cận dưới sau kiểm. Vô nghiệm chỉ loại tập ứng viên đó. Với $N$ ứng viên có thể có $O(N^2)$ cặp và tìm kiếm tổ hợp tăng theo hàm mũ. Do vậy nên hạn chế vào phần dư khó hoặc số cụm nhỏ. Nếu không có nhiều bản giống nhau, dùng cặp như gợi ý khởi tạo và bỏ bước dựng mạng lặp.

Sparrow §12 nêu hạn chế lặp cấu trúc của phiên bản trong bài báo. Shadoks có cụm cố định, PackingSolver đã có khối tuần hoàn và cả ghép khác loại [S1, S5, S7]. Chỉ tiêu tôi đề xuất kiểm là khả năng hoàn tất đúng tỷ lệ sau khi phá cụm ở biên. So với đặt lẻ, lặp cùng loại và khối tuần hoàn sẵn có. Nếu độ phủ cao hơn nhưng thiếu loại cuối, loại quy tắc tối đa mật độ khối. Không tuyên bố ghép cặp là mới.

## 5. Đọc nghiên cứu để chọn phần nên đầu tư

| Câu hỏi | Bằng chứng và giới hạn | Quyết định cho A |
|---|---|---|
| Có nên dựng hết vùng cấm? | Hai cách xây NFP [S9–S10] chỉ rõ khó khăn của khe hẹp, nhiều miền và điểm vừa khít. Với $T$ loại, $H$ hướng tuyệt đối, bảng đơn giản có thể cần $O(T^2H^2)$ tổ hợp trước cả chi phí từng cặp | Dùng khoảng cách trực tiếp trước. Lưu theo góc tương đối cho cặp lặp nhiều, quay kết quả về hệ chung. Không làm tròn góc rồi dùng cache như phép chứng minh |
| Có nên dùng ảnh? | Scanline kép [S11] nén các đoạn cùng hàng và cột để tìm kiếm. Lưới 1 mm trên tấm có 9 triệu ô, 0,1 mm có 900 triệu ô trước khi nhân hướng | Chỉ dùng để sinh vị trí thô nếu truy vấn chiếm thời gian. So với lấy mẫu vector cùng ngân sách, kiểm cuối độc lập |
| Khi nào bài toán rời rạc đáng giá? | [S7, S12] cho cách chọn vị trí hoặc tìm chính xác trong mô hình chấm lưới. [S6, S8] cho cách xử lý góc thực bằng phân tách | Nếu chỉ vài mảnh còn tranh chỗ, so chọn ứng viên hữu hạn với đẩy đồng thời. Nếu cần một góc chưa sinh, tăng độ tự do trước khi tăng thời gian giải tổ hợp |
| Có nên học cách sửa? | GeoNest [S13], bảng 4, báo cáo mức tăng so với PackingSolver lần lượt 0,37 điểm phần trăm cho sửa tổng quát, 0,66 cho sinh vùng theo thất bại rồi chọn ngẫu nhiên, 0,73 cho điểm cố định, 0,87 cho GNN. Riêng GNN hơn điểm cố định 0,14 điểm. Đây là thùng tròn, chọn mảnh theo giá trị, 350+300 giây | Thử chẩn đoán mảnh cản trước. Nếu muốn học, so cùng danh sách hành động, cùng bộ sửa và cùng chi phí. Nhãn cần phản ánh xác suất hoàn thành **cả bộ** trong thời gian còn |
| Có nên sinh tọa độ bằng AI? | GFPack++ [S14] có sửa va chạm và hậu xử lý, bảng 2 đo tỷ lệ chồng trung bình. Giá trị in 0,00% không chứng nhận khe 1 mm. [S15] báo cáo mô hình thua Sparrow đã điều chỉnh trên cả 15 trường hợp 8 đa giác trong bài toán hộp tự do | Chưa chọn sinh tọa độ. Có thể dùng làm nguồn khởi tạo nếu có quyền dùng trọng số và thắng đối chứng sau cả thời gian nạp, sửa và kiểm |
| Có cần nhiều tiến trình hay tác tử độc lập? | Một lần tìm đạt trần đã đủ. Các cách tìm khác nhau có thể cùng trượt trên một nhóm trường hợp | Đo tỷ lệ cứu được test mà phương án kia bỏ lỡ. Chỉ phối hợp khi mức bổ sung bù được chi phí giảm thời gian từng cách, sao chép dữ liệu và cạnh tranh CPU |

Nếu cần học chính sách, đối chứng đầu tiên là quy tắc xác định và mô hình bảng đặc trưng nhỏ. Cho cùng ngân sách, dự đoán lợi ích khi chọn dựng lại, phá cụm, sửa một vùng hay dừng dựa trên $U-b$, tỷ lệ nhu cầu còn thiếu, số vị trí khả dụng, mức lặp và thời gian còn. Không chọn theo tên file, mã băm hay nhận diện kích thước để tra đáp án. Mọi bố cục đều tính lại tại chỗ, chạy ngoại tuyến. Không dùng mô hình để quyết định hợp lệ.

## 6. Cách tôi sẽ kiểm chứng trên PC sau khi có phép triển khai

**Đối sánh hai tầng.** Đầu tiên so bốn hệ thống hoàn chỉnh, cùng giao thức vào ra và cùng giới hạn. Nếu có quyền, thêm PackingSolver trực tiếp, Sparrow dải có bù biên và biến thể riêng mạnh nhất của từng bộ giải. Sau đó cố định nghiệm đầu, danh sách đích, bộ kiểm và ngân sách còn để tách tác dụng từng bước. Không tính thời gian sinh nghiệm đầu bằng 0 khi báo kết quả toàn hệ. Báo tách đối thủ dùng để nghiên cứu và đối thủ đủ điều kiện nộp.

1. **Xác minh trước khi đo.** Dùng ví dụ gốc, bộ rỗng, thiếu đỉnh, đảo thứ tự, phản xạ bất đối xứng, thẳng hàng, tâm nằm trong đa giác, hõm vừa đủ, hai đĩa, khoảng cách đỉnh–cạnh, lỗi giữa hai bộ, khe quanh $1-\varepsilon$, mép quanh $\pm\varepsilon$ và hai ví dụ §2.2. Thêm biến đổi bảo toàn như dời hệ tọa độ nguồn và đảo thứ tự loại. Không bắt nghiệm heuristic giống hệt, kiểm tính hợp lệ và các kết luận toán học bất biến. Khi có checker BTC, mọi sai khác đều cần phân loại trước khi tin số.
2. **Chia dữ liệu theo họ hình.** Kiểm nguồn và quyền sử dụng. Gom bản gần trùng, biến đổi tỷ lệ hay số lượng của cùng mẫu vào một nhóm trước khi chia. Dành riêng nhóm khám phá, nhóm chọn tham số và nhóm xác nhận khóa. Nếu dữ liệu chỉ có một vài họ, công khai giới hạn khái quát. Tách bảng thử sức tổng hợp cho đĩa, hình lõm sâu, mảnh mỏng, điều kiện vừa khít, nhiều bản trùng, nhiều đỉnh và phân bố khác huấn luyện. Không trộn trọng số tùy ý vào tổng chính.
3. **Đo chạy thật.** Ghi môi trường PC, bộ biên dịch, phiên bản phụ thuộc, số luồng, bộ nhớ, trạng thái ngoại tuyến, giới hạn và hạt ngẫu nhiên. Chạy từng hệ thống tách biệt, ngẫu nhiên hóa thứ tự ghép cặp. Có thể bắt đầu với 3 hạt chung cho phương án ngẫu nhiên, tăng số lặp khi chênh lệch sát nhiễu. Lặp đo thời gian cho thuật toán xác định. Không chọn lần tốt nhất trong nhiều lượt ngoài 120 giây. Lưu JSON, kết quả kiểm, thời gian từng phần, thời điểm đạt từng $b$, lỗi và bộ nhớ đỉnh. Không dùng kết quả đám mây thay cho máy đích.
4. **Ngân sách.** Đề xuất quan sát tiến trình tại 5, 30, 60 và 120 giây. Ảnh chụp trạng thái trong một lần chạy chỉ mô tả tiến triển, phải chạy riêng khi chính sách phụ thuộc hạn dừng. Một lượt 1.000 test × 120 giây có trần danh nghĩa 33 giờ 20 phút cho một cấu hình chạy nối tiếp, chưa tính bộ điều phối. Dùng mẫu phân tầng cho khám phá rồi dành ngân sách cho các đối thủ thực sự cạnh tranh trên phần khóa.
5. **Đại lượng quyết định.** Báo tổng WA kể cả phạt, tỷ lệ hợp lệ, trễ giờ, trả rỗng, thắng/hòa/thua theo test, thời gian thực trung vị, p95 và tối đa, độ lệch chuẩn giữa hạt, thời điểm đạt nghiệm đầu và số bộ cuối, tỷ lệ khớp cận có bảo chứng. Tính chênh ghép cặp $\Delta=\sum_t A_t(\hat n_{t,\mathrm{mới}}-\hat n_{t,\mathrm{đối\ chứng}})$. Nếu lặp nhiều hạt, so trung bình cặp trên từng đầu vào trước khi cộng. Ước lượng khoảng bất định bằng lấy mẫu lại theo họ hình, tránh xem nhiều hạt là nhiều test độc lập. Báo ảnh hưởng từng họ lớn và kiểm tra bỏ từng họ nếu kết quả bị chi phối.
6. **Quy tắc thay đổi quyết định.** Không chọn bản có lỗi hợp lệ hoặc trễ tái hiện được khi còn lựa chọn sạch. Sửa rồi đo lại. Nếu chỉ một cấu hình thắng tổng trên tập khóa và lợi ích ổn định giữa các nhóm thì ưu tiên nó. Nếu đảo dấu giữa các hạt hoặc phụ thuộc một họ, ghi chưa phân định, giữ cấu hình ít rủi ro hơn để trình diễn. Hòa theo nghĩa BTC thì xét thời gian. Khoảng bất định chứa 0 không tự tạo thành hòa theo quy tắc BTC. Nếu BTC công bố cách tổng hợp khác, tính lại từ hồ sơ từng test.

| Phép bỏ thành phần | Giữ cố định | Dấu hiệu cần đổi hướng |
|---|---|---|
| Cận thô so với cận khe | Cùng trình tìm và quy tắc dừng an toàn | Cận hiếm đổi số nguyên, hoặc tính cận tốn hơn thời gian tiết kiệm |
| Đích cố định so với nén dải | Cùng nhu cầu, chi phí xây dựng, bộ kiểm, tính cả chuyển đổi | Dải thắng WA sau thu hồi cửa sổ, chuyển sang dải làm chính |
| Sửa theo mảnh cản so với sửa ngẫu nhiên, dịch đồng thời so với lần lượt | Cùng điểm xuất phát, số mảnh động và thời gian | Chỉ giảm phạt hoặc chỉ thắng khi bỏ thời gian sinh hành động |
| Góc cạnh so với thêm tinh chỉnh liên tục | Cùng hạt và ngân sách | Chỉ lợi trên ca tổng hợp thì giữ như nhánh hẹp |
| Cụm cứng so với cụm tháo được và đặt lẻ | Cùng nhu cầu, cùng kiểm hình học | Cụm làm tăng mảnh thừa hoặc giảm số bộ, bỏ ràng buộc cụm |
| Chọn ngẫu nhiên, điểm cố định, mô hình nhỏ và mô hình quan hệ nếu có | Cùng bộ sinh hành động, cùng bộ sửa, tính cả suy luận | Có lợi khi biết trước hành động tốt nhất nhưng chính sách thật không thắng, giữ bộ sửa và bỏ chính sách đắt |

## 7. Giá trị dự thi, trách nhiệm và phần việc của đội

**Không suy từ tên tiêu chí rằng phải nhúng AI.** Điều 15 xét mức độ ứng dụng phù hợp cùng chất lượng kỹ thuật. Chưa có bảo đảm phương án không học nhận tối đa điểm, cũng chưa có điều khoản trong A bắt buộc mô hình học. Cách dùng AI khi phát triển và AI nằm trong sản phẩm là hai việc riêng.

| Điều 15 | Điểm | Bằng chứng nên đưa cho giám khảo |
|---|---:|---|
| Sáng tạo | 20 | Cho thấy khâu nào đội tự thiết kế để tăng số bộ, ví dụ chuyển đổi đích và thu hồi cửa sổ hoặc sửa theo nhu cầu còn thiếu. Đối chiếu với tính năng đã có |
| Kỹ thuật & AI | 25 | Chứng minh dữ liệu đi từ hình gốc tới JSON qua kiểm tra lại, đo tác dụng từng phần, nêu đúng phần tự làm trong 24+ giờ |
| Khả thi & ứng dụng | 20 | Người lập sơ đồ thấy số bộ, WA, mức sử dụng, khoảng cách nhỏ nhất và lý do chưa tăng được. Nêu tài nguyên và quy trình kiểm trước khi chuyển sang cắt |
| Sản phẩm & demo | 15 | Mở JSON mới, hiển thị sơ đồ từng mốc, tô theo loại hoặc bộ, phóng to vị trí sát khe, xuất và nhập lại đúng tệp. Có chế độ dừng lấy bản sạch |
| Thuyết trình & phản biện | 10 | Giải thích một trường hợp thắng, một thất bại, phân công và tác động của việc đổi quy tắc |
| AI có trách nhiệm & tuân thủ | 10 | Danh sách nguồn, quyền dùng, công cụ AI và phạm vi, dữ liệu được phép, xử lý ngoại tuyến, minh bạch với người dùng |

WA là diện tích hình học chưa dùng, không trực tiếp là chi phí tiết kiệm, lượng vải có thể tái sử dụng hay phương án cắt công nghiệp sẵn sàng. Hướng sợi, hoa văn, khuyết tật, đường chạy dao và giới hạn của máy cần thông tin riêng. Có thể trình bày phần dư liền khối như thông tin phụ nếu không làm thay đổi mục tiêu. Thiết kế nên tách điều kiện góc, vật cản, nhu cầu và cách tính điểm để tiếp nhận đề phát triển thêm. Không tự thêm các ràng buộc ngành may vào bài hiện tại.

**Đăng ký song song.** Theo A, đội chưa đăng ký. Điều 5–8 quy định 3–5 thành viên với một trưởng nhóm, mỗi người một đội, phải đáp ứng điều kiện sinh viên và các loại trừ. Hạn dự kiến 23:59 giờ Việt Nam ngày 20/12/2026, chấm ý tưởng 21/12, công bố 22/12. Kiểm kênh chính thức trước khi nộp. Mẫu S1 cần tổng quan trong và ngoài nước, vấn đề còn thiếu, điểm khác biệt, kết quả sơ khởi nếu có, tài liệu đã trích, mục tiêu, phương pháp và sản phẩm. Bản này không thay bản khảo sát trong nước cho S1. Nên ghi rõ kết quả nào còn là giả thuyết. Không cần bịa số để điền B3.

**Ranh giới thực hiện.** Điều 8 dự kiến công bố đề chung kết 08:00 ngày 26/12, lập trình từ 09:00 đến 11:00 hôm sau, nộp trước 11:15 ngày 27/12. Điều 12 lại yêu cầu nộp trước khi hết thời gian thi và chốt tag lúc hết giờ. Lập kế hoạch hoàn thành trước mốc sớm hơn, đừng mặc định 15 phút sau được viết tiếp. Kho mới sau công bố đề, BTC có quyền đọc, commit thường xuyên, khuyến nghị ít nhất mỗi 2 giờ. Ít nhất một thành viên có mặt suốt thời gian thi. Hồ sơ có kho và README cài/chạy, tối đa 12 trang slide, video tối đa 3 phút, trình bày 5 phút và hỏi đáp 3 phút.

Điều 9.1 yêu cầu viết mã trong thời gian thi và kế thừa vòng loại. Điều 9.2 cho dùng tài nguyên công khai phù hợp, mã tự viết sẵn chỉ khi công khai trước khai mạc và khai báo đầy đủ, phần đó không tính điểm sáng tạo, kỹ thuật. Điều 22 và 32 khiến việc nộp sản phẩm làm sẵn hoặc khai thiếu nguồn là rủi ro thực chất. **Chưa coi một lớp bọc quanh bộ giải hoàn chỉnh là mặc nhiên được chấp nhận.** Nếu chưa được giải thích, chuẩn bị phương án viết phần điều khiển, thuật toán và kiểm định trong giờ thi, kế thừa ý tưởng đã mô tả và dùng thư viện đúng phạm vi. Không công khai tài sản hay nộp gì trong vòng A.

Lập bảng nguồn theo thành phần, phiên bản, giấy phép, phần sửa, trách nhiệm ghi công, cách phân phối và người giải thích. README ghi PackingSolver và Sparrow là MIT, jagua-rs là MPL-2.0. Kiểm lại từng phụ thuộc và điều khoản cụ thể khi chọn bản. Không suy từ giấy phép gốc sang toàn bộ gói hay quyền dự thi. Điều 10–11 yêu cầu khai công cụ AI, tên, mục đích và phạm vi, hiểu và kiểm lại nội dung, không đưa dữ liệu cá nhân người khác hay bí mật chưa được phép ra công cụ ngoài. Ghi cả hỗ trợ nghiên cứu và soạn thảo nếu dùng vào hồ sơ. Không truy cập mạng khi chạy, không nhận diện test để trả đáp án dựng sẵn. Điều 19–23 còn phân biệt quyền đối với sản phẩm, tài nguyên ngoài và quyền truyền thông. Các nhận xét ở đây là cách đọc thể lệ được cấp.

## 8. Sáu nguyên tắc được chuyển thành quyết định

1. Nếu một cách xếp hạng hành động thất bại, kiểm tra riêng bộ sinh vị trí và bộ sửa.
2. Đánh giá giá trị tích hợp bằng tác động lên nhu cầu, tính hợp lệ và thời gian. Ghi công đầy đủ, không đòi từng thành phần phải chưa từng xuất hiện.
3. Nếu đối chứng thắng, thử dùng trực tiếp trong giới hạn cho phép, dùng làm nguồn nghiệm, hoặc học cơ chế và đối chiếu phần tự làm.
4. Sau mỗi lần chuyển hướng, trở lại bản đặt tuần tự, mô hình đích, cận, xử lý hình tròn và trường hợp vừa khít. Khi xem B, dùng cùng cách rà lại các thành phần của thiết kế ban đầu.
5. Vòng A là khám phá. Sau đó mới kiểm chứng trên dữ liệu tách biệt. Nếu công bố khoa học, cần thêm rà soát tính mới, tái lập và tính khái quát.
6. Tạm gác thành phần không tạo lợi ích trên chỉ số cuối khi đã có đối chứng công bằng. Mở lại khi xác định được nhóm thất bại cụ thể hoặc thay đổi giả thiết có thể kiểm tra.

## 9. Bảng nguồn và giới hạn kiểm chứng

Mốc đọc 17/12/2026. Đoạn đề được đếm theo thứ tự phần tử đoạn trong `word/document.xml` của DOCX, kể cả đoạn trống, bắt đầu từ 1. Các đường dẫn tới nhánh phần mềm có thể đổi. Ký hiệu nguồn bên dưới chỉ mức đã xem, không hàm ý tái lập kết quả.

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
| S11 · [Coordinate descent heuristics for the irregular strip packing problem of rasterized shapes](https://arxiv.org/abs/2104.04525) | Bản văn arXiv, §§2, 4–5 và mô tả double scanline | Tìm kiếm gần đúng trên raster, không thay hình học cuối |
| S12 · [A parallel branch-and-bound-and-check algorithm for nesting](https://doi.org/10.1016/j.cor.2026.107535) và [A Study in Pairwise Clustering for Bi-dimensional Irregular Strip Packing Using the Dotted Board Model](https://doi.org/10.1016/j.ifacol.2018.08.297) | Bài đầu đọc tóm tắt và phần giới thiệu hiện được. Bài sau chỉ đọc tóm tắt | Mô hình điểm rời rạc và hạn chế ghép đôi. Không ngoại suy sang tối ưu liên tục |
| S13 · Du và cộng sự, [GeoNest: Learning to Select Failure-Aware Neighborhoods for the Irregular Knapsack Problem in a Circular Container](https://arxiv.org/abs/2609.38863) | Bản văn arXiv, tạo hành động, sửa có cố định mảnh, Experiments, Tables 3–5 | Tiền lệ sát về chẩn đoán thất bại và tách phần học. Dữ liệu, mục tiêu và thời gian khác |
| S14 · Xue và cộng sự, [GFPack++: Attention-Driven Gradient Fields for Optimizing 2D Irregular Packing](https://openaccess.thecvf.com/content/ICCV2025/papers/Xue_GFPack_Attention-Driven_Gradient_Fields_for_Optimizing_2D_Irregular_Packing_ICCV_2025_paper.pdf) | ICCV 2025, PDF, mô hình dải, hiệu chỉnh va chạm, Bảng 1–2 | Có dữ liệu may mặc, nhưng tiêu chí trung bình khác kiểm khe từng cặp |
| S15 · [Geometry-Aware Reinforcement Learning for 2D Irregular Nesting](https://arxiv.org/abs/2606.10611) | Bản văn arXiv, §§1, 6.1–6.2 và Appendix B về đối chứng | Bài toán bao tự do, nhóm 4 và 8 đa giác. Không kết luận chung về học tăng cường |

**Chốt vòng A.** Giữ mục tiêu số bộ và khâu kiểm tra độc lập làm mốc so sánh. Ưu tiên sửa để vượt ngưỡng kế tiếp, cho phép đối chứng đơn giản hoặc bộ giải có sẵn thay thế khi đủ bằng chứng. Các thay đổi lập trường sau khi đọc B sẽ được ghi trong báo cáo khác.

