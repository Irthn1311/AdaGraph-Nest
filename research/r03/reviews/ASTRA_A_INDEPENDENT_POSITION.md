# ASTRA A · Quan điểm độc lập về tối ưu sơ đồ cắt vải

**Chốt ngày 17/12/2026, giờ Việt Nam · Trước khi xem B/C · Bản dùng để đối chiếu về sau**

## 1. Quyết định

**Tôi chọn giải bài toán “thêm được một bộ nữa không?” trên tấm cố định.** Đầu tiên, dựng nhanh một sơ đồ hợp lệ. Sau đó cho phép dịch và xoay lại cả những mảnh đã xếp để nhận đủ số lượng của mục tiêu tiếp theo. Luôn giữ riêng bản JSON tốt nhất đã kiểm. Tôi sẽ thử một bộ giải khả thi có sẵn làm đối chứng mạnh ngay từ đầu.

Lý do là một đường cắt gọn hơn 30 mm có thể không đổi điểm, còn dời được một mảnh đang chặn vị trí cuối cùng có thể thu về diện tích của **cả bộ**. Chưa có bằng chứng rằng bước sửa này đáng chi phí trên dữ liệu thi. Vì vậy phương án đơn giản đứng thứ hai cũng là phương án tôi sẽ xây trước.

| Hạng dự kiến theo khả năng giảm tổng WA | Phương án | Lý do chọn và tình huống có thể thắng |
|---|---|---|
| **1** | **P1. Dựng nhanh, sau đó giải khả thi với đúng số bản sao trên một tấm** | Khai thác được khoảng trống xuyên qua ranh giới các bộ. Dự kiến mạnh khi chỉ còn thiếu một vài mảnh nhưng phải xê dịch hàng xóm. |
| **2** | **P2. Dựng tham lam nhiều lần, thử lặp một mẫu nhỏ và lấp phần cuối** | Ít thành phần, dễ kiểm, có thể thắng tuyệt đối khi chạm cận sớm, số bản sao lớn hoặc chi phí khởi động cao. Là sản phẩm tối thiểu có thể đứng riêng. |
| **3** | **P3. Chọn đồng thời các vị trí sửa bằng quy hoạch nguyên trong vùng nhỏ** | Đáng nghiên cứu khi nhiều loại cùng tranh một số hốc. Có thể thua vì không sinh được vị trí đúng hoặc vì tốn thời gian lập mô hình. |

Không gộp cả ba mặc định. So P1 với **P2 dùng trọn thời gian** và một bộ giải ngoài đã chuyển đúng mục tiêu. Chỉ thêm P3 khi phân tích thất bại cho thấy chọn tổ hợp vị trí là nút thắt. Chưa có lý do bắt buộc dùng đồ thị, học máy, RL hay nhiều tác tử.

**Phạm vi độc lập.** Đã đọc tuần tự năm tệp Markdown trong `A_NEUTRAL_CONTEXT.zip`, kiểm SHA-256 và kích thước từng tệp theo manifest, rồi mở các nguồn công khai. Có tiếp xúc với danh mục gợi ý và mục tiêu trong A. Không tra tên dự án, kho mã của đội, thiết kế cũ, pilot, B hoặc C. Không thấy tài liệu riêng nào khác về lời giải của đội. Các kho được đọc là nguồn dữ liệu của BTC và thư viện/công trình bên ngoài. Không viết solver, chạy checker, gửi bài hay tạo số benchmark. Các thứ hạng trên là dự đoán trước khi có bằng chứng.

## 2. Có hai cách chấm cần phân biệt

**Phát hiện có thể thay đổi quyết định thi.** Đề chính thức [T1] quy định thứ hạng theo diện tích thừa. Thể lệ [T2] lại ghi vòng loại chấm ý tưởng sơ bộ, chọn tối đa 10 đội và quy định bảng điểm giám khảo. Đề có đoạn cho biết sẽ dùng bộ test để chấm sau khi vào chung kết. Chưa thấy công thức quy đổi WA sang điểm giám khảo trong các phần đã đọc. Tôi sẽ trình bày cả hiệu quả bộ giải và phần đóng góp có thể kiểm chứng của đội, không tuyên bố thắng WA là chắc chắn thắng giải.

| Câu hỏi | Điều đã kiểm từ nguồn gốc | Hệ quả |
|---|---|---|
| Vòng loại cần gì? | [T2] Điều 7–8 có đề cương nghiên cứu. Lịch **dự kiến** kết thúc đăng ký 20/12/2026 lúc 23:59 giờ VN, chấm sơ bộ 21/12, công bố danh sách 22/12. [T1] yêu cầu chung kết kế thừa và phát triển thêm. | Ưu tiên giải thích mục tiêu, tính khả thi, đối chứng và cách chứng minh cải thiện. Chưa suy ra chính xác mọi tệp cần nộp vòng loại từ các điều này. |
| BGK đánh giá gì? | [T2] Điều 15–16 phân 20 điểm sáng tạo, 25 kỹ thuật và AI, 20 khả thi và giá trị ứng dụng, 15 sản phẩm và demo, 10 thuyết trình và phản biện, 10 AI có trách nhiệm và tuân thủ. Lấy trung bình BGK, làm tròn hai chữ số, hòa ưu tiên tiêu chí 2, 1, 6 rồi Trưởng BGK. | Không có căn cứ cộng 25 điểm riêng cho việc dùng AI. Một demo nên cho thấy bộ vừa được thêm, vị trí đã đổi, khe nhỏ nhất, WA và thời gian. |
| Được dùng gì trong chung kết? | Điều 2, 9, 22 quy định làm trong 24+ giờ, kho mới sau công bố đề, cấp BTC quyền đọc, commit thường xuyên. Cho dùng thư viện, framework, mô hình, API công khai và mã mở có giấy phép phù hợp. Mã đội viết sẵn phải công khai trước khai mạc và khai báo đầy đủ, phần đó không được tính điểm sáng tạo, kỹ thuật. | Tách rõ phụ thuộc, mã có sẵn, phần viết mới và bằng chứng thời điểm. Cần xác nhận cách áp dụng đồng thời quy định viết trong giờ thi và kế thừa vòng loại, nhất là khi nhúng nguyên solver. Không tự động công khai bất cứ mã nào. |
| AI, dữ liệu, nộp bài | Điều 10–12 yêu cầu khai tên, phạm vi và mục đích dùng AI theo mẫu, đội hiểu và chịu trách nhiệm. Có quy định về nguồn dữ liệu, giấy phép, bảo mật. Với phần thi 24+ giờ có kho mã, README, slide tối đa 12 trang, video tối đa 3 phút và tag đúng hạn. | Ghi cả hỗ trợ khảo sát/soạn thảo nếu sử dụng. Lưu nguồn, phiên bản, giấy phép. Ưu tiên dữ liệu BTC và dữ liệu tự sinh. Quyền dùng công cụ khi phát triển không thay đổi lệnh cấm mạng lúc chạy [T1]. |

### Hợp đồng kỹ thuật

| Thành phần | Điều kiện theo [T1] và việc còn mở |
|---|---|
| Đầu vào | JSON, tấm 6000 × 1500 mm. Tối đa 30 loại, **40 mảnh trong một bộ**, không có trần 40 mảnh cho cả tấm. Mỗi loại có id và quantity. Đa giác đơn CCW, diện tích dương, không lỗ, 3–256 đỉnh, có thể lõm, cho phép thẳng hàng, hai đỉnh kề khác nhau, tối đa 6 số lẻ. Hoặc đĩa tròn bán kính nguyên ≥ 1 mm. |
| Tư thế | Tịnh tiến, xoay tùy ý trong một vòng, không lật, không co giãn. Hai loại là ảnh gương vẫn có định danh riêng. Mọi cặp kể cả cùng bộ phải cách ≥ 1 mm theo khoảng cách Euclid giữa hai miền kín. Được chạm tường và được lồng vào hõm nếu đủ khe. |
| Đầu ra | Một đối tượng JSON có mảng `placements`. Mỗi dòng dữ liệu có `set_id` nguyên, `piece_id`, và `vertices` đủ đỉnh đúng thứ tự hoặc `center`. Gán 1 đến n theo ví dụ. Mảng rỗng hợp lệ. Gốc trái dưới, y hướng lên. |
| Kiểm số | Double, ε = 10⁻⁶ mm. Hồi khớp phép quay thuận từ trung bình đỉnh, từng sai lệch ≤ ε. Kiểm **hình đã khớp** trong biên nới ε và khe ≥ 1 − ε. Đề khuyên in ít nhất 9 chữ số sau dấu thập phân và để dư an toàn. |
| Thời gian và lỗi | Trên 120 giây/test hoặc test không hợp lệ nhận 9.000.000 mm² thừa. Đề cũng mô tả trừ các bộ vi phạm, nhưng còn cảnh báo một lỗi khe có thể làm n về 0. [T3] xác nhận định dạng, chưa giải quyết mâu thuẫn. Đánh giá bảo thủ mọi đầu ra lỗi như mất cả test. Ghi riêng kết quả thực của checker khi có. |
| Môi trường | Không mạng khi chạy, không nhận dạng test để trả mẫu dựng sẵn. Được dùng biểu diễn nội bộ và thư viện hình học. Chưa rõ đo CPU hay thời gian thực, tổng hợp thời gian khi hòa, khởi động/I/O, giới hạn JSON, RAM, luồng, GPU, môi trường biên dịch, phiên bản checker và yêu cầu phát triển thêm. |
| Dữ liệu công khai | [T1,T4] cùng nêu 1.000 file, 6–16 loại, 4–96 đỉnh. Đề ghi 8–40 mảnh, README ghi 9–40 và mô tả polygon. Chưa kiểm kê file. Không loại đĩa, số đỉnh lớn hay trường hợp khác họ khỏi thiết kế. |

## 3. Mô hình và điều thực sự đem lại điểm

Gọi $S_i$ là miền của loại $i$, $a_i$ là diện tích thật, $q_i$ là nhu cầu nguyên dương, $D=[0,L]\times[0,W]$. Đặt $A=\sum_i q_i a_i$, $Q=\sum_i q_i$. Với mục tiêu $k$, mỗi bản sao $j=1,\ldots,kq_i$ có miền $X_{ij}=R_{\theta_{ij}} S_i+t_{ij}$, $R_{\theta}\in SO(2)$. Đĩa chỉ cần tâm. Bài toán là

$$
\max_{k\in\mathbb Z_{\ge 0},\,R,\,t} k\quad
\text{với } X_{ij}\subseteq D,\qquad
\operatorname{dist}(X_{ij},X_{hl})\ge g=1
\quad\forall (i,j)\ne(h,l).
$$

**Không gian tìm kiếm không cần nhãn bộ.** Theo định nghĩa bộ của đề, với tập đã hợp lệ về hình học có $c_i$ bản sao, số bộ trích được chính xác là $b=\min_i\lfloor c_i/q_i\rfloor$. Giữ $bq_i$ bản mỗi loại, chia thành b nhóm, mỗi nhóm nhận đúng $q_i$ bản. Xóa không tạo va chạm. Chiều ngược lại, bộ nhiều hơn b sẽ thiếu ít nhất một loại. Đây cũng là cách cứu một trạng thái dở, miễn đã loại hết vi phạm hình học trước khi đếm.

Ví dụ $q=(2,1)$, $c=(10,1)$ chỉ cho một bộ, trong khi $(6,3)$ cho ba dù ít mảnh hơn. Nếu đã cố định k và đặt **đủ** $kq_i$ ngay từ đầu, mọi nghiệm khả thi đều đúng tỷ lệ. Khi đó phạt mất cân bằng theo số lượng là hằng số. Cần chứng minh riêng ích lợi của thông tin loại trong khâu chọn mảnh di chuyển.

Với test t, đặt $b_t=0$ nếu mất test, còn lại là số bộ hợp lệ được ghi nhận. Mục tiêu kỹ thuật là

$$
\min\sum_t WA_t=9\,000\,000 T-\sum_t A_t b_t.
$$

Chênh **tổng** dưới 0,01 mm² mới sang so thời gian. Tăng hai bộ ở test có $A=100\,000$ nhưng mất một bộ tại $A=500\,000$ làm tổng WA **tệ hơn 300.000 mm²**. Tỷ lệ sử dụng trung bình trên cùng tập test, tính cả lỗi bằng 0, tương đương vì tấm đồng cỡ. Mật độ trên dải đã cắt ngắn hoặc diện tích các mảnh chưa đủ bộ thì không tương đương. Nếu đang có b bộ và liều xuất b+1 với xác suất mất trắng p, kỳ vọng chỉ hơn giữ b khi $p<1/(b+1)$, giả sử hai kết cục đó. Đây là lý do giữ bản hợp lệ, không phải cách cho phép bỏ kiểm tra.

### 3.1. Cận trên với khe cắt và tường được chạm

Đây là suy luận toán học, chưa đo số test mà cận giúp dừng sớm. Gọi $B_r$ là đĩa bán kính $r=g/2$, $F_i(r)=|S_i\oplus B_r|$. Hai mảnh giãn mỗi bên nửa khe không chồng phần trong và đều nằm trong $D\oplus B_r$. Có thể lập luận với bán kính nhỏ hơn r rồi lấy giới hạn để xử lý tiếp xúc. Do đó

$$
U_0=\left\lfloor LW/A\right\rfloor,\qquad
U_F=\left\lfloor
\frac{LW+2r(L+W)+\pi r^2}{\sum_i q_i F_i(r)}
\right\rfloor,\qquad k\le\min(U_0,U_F).
$$

Tử số là diện tích tấm nới tròn bốn góc. Chia **diện tích tấm gốc** cho diện tích đã giãn là sai. Một mảnh chữ nhật đúng bằng tấm vẫn xếp được một bản, phép chia sai trả về 0.

**Cận rẻ tôi chọn.** Chỉ cần diện tích thật và chu vi bao lồi $p_i=\operatorname{per}(\operatorname{conv} S_i)$. Thay $F_i$ trong mẫu bằng

$$
H_i(r)=a_i+r p_i+\pi r^2\le F_i(r).
$$

Với hình lồi, kể cả đĩa, đây là đẳng thức. Với hình lõm, công thức vẫn cho cận dưới nhờ tính liên thông. Chứng minh ngắn như sau.

1. Cộng Minkowski một đoạn dài d vào miền compact liên thông K. Trên mỗi lát song song với đoạn có giao K, chiều dài tăng ít nhất d vì từ điểm ngoài cùng còn kéo được thêm d. Hình chiếu vuông góc là một khoảng do K liên thông, có cùng độ dài với hình chiếu của bao lồi.
2. Tích phân theo lát cho thấy diện tích tăng ít nhất bằng mức tăng của bao lồi khi cộng cùng đoạn. Sau mỗi bước K vẫn liên thông và lấy bao lồi giao hoán với cộng đoạn. Cộng dồn bất đẳng thức cho hữu hạn đoạn.
3. Đa giác đều có số cạnh chẵn là tổng các đoạn tới phép tịnh tiến, vì mỗi cặp cạnh song song đối nhau tương ứng một đoạn sinh. Cho các đa giác này nội tiếp đĩa và tiến dần tới đĩa. Mức tăng diện tích bao lồi tiến tới $r p_i+\pi r^2$ theo các dải cạnh và các quạt góc ngoài. Miền giãn bằng đĩa chứa mọi miền giãn nội tiếp, nên $F_i(r)\ge H_i(r)$. Đặt $U_H$ bằng công thức $U_F$ khi thay $F_i$ bằng $H_i$. Khi đó $k\le\min(U_0,U_H)$.

Một cận dưới khác là $(\sqrt{a_i}+r\sqrt{\pi})^2$ theo Brunn–Minkowski [M1]. Cận H ít nhất mạnh bằng nhờ bất đẳng thức đẳng chu trên bao lồi. Không tuyên bố đây là định lý mới. **Không thay** $p_i$ bằng chu vi răng cưa của đa giác lõm, các dải trong khe hẹp có thể chồng lên nhau. Cũng không thay $a_i$ bằng diện tích bao lồi vì các mảnh được lồng hõm.

**Ví dụ kiểm tay.** Một bộ gồm một hình vuông cạnh 1500. Cận diện tích cho 4. Bốn hình đã giãn cần $4(1500^2+3000+\pi/4)$, vượt $9\,000\,000+7500+\pi/4$. Cận mới cho 3 và xếp ba hình thành hàng là chứng cứ đạt 3. Đây là ví dụ giải tích, không phải test thực nghiệm.

**Ranh giới chứng minh.** Công thức trên dành cho luật hình học lý tưởng. Để không cắt nhầm nghiệm được dung sai đề chấp nhận, dùng $D_\varepsilon$ kích thước $L+2\varepsilon,W+2\varepsilon$ trong cả hai cận và $r=(g-\varepsilon)/2$ trong cận khe. Làm tròn tử lên, mẫu xuống bằng số học khoảng trước khi lấy sàn. Nếu chưa kiểm soát sai số, chỉ dùng để ưu tiên mục tiêu. Hình ngoài xấp xỉ giúp dựng an toàn nhưng lấy diện tích của nó làm mẫu có thể loại nhầm nghiệm. Hình trong hoặc diện tích có cận dưới đã chứng minh mới phù hợp để chặn trên k. Tương tự, không dùng khe an toàn lớn hơn g để tuyên bố vô nghiệm.

### 3.2. Lịch mục tiêu

Nếu k khả thi, mọi số nhỏ hơn đều khả thi do xóa bớt. Thất bại có hạn giờ chỉ cho trạng thái **chưa biết**. Không hạ cận trên bằng tìm kiếm nhị phân trên kết quả heuristic. Có thể loại ngay mục tiêu dương nếu một loại bắt buộc không thể lọt tấm, chẳng hạn đường kính đĩa vượt W hoặc bề rộng nhỏ nhất của bao lồi vượt W, có xét dung sai. Qua được điều kiện cần vẫn chưa đủ. Ví dụ, hình chữ nhật 1600 × 1400 được lưu nghiêng 45° so với trục. Hộp bao theo cả hai trục khi ấy rộng khoảng 2121 mm. Thử thêm bội 90° vẫn thất bại, còn xoay −45° thì đặt vừa.

Mục tiêu k cũng tương đương chiều dài dải ngắn nhất $\ell^*(k)\le L$ khi giữ W, đúng nhu cầu và khe. Một sơ đồ dải hợp lệ ngắn hơn L chứng minh khả thi. Dải heuristic dài hơn không chứng minh bất khả thi. Đây là cầu nối để kiểm tra các solver dải một cách công bằng.

## 4. Kiến trúc đề xuất

### P1 · Giữ bản hợp lệ và thử đúng số bản sao

Một bộ điều phối, một giao diện cho các cách dựng/sửa, một đường xuất kết quả. Giao diện tìm kiếm chỉ trả **ứng viên**. Phần kiểm tra có thể bác cả ứng viên do bộ giải ngoài tự đánh dấu khả thi.

```mermaid
flowchart TD
    A["JSON gốc và đồng hồ"] --> B["Chuẩn hóa, tính cận"]
    B --> C["Dựng nhanh nhiều thứ tự"]
    C --> D["Trích đủ bộ và gán nhãn"]
    D --> E{"JSON đọc lại đạt kiểm tra?"}
    E -->|Có và tốt hơn| F["Giữ bản hợp lệ tốt nhất"]
    E -->|Không| G{"Còn thời gian thử?"}
    F --> G
    G -->|Còn và chưa chạm cận| H["Chọn k và tạo đủ k bộ"]
    H --> I["Dời, xoay, phá cụm và sửa"]
    I --> D
    G -->|Dừng| J["Xuất bản đã giữ"]
```

**Hợp đồng dữ liệu.** Lưu nguyên mảng đỉnh, id, bán kính và nhu cầu. Tính song song bản tìm kiếm đã đưa về gần gốc, tư thế gắn với một mốc cụ thể, hộp bao, bao lồi, cạnh dài và các hướng ứng viên. Mọi chuyển đổi mốc và góc có phép ngược rõ ràng. Trạng thái làm việc được phép sai, bản đã giữ phải là chuỗi JSON bất biến đã kiểm sau làm tròn. Khởi tạo bằng `{"placements":[]}`. Không xuất log vào luồng JSON.

**Trình tự quyết định đề xuất, chưa hiệu chỉnh.**

1. Bắt đầu đồng hồ ngay khi vào chương trình. Tính cận rẻ. Dùng P2 với một số thứ tự để lấy b sớm. Lưu cả phương án hình học khác nhau có cùng b để khởi động lần sửa tiếp theo.
2. Nếu b nhỏ hơn nhiều so với cận và có một mẫu ngắn, nhảy theo **số lần thật sự lặp vừa** hoặc theo một bố trí tham lam nhiều bộ. Không lần lượt thử hàng nghìn giá trị k. Nếu một bước nhảy tới k thất bại, thử lại ở giữa b và k để nhanh có bản tốt hơn nhưng vẫn cho phép xét lại k. Khi đã gần ngưỡng, ưu tiên $k=b+1$. Nếu b bằng 0, luôn dành một lần tìm trực tiếp k bằng 1 khi chưa chứng minh vô nghiệm.
3. Tạo $kq_i$ bản mỗi loại. Một nhánh giữ tư thế cũ, đưa các bản thiếu vào vị trí ít vi phạm. Nhánh khác xáo lại thứ tự, dựng từ đầu hoặc dựng trên dải dài hơn rồi thu về L. Có đủ bản sao ngay cả khi ban đầu chúng chồng nhau. Không cố định vĩnh viễn các bộ cũ.
4. Dùng chỉ mục không gian để tìm cặp gần. Ưu tiên mảnh vi phạm dai dẳng. Thử các vị trí sát biên, trượt theo cạnh, căn cạnh dài song song hoặc ngược hướng, lấy mẫu toàn tấm và tinh chỉnh $x,y,\theta$ quanh vài ứng viên tốt. Đĩa bỏ biến góc. Nếu đình trệ, tăng trọng số cặp lặp lại lỗi, di chuyển cả cụm nhỏ hoặc đổi khởi tạo. Giới hạn thời gian từng lần sửa.
5. Với trạng thái chưa hợp lệ, trước hết bỏ mảnh ra ngoài và giải quyết từng cặp xung đột bằng xóa một đầu mút, ưu tiên giữ đủ các loại đang thiếu. Có thể thử vài thứ tự xóa. Sau đó mới trích theo b và kiểm lại. Xóa tham lam chỉ bảo đảm một tập con khi đã xử lý hết vi phạm, không bảo đảm số bộ lớn nhất.
6. Cập nhật b chỉ khi bản in ra qua kiểm tra. Khi đạt cận được chứng minh thì dừng. Nếu không, đổi khởi tạo, thử tiếp $b+1$ hoặc dành một lượt dựng mới khi có dấu hiệu bố trí cũ bị khóa. Trả bản đã kiểm trước hạn. Khi bằng b, ưu tiên biên an toàn cho bản lưu và giữ bố trí có khoảng trống hữu dụng cho tìm kiếm.

**Hàm dẫn đường.** Với cặp rời nhau, dùng phần thiếu khe $[g_s-d]_+^2$ với $g_s$ là khe tìm kiếm. Nếu giao sâu, khoảng cách giữa hai miền luôn bằng 0 nên công thức này bị phẳng. Cần thêm độ xuyên ước lượng, chẳng hạn độ chồng của các đĩa nội tiếp hoặc mức dịch để tách các thành phần lồi. Phạt riêng phần nhô tường, tăng trọng số cặp kẹt. Các đĩa nội tiếp có thể bỏ sót va chạm ở mũi nhọn. Kể cả khi phạt bằng 0, con đường duy nhất vào bản lưu vẫn là kiểm hình thật.

**Định thời.** Điểm xuất phát để thử là khoảng 10% ngân sách tìm kiếm cho dựng nhanh, phần còn lại chia thành các lượt sửa có thể ngắt và khởi tạo lại. Đây là lựa chọn thử nghiệm. Tính hạn mềm bằng 120 giây trừ dự phòng cho lần kiểm cuối, tuần tự hóa, ghi dữ liệu và dao động của máy. Đo các phần đó theo số đỉnh đầu ra, dùng mốc đuôi cao cộng biên, luôn có bản đã tuần tự hóa. Chỉ khởi chạy bộ giải phụ nếu có thể dừng nó, kể cả tiền xử lý. Với đĩa rất nhỏ hay đa giác diện tích nhỏ, $kQ$ và chính kích thước JSON có thể là nút thắt. Không cấp phát trước $U_0 Q$ ô. Dựng và kiểm theo lô, vẫn phải tính mọi cặp liên lô có thể gần nhau.

### P2 · Đối thủ đơn giản có thể thắng

**Hai biến thể độc lập.** P2a xếp xen kẽ nhiều bộ. Với mỗi mục tiêu k, không nhận quá $kq_i$ mảnh loại i. Nếu dựng tăng dần, thử đưa nhu cầu của một hoặc hai bộ kế tiếp vào hàng đợi và lưu bản đã đủ bộ ngay khi có thể. Thử thứ tự theo diện tích, cạnh dài và độ khó lọt theo bề rộng, có đảo thứ tự khi ngang nhau. Chọn một số hướng trục và hướng căn cạnh bao lồi, luôn xét thêm hướng quay 180° với mảnh bất đối xứng. Với mỗi hướng, tìm vị trí bằng tiếp xúc với tường/mảnh hoặc lấy mẫu rồi trượt. So tiêu chí trái dưới thuần với ưu tiên giảm hoành độ xa nhất, sau đó giảm khe vụn. Khi kẹt, thử hướng tự do và xây lại theo thứ tự rút từ sơ đồ trước. Có thể chạy hết giờ mà không cần hàm phạt.

P2b dựng một mẫu chứa h bộ, bắt đầu với h bằng 1 hoặc 2. Nếu mẫu hợp lệ chiếm chiều dài s và nằm trong chiều rộng W, đặt các mẫu liên tiếp cách nhau một khe cho số bộ bảo đảm về mặt hình học

$$
b_{\rm rep}=h\left\lfloor\frac{L+g}{s+g}\right\rfloor .
$$

Chỉ có khoảng cách **giữa** mẫu. Thử thêm mẫu xen đầu đuôi bằng quay 180°, không phản chiếu. Nếu giảm bước lặp dưới $s+g$, phải kiểm tra tất cả cặp bản dịch có thể tương tác, kể cả mẫu không kề nhau. Tháo ranh giới ở đuôi và xếp lẻ phần còn lại. Kiểm cả bản cuối sau khi in.

**Biến thể đáng thử nếu các bộ hay bị thiếu cùng một loại.** Cho phép các khối không đủ bộ. Khối j có chiều dài $s_j$ và vector số lượng $v_{ij}$, nằm trọn W. Chọn số lần lặp nguyên $z_j\ge0$ để tối đa k với

$$
\sum_j (s_j+g)z_j\le L+g,\qquad
\sum_j v_{ij}z_j\ge kq_i\quad\forall i.
$$

Có thể ghép các khối theo chiều dài rồi bỏ mảnh dư. Đây là một bài toán nguyên nhỏ **trên thư viện mẫu đã dựng**, có thể bắt đầu bằng duyệt hai mẫu. Ví dụ $q=(1,1)$, hai mẫu $(2,0)$ và $(0,2)$ ghép vừa sẽ cho hai bộ dù từng mẫu cho 0. Hạn chế là các đường chia thẳng làm mất cơ hội đan xen. Không gọi nghiệm tối ưu trên thư viện là tối ưu toàn tấm. Đối chứng bắt buộc là cho P2a cùng thời gian chuẩn bị mẫu.

### P3 · Sửa đồng thời một số vị trí

Khi kẹt ở k, giữ cố định phần lớn tấm. Chọn vùng quanh các tư thế suýt chèn được của loại còn thiếu. Thả một số mảnh cản trở, giữ cả tư thế gốc trong danh sách ứng viên. Với mỗi loại i, sinh tập $P_i$ gồm tư thế đã qua kiểm tường và kiểm với phần cố định. Gọi $f_i$ là số mảnh cố định. Chọn biến nhị phân $x_p$ cho từng vị trí.

$$
\sum_{p\in P_i}x_p=kq_i-f_i,\qquad
x_p+x_u\le1\quad\text{khi hai tư thế vi phạm khe}.
$$

Nếu sinh tư thế theo từng bản sao vật lý, thêm ràng buộc một tư thế cho một bản sao. Nếu các bản cùng loại hoán đổi tự do, chỉ cần chỉ tiêu theo loại và xung đột hình học. Cho phép nhiều vùng rời cùng sửa để tránh khóa một loại ở sai chỗ. Nếu $f_i>kq_i$, trước hết phải thả bớt. Hết giờ hoặc không có tổ hợp chỉ nói về vùng và tập ứng viên. Có thể tinh chỉnh liên tục sau chọn rồi kiểm lại.

**Giả thuyết nghiên cứu cụ thể.** Đếm số vị trí khả dụng phân biệt sau khi gộp các tư thế gần trùng, chia cho số bản còn thiếu của từng loại. Ưu tiên sửa quanh loại có ít lựa chọn tương đối và chọn vùng giải phóng chỗ cho nhiều loại cùng lúc. Tín hiệu có thể sai khi các vị trí loại này đều dùng chung một hốc, hoặc do bộ sinh lấy mẫu thiên lệch. So trực tiếp với ít vị trí tuyệt đối, diện tích lớn nhất, số vật cản ít nhất và chọn ngẫu nhiên cùng kích thước vùng. Nếu chỉ thắng vì sinh nhiều vị trí hơn, bác bỏ giải thích theo nhu cầu.

## 5. Kiểm hợp lệ độc lập với tìm kiếm

| Lớp | Cách xử lý và lỗi cần bắt |
|---|---|
| Lọc nhanh | Hộp bao trục tọa độ nới đủ khe, lưới không gian hoặc cây hộp. Không bỏ cặp chỉ vì hai hộp chưa chạm. Ghi lại định danh cặp có khe nhỏ nhất. |
| Đa giác với đa giác | Kiểm giao đoạn kể cả tiếp xúc, cạnh thẳng hàng và chứa nhau. Nếu rời, lấy cực tiểu khoảng cách đoạn–đoạn. Chỉ kiểm đỉnh–đỉnh sẽ bỏ sót hai cạnh dài song song lệch đầu. Chỉ kiểm giao cạnh sẽ bỏ sót mảnh nằm trọn trong mảnh khác. |
| Đĩa | Hai đĩa cần khoảng cách tâm ≥ tổng bán kính + g. Đĩa với đa giác cần khoảng cách từ tâm đến **miền kín** ≥ bán kính + g. Tâm trong đa giác cho khoảng cách 0. Kiểm tường theo tâm ± bán kính. Đa giác nội tiếp đĩa có thể cho dương tính giả. Đa giác ngoại tiếp dùng cho dựng có thể bỏ lỡ nghiệm sát tường. |
| Hồi khớp | Tạo lại đỉnh từ dữ liệu gốc bằng một phép quay thuận và tịnh tiến, không tích lũy biến đổi qua nhiều vòng. In 10–12 chữ số lẻ như lựa chọn ban đầu, đọc lại, kiểm số hữu hạn, id, thứ tự, số lượng và lỗi từng đỉnh. Kiểm tường, khe trên hình đã hồi khớp. |
| Gần suy biến | Dùng dấu định hướng bền số khi cần [M3], tính lại cặp sát ngưỡng với độ chính xác cao hơn và mô phỏng double của checker. Tăng độ chính xác không sửa sai quy ước mốc hay sai thứ tự đỉnh. Tách bản tìm kiếm đã giản lược khỏi bản gốc có cả đỉnh thẳng hàng. |

Cụ thể, xem tọa độ là số phức. Với $p'_j=p_j-\bar p$, $u'_j=u_j-\bar u$ từ đỉnh gốc và đỉnh in lại, đặt $z=\sum_j u'_j\overline{p'_j}$. Khi $z\ne0$, phép quay khớp là $z/|z|$ và đỉnh kiểm là $\bar u+(z/|z|)p'_j$. Trong phép lấy tâm, $\bar p$ và $\bar u$ là trung bình các đỉnh. Trong tổng, $\overline{p'_j}$ là liên hợp phức. Từ chối trường hợp không xác định. Đây là cách tái tạo từ mô tả, chưa đối chiếu mã checker.

Đặt khe dựng hơi rộng hơn g, chọn độ dư từ sai số đo được của đường xuất. Không bào mòn mọi tường một cách bắt buộc. Mảnh có chiều rộng bằng đúng W có thể cần chạm cả hai biên. Với khe sát đúng 1, tách riêng nhánh kiểm kỹ ở kích thước thật. Ở tọa độ gần 6000, bước số float32 là $2^{-11}$ mm, lớn hơn ε hàng trăm lần. Không dùng các đỉnh float32 của một thư viện làm đỉnh nộp trực tiếp.

## 6. Đối chiếu các bộ giải có thể dùng lại

**Ưu tiên kiểm PackingSolver trước.** Phần giao diện đã có gần đủ tham số của bài toán khả thi một tấm. Chọn đúng một tấm, chế độ `feasibility`, số bản sao $kq_i$, `item_item_minimum_spacing=1`, `item_bin_minimum_spacing=0`, khai báo khoảng xoay 0–360° và tắt phản chiếu. Không dựa vào mặc định. Kiểm riêng từng thuật toán thực sự được gọi. Chỉ nhận phép biến đổi để dựng lại hình gốc. Tính cả thời gian chuyển định dạng, sao chép và khởi tạo lại khi đổi k.

| Thành phần và mức truy cập | Điều xác nhận được | Việc phải làm trước khi so điểm |
|---|---|---|
| **E1** [PackingSolver irregular](https://fontanf.github.io/packingsolver/irregular.html), [khai báo C++](https://github.com/fontanf/packingsolver/blob/master/include/packingsolver/irregular/instance.hpp), [giấy phép](https://github.com/fontanf/packingsolver/blob/master/LICENSE). Đọc tài liệu, ví dụ, header blob `95d9fac4` và LICENSE. | Giao diện nhận đa giác lõm, tròn, số bản sao, xoay liên tục/rời rạc, hai loại khoảng cách riêng. Header có mặc định hướng cố định. Dự án gốc ghi MIT. | Không suy từ danh sách tính năng ra độ chính xác của mọi engine. Kiểm vòng chuyển đổi góc, tâm, đơn vị, tròn và sát biên. Chưa thấy mục tiêu tự tăng số bộ theo tỷ lệ trong danh sách đã đọc. |
| **E2** [Chọn thuật toán](https://fontanf.github.io/packingsolver/internals/algorithm_selection.html), [local search](https://fontanf.github.io/packingsolver/internals/irregular/local_search.html), [direct trigonometry](https://fontanf.github.io/packingsolver/internals/irregular/local_search_direct_trigonometry.html), [NLP](https://fontanf.github.io/packingsolver/internals/irregular/local_search_nonlinear_programming.html). Đọc các mục cơ chế và giới hạn. | Local search giải trực tiếp feasibility, nhận bố trí chưa hoàn chỉnh trong cơ chế nội bộ. Nhánh lượng giác dùng hình giản lược, đĩa nội tiếp, trọng số va chạm và **hữu hạn hướng** ngay cả khi đầu vào cho xoay tự do. NLP cho chỉnh góc cục bộ. | So chế độ tự chọn với nhánh phù hợp nếu cấu hình cho phép. Xác nhận có thể truyền tư thế ban đầu qua API bên ngoài. Nếu không, báo chạy lại từ đầu. Không coi đĩa nội tiếp dùng tính phạt là hỗ trợ đĩa đầu vào chính xác. |
| **E3** [Global NLP](https://fontanf.github.io/packingsolver/internals/irregular/global_nonlinear_programming.html), [periodic packing](https://fontanf.github.io/packingsolver/internals/irregular/tree_search_periodic_packing.html), [blocks](https://fontanf.github.io/packingsolver/internals/irregular/blocks.html). Đọc tài liệu thuật toán. | Nhánh toàn cục dùng SCIP cho một thùng đa giác lồi, mảnh đa giác, góc liên tục và khe, loại trừ cung tròn. Nhánh tuần hoàn nhắm nhiều bản sao ít loại, dùng ô lặp và khối bao. | Dùng toàn cục tham chiếu ca nhỏ, xem trạng thái kết thúc và dung sai. Không lấy hết giờ làm chứng minh. Dùng tuần hoàn so với P2b trên ca nhiều bản sao. |
| **E4** [Sparrow README](https://github.com/JeroenGar/sparrow), [Cargo.toml](https://github.com/JeroenGar/sparrow/blob/main/Cargo.toml), [cấu hình](https://github.com/JeroenGar/sparrow/blob/main/src/config.rs). Đọc blob `b3995352`, `faacf618`, `98c1cfbe`. | MIT, khai báo 0.3.0. README nêu xoay liên tục, `min_item_separation`, đầu ra SVG và nhắc jagua-rs 1.0.0. Manifest đọc được ghim **2.0.0**. | Khóa commit và dependency thực. Chuyển sang dải W, k bộ, dừng khi chiều dài thực đủ. Ưu tiên lấy pose nội bộ, không đo ảnh SVG. Không cho từng k hưởng đủ 120 giây. |
| **E5** [jagua-rs](https://github.com/JeroenGar/jagua-rs), [import](https://github.com/JeroenGar/jagua-rs/blob/main/jagua-rs/src/io/import.rs), [dạng ngoài](https://github.com/JeroenGar/jagua-rs/blob/main/jagua-rs/src/io/ext_repr.rs), [nhập dải](https://github.com/JeroenGar/jagua-rs/blob/main/jagua-rs/src/probs/spp/io/import.rs), [biên dải](https://github.com/JeroenGar/jagua-rs/blob/main/jagua-rs/src/probs/spp/entities/strip.rs). Đọc README và các đoạn mã, lần lượt bốn blob nguồn `ece1ece7`, `3434f041`, `6dfa2011`, `a8c60b7f`. | Crate đọc được 2.0.0, README ghi MPL-2.0. Kiểu ngoài có tọa độ và góc f32, không thấy biến thể đĩa trong ExtShape. Bộ nhập nới mảnh nửa khe và thu thùng nửa khe. Strip dùng cấu hình offset và Deflate. | Không dùng nguyên thiết lập khoảng cách để đại diện luật chạm tường. Đĩa cần đường xử lý khác. So sai số với kiểm tra độc lập. Không suy giấy phép thư viện từ MIT của ứng dụng. |

**Một lỗi chuyển đổi đủ làm đảo thứ hạng.** Trong mô hình nới mảnh $g/2$ và thu thùng $g/2$, khoảng cách mảnh gốc tới tường thực tế phải đạt g. Nếu cả hai phép offset hoạt động đúng như mô hình đó trên hình chữ nhật, có thể dùng thùng ảo $[−g,L+g] × [−g,W+g]$ rồi đổi hệ tọa độ về tấm thật. Với dải, tương ứng thử chiều cao $W+2g$ và ngưỡng dài $L+2g$. Nếu chỉ nới mảnh, mức bù là $g/2$ mỗi phía. Cách tốt hơn khi có API là tách kiểm khe và tường. Đây là phép đổi biến có điều kiện, chưa xác nhận trên binary. Không nới luật của đề. Ca phân biệt tối thiểu gồm hình cao đúng W, hai hình cách đúng g và một hình nhô ra ngoài. Nếu không khớp, ghi rõ đối chứng bị hạn chế.

**Tình trạng bằng chứng phần mềm.** Chưa xác nhận bộ giải nào đáp ứng đồng thời mọi yêu cầu ở mức đầu ra BTC và thời gian. Các liên kết nhánh và trang tài liệu có thể đổi. Mã blob rút gọn nhận diện tệp đã đọc, không thay commit bản dựng. Phải rà giấy phép cả phụ thuộc và phần phân phối theo cách sử dụng thực tế.

## 7. Ma trận bằng chứng nghiên cứu

Khảo sát có chủ đích theo các nhóm từ khóa về bộ sản phẩm hoàn chỉnh, giày da, tỷ lệ nhu cầu, bài toán một thùng, xoay tự do, khoảng cách, phương pháp lặp mẫu, chọn lân cận và mô hình chính xác. Đây không phải tổng quan hệ thống. Ký hiệu **†** chỉ nguồn ngoài danh mục khởi đầu. Số công bố dưới đây thuộc bài gốc, không phải dự báo điểm thi. Các nguồn chỉ đọc tóm tắt không được dùng để xác nhận tính năng mã.

| Nguồn và mức đã đọc | Bài toán, bằng chứng | Chuyển sang cuộc thi và giới hạn |
|---|---|---|
| **R1†** Aguilar-Tortosa và cộng sự, [Nesting Process Automation in the Footwear Industry](https://www.mdpi.com/2076-3417/15/1/320), Applied Sciences 15(1), 320, 2025. Đọc HTML, nhất là §3, §4.1, Hình 14–15. | Mục tiêu rất gần là xếp nhiều đôi/bộ hoàn chỉnh trên một tấm. Dùng Jaya tìm vị trí tương đối rồi NFP lặp nhóm. Với da 9460, cả thủ công và tự động đạt 18 bộ, thủ công còn 4 mảnh lẻ. | Tiền lệ trực tiếp cho P2b và phản ví dụ về đánh giá bằng mảnh dư. Ít chi tiết trong ví dụ, hình da khác tấm thi, có thể giữ mảnh lẻ. Chưa suy ra hỗ trợ khe 1 mm và bộ 40 mảnh. |
| **R2** Gardeyn, Vanden Berghe và Wauters, [Sparrow v4](https://arxiv.org/html/2509.13329v4), 06/10/2026. Đọc các mục mô hình, tách va chạm, thu dải, giới hạn và thực nghiệm, Bảng 2. | Dải ngắn nhất, giải nhiều bài toán khả thi. Bảng 2 dùng 100 lần/instance, mặc định 20 phút, 3 luồng. Tác giả nêu khó khăn khi khít tuyệt đối và khi cần nhân mẫu đồng nhất ở GARDEYN4, 5, 7. | Cơ sở mạnh cho P1 và lý do phải so P2. Không chuyển mật độ sang WA. Một số dải học thuật được nới 0,01% để tránh khít tuyệt đối. Không áp dụng mức nới ấy cho hình thật của đề. |
| **R3** Gardeyn và cộng sự, [Collision Detection Engine v4](https://arxiv.org/abs/2508.08341), 03/10/2025. Đọc abstract và mã E5. | Tách nhiệm vụ kiểm hình học khỏi tối ưu. | Có ích cho thiết kế giao diện. Tính đúng theo checker cần kiểm riêng. |
| **R4†** Stoyan, Zlotnik và Chugay, [JORS 63, 379–391, 2012](https://ideas.repec.org/a/pal/jorsoc/v63y2012i3p379-391.html). Chỉ abstract qua RePEc. | Đĩa và đa giác không lồi có xoay trên dải với vùng cấm, mô hình Φ-function và tìm cực tiểu cục bộ. | Tiền lệ hình học hỗn hợp, không chứng minh được tối ưu k trong 120 giây. |
| **R5†** Abeysooriya, Bennell và Martinez-Sykora, [Jostle, 2018](https://eprints.whiterose.ac.uk/id/eprint/134688/), [bản tác giả](https://eprints.whiterose.ac.uk/id/eprint/134688/1/Accepted_article_IJPE.pdf). Đọc abstract và phần mô tả cách dựng. | Nhiều thùng, có hướng tự do. Tác giả thấy tiêu chí trái dưới kém những lựa chọn khác trong đánh giá của họ. | P2 cần đối chứng tham lam có đổi thứ tự và tiêu chí. Không mặc định trái dưới thuần đủ mạnh. |
| **R6†** Martinez-Sykora và cộng sự, [Matheuristics for the irregular bin packing problem with free rotations](https://ideas.repec.org/a/eee/ejores/v258y2017i2p440-455.html), 2017. Chỉ abstract qua RePEc. | Quy hoạch nguyên cho phân bổ và mô hình hỗn hợp cho đặt mảnh, có xét xoay tự do. | Bỏ tầng phân nhiều thùng. Tham khảo cách chia việc giữa heuristic và mô hình nhỏ, không suy ra giải chính xác miền liên tục. |
| **R7** Costa, Gomes và Oliveira, [Periodic packing, 2009](https://www.sciencedirect.com/science/article/abs/pii/S0377221707009320). Đọc abstract và trích đoạn mô hình. | Nhiều bản đồng dạng một hình trên tấm hữu hạn, cấu trúc mạng lặp. | Một ô lặp tốt trên mặt phẳng có thể kết thúc dở ở mép. Cần so số bộ thực thu sau cắt theo biên. |
| **R8** Song và Bennell, [Column Generation and Sequential Heuristic Procedure](https://eprints.soton.ac.uk/352258/1/Song%2526Bennell_JORS_final.pdf). Đọc phần đầu và mô tả mô hình trong bản tác giả. | Đáp ứng đơn hàng nhiều tấm, đánh đổi số mẫu khác nhau với vật liệu. | Gợi ý biểu diễn mẫu bằng vector số lượng. Bài ghép khối P2 là hạn chế một chiều trên một tấm, chưa phải thuật toán sinh cột đầy đủ. |
| **R9** Shadoks, [SoCG 2024, bài 84](https://drops.dagstuhl.de/storage/00lipics/lipics-vol293-socg2024/LIPIcs.SoCG.2024.84/LIPIcs.SoCG.2024.84.pdf). Đọc mô hình, chọn tư thế bằng IP, nhóm mảnh cố định và tìm cục bộ. | Tối đa tổng giá trị đa giác, tịnh tiến nguyên, không gian ứng viên hữu hạn. | Tiền lệ mạnh cho P3. Thay lợi nhuận bằng chỉ tiêu từng loại, thêm góc và khe. Xung đột giữa ứng viên không đòi hỏi mạng nơ-ron. |
| **R10†** [A parallel branch-and-bound-and-check algorithm for nesting](https://doi.org/10.1016/j.cor.2026.107535), COR 194, 2026. Đọc highlights và abstract nhà xuất bản. | Mô hình Dotted-Board trên lưới. Tác giả báo giải tối ưu 17 instance mở. | Chứng nhận trên tập điểm lưới không loại được một cách xếp giữa các điểm. Không đồng nhất với cận của đề. |
| **R11** Umetani và Murakami, [Coordinate descent heuristics](https://arxiv.org/abs/2104.04525), bản bài báo 2022. Đọc biểu diễn dòng quét và §6. | Dải raster, tìm theo tọa độ. Thử 10 lần, 1.200 giây/lần, không tính một phần tiền xử lý NFP và góc. | Raster thích hợp sàng vị trí, đặc biệt khi lặp hướng. Độ phân giải 1 mm có thể che mất khe. Tính chi phí tiền xử lý khi thi. |
| **R12†** Wang, Xu và Yang, [Large neighborhood search for the two-dimensional irregular bin packing problem](https://doi.org/10.1016/j.ejor.2026.06.039). Đọc abstract và phần đầu online, số tạp chí ghi 03/2027. | Nhiều thùng, góc hạn chế, tách phân bổ và giảm chồng trong một thùng. Báo đạt mức tốt nhất đã biết ở 56/66 ca khi chạy kéo dài. | Nguồn cho tìm kiếm lân cận lớn và đối chứng sửa hình. Không phải 56 lần cải thiện, cũng không phải kết quả 120 giây. |
| **R13†** Turkeš, Sörensen và Hvattum, [Meta-analysis of metaheuristics](https://www.sciencedirect.com/science/article/pii/S037722172030936X), 2021. Đọc abstract, highlights và phần đầu. | Phân tích 25 triển khai ALNS, mức lợi trung bình 0,14% cho tầng thích nghi trong nghiên cứu đó. | Không dùng con số này dự báo cho xếp hình. Luôn so lịch cố định, ngẫu nhiên đều và chọn thích nghi cùng chi phí. |
| **R14** Du và cộng sự, [GeoNest, 2609.38863](https://arxiv.org/abs/2609.38863). Chỉ đọc abstract do chỉ mục arXiv trả về, không mở được toàn văn. | Knapsack trong thùng tròn. Dùng tư thế chèn thất bại tìm vật cản, tạo bài sửa nhỏ có mảnh cố định và chọn bằng chính sách đồ thị. | Tiền lệ trực tiếp chống tuyên bố mới về chọn vùng theo vật cản. Thùng tròn không đồng nghĩa mảnh tròn. Không có bằng chứng trong phần đã đọc cho đúng tỷ lệ bộ hoặc lợi ích WA. |
| **R15** [Geometry-Aware RL, kho tác giả](https://github.com/alehuger/rl_nester), README blob `693cceaf` dẫn [2606.10611](https://arxiv.org/abs/2606.10611). Chỉ đọc README, chưa đọc bài gốc. | Mô tả PPO, Transformer, chọn góc rồi đặt bằng NFP, cache theo góc và đánh giá trên các họ cố định. | Xét chi phí tạo cache trên hình mới, phụ thuộc và suy luận offline. Chưa có bằng chứng đạt yêu cầu khe, đĩa, số bộ và thời gian của đề. |

### Nguồn quy định và toán học đã kiểm

- **T1** [Đề thi chính thức vòng loại](https://docs.google.com/document/d/1njmnKPSuhtUYkZwaulVTtCOkXdtalkSG/edit), ban hành 02/12, Drive sửa 08/12/2026, MD5 `341edebe3e7c5b436236fe2f8900302a`. Đọc toàn bộ văn bản trích xuất, gồm ví dụ và phần chấm điểm.
- **T2** [Thể lệ IT Hackathon](https://docs.google.com/document/d/1jIezSsPTNhp5ivj2uzhcDu2BRN-9w39J/edit), Drive sửa 15/12/2026, MD5 theo metadata `4197d481e4b729db2c45a3709f6d6e83`. Tải qua Drive bị 403, đã mở được bản xem chỉ đọc và đọc trực tiếp các đoạn liên quan ở Điều 2–4, 7–12, 15–16 và 22–23. Không tuyên bố đã rà toàn bộ thể lệ.
- **T3** [Trang demo BTC](https://it-hackathon-2026.vercel.app/). Xem giao diện, mục lục Quy tắc và slide đầu ra 7/7. Không nạp lời giải, không bấm nộp, chưa xác nhận mã thực thi chấm.
- **T4** [README dữ liệu công khai](https://github.com/miqua2308/ITHackathon/blob/main/README.md), blob `4d0fe7ca0628980a23f79cbd2d4a7fb0258586c7`. Đọc đầy đủ README.
- **M1** R. J. Gardner, [The Brunn–Minkowski Inequality](https://faculty.gardner.wwu.edu/gorizia12.pdf), bản 25/10/2001, đọc phát biểu ở §5, đặc biệt Corollary 5.3.
- **M2** [CGAL 6.2.1, 2D Minkowski Sums](https://doc.cgal.org/latest/Minkowski_sum_2/index.html), đọc phần offset chính xác và xấp xỉ có kiểm soát. NFP của hai hình cố định hướng có thể lấy từ tổng Minkowski của một hình với đối của hình kia, thêm đĩa khe để xây vùng cấm. Phép lấy đối ở đây chỉ là phép toán không gian cấu hình. Xử lý ranh giới sao cho đúng 1 mm vẫn hợp lệ. Không cần dựng trước mọi cặp và mọi góc.
- **M3** J. R. Shewchuk, [Fast Robust Predicates](https://www.cs.cmu.edu/~quake/robust.html), đọc trang tác giả và mô tả vị từ. Dấu định hướng bền số không tự bảo đảm khoảng cách, hồi khớp và JSON chính xác.

## 8. Thử nghiệm phân định trên PC sau này

**Chưa thực hiện các thử nghiệm dưới đây.** Mục tiêu đầu tiên là phân biệt lỗi chuyển đổi, thiếu thời gian, thiếu vị trí khả thi và chọn sai tổ hợp. Tối ưu mã trước khi biết nhóm nào chi phối có thể làm chương trình nhanh hơn mà tổng WA giữ nguyên.

### 8.1. Trước khi so thuật toán

- Chốt với BTC phiên bản checker, xử lý lỗi theo bộ hay cả test, cách đo 120 giây và hòa điểm, giới hạn tài nguyên và việc dùng solver có sẵn trong bài nộp. Ghi CPU, hệ điều hành, phiên bản trình biên dịch, số luồng, RAM và giới hạn đầu ra thực. Chưa có xác nhận thì lấy một luồng CPU, không mạng và đo thời gian thực đầu cuối làm cấu hình tham chiếu.
- Kiểm chuyển đổi bằng ví dụ trong đề, đầu ra rỗng, hai mảnh cách 1 mm và hai bên ngưỡng dung sai, tròn–tròn, tròn–lõm, chứa nhau, cạnh dài song song, đỉnh thẳng hàng, đảo thứ tự, phản chiếu hình bất đối xứng, sai quantity, số không hữu hạn, mảnh chạm hai tường. Có cả trường hợp chỉ hợp lệ ở góc xiên. Thử ngắt ở lúc dựng, sửa và ghi file. Bản giữ trong bộ nhớ chỉ bảo vệ được khi chương trình còn thời gian xuất, không cứu được tiến trình đã bị hệ thống dừng. Khi có checker BTC, đối chiếu trên đúng chuỗi xuất. Bất đồng chưa giải thích thì ghi trạng thái **chưa xác nhận tương thích**.
- Kiểm kê 1.000 đầu vào ở bước sau. Gom cùng họ nếu trùng hoặc gần trùng đường viền sau tịnh tiến, xoay, đổi thứ tự bắt đầu và chuẩn hóa tỷ lệ **chỉ cho phân nhóm**. Gom biến thể gương gần nhau để tránh rò rỉ, vẫn giữ riêng id khi giải. Tách theo nhóm trước khi chọn cấu hình, không chia ngẫu nhiên theo file. Nếu chỉ có một họ chính, nói rõ không đo được chuyển họ từ tập này.
- Giữ riêng một tập kiểm tra chưa dùng tinh chỉnh và một tập thử độ bền tự tạo theo đặc tả. Phân tầng theo $U_0$, $kQ$ ước lượng, tỷ số diện tích lớn/nhỏ, độ lõm, số hướng lọt tấm, mức lặp, nhu cầu lệch, số đỉnh và đĩa. Không gộp điểm ca tự tạo vào ước lượng phân bố thi. Không dùng tên hoặc băm để chọn bố cục lúc chạy.

### 8.2. Đối chứng và thứ tự thí nghiệm

| Bước | So sánh | Câu hỏi quyết định |
|---|---|---|
| 0 | Rỗng, xếp hộp bao theo hàng, trái dưới cố định, trường hợp có đáp án kiểm tay | Luồng chấm, khe, thời gian và xuất dữ liệu có đúng không? Đây là kiểm tra nền, chưa phải đối thủ để tuyên bố cải tiến. |
| 1 | P2a, P2b, P2a+b, PackingSolver feasibility tự chọn, Sparrow chuyển từ dải nếu kiểm hình học đạt | Đâu là đường cơ sở mạnh nhất theo tổng WA? Trên ca hỗn hợp mà đối chứng không hỗ trợ, báo phạm vi, so riêng giao các ca và thêm đánh giá toàn bộ với phương án dự phòng chung. |
| 2 | P1 so với đối thủ mạnh nhất bước 1. Cùng bản dựng đầu, cho một bên tiếp tục khởi tạo, một bên dùng thời gian còn lại sửa | Giá trị tăng thêm của sửa là bao nhiêu? Tách chạy lại từ đầu với giữ tư thế cũ, góc hữu hạn với tinh chỉnh liên tục, dải thu ngắn với đích cố định. |
| 3 | Cùng trạng thái kẹt, cùng tập tư thế, so chèn tham lam, quay lui nhỏ, P3. Sau đó so toàn chương trình có và không P3 | Phân biệt thiếu ứng viên và chọn sai tổ hợp. Nếu cả ba thất bại, mở rộng bộ sinh trên mẫu chẩn đoán riêng. Không gán nguyên nhân bất khả thi chỉ vì không thấy nghiệm. |
| 4 | Nếu có lợi thế bổ sung theo họ, so lịch cố định, chọn bằng quy tắc theo số bản sao, chọn ngẫu nhiên, rồi mới cân nhắc mô hình học | Tính chênh giữa chọn tốt nhất từng test sau khi biết đáp án và một phương án chung. Đây là trần tham khảo cho chọn đúng **một** solver trong danh sách, không phải điểm đạt được online hay trần của thuật toán lai. |

**Ngân sách công bằng.** Ghi đường tiến triển bằng các mốc gợi ý 1, 5, 15, 30, 60, 120 giây trên cùng một lượt, chỉ tính bản đã đủ điều kiện xuất. So thêm chạy thật với hạn cứng vì thuật toán biết trước hạn có thể đổi lịch. Tính khởi động, dựng NFP, nạp mô hình, lần gọi thất bại, kiểm, in và ghi. Khóa cấu hình luồng, cùng giới hạn tổng cho mọi nhánh, luân phiên thứ tự chạy và dùng các seed ghép cặp định trước. Sàng lọc một seed trên tập phát triển, xác nhận đối thủ cuối bằng ít nhất ba seed nếu ngân sách cho phép. Không chọn seed tốt nhất sau khi xem kết quả. Đo lạnh riêng nếu có tái sử dụng giữa test.

**Chỉ số chính.** Với X là ứng viên và B là đối chứng, báo $G=\sum_t(WA_{B,t}-WA_{X,t})=\sum_t A_t(b_{X,t}-b_{B,t})$. Dấu dương có lợi cho X. Báo tổng từng seed, trung bình G, thắng/hòa/thua theo test, số lỗi, timeout, thời gian tới bộ đầu và bộ tốt nhất, thời gian kết thúc, p95/p99, bộ nhớ. Nếu cần khoảng bất định, bootstrap ghép cặp theo **họ**, giữ các seed của một test cùng nhau. Khi quá ít họ, báo từng họ và độ nhạy khi bỏ từng họ, không giả định 1.000 file độc lập.

**Mức tác động quyết định đề xuất.** Bất kỳ cải thiện tổng nào vượt ngưỡng hòa đều có ý nghĩa xếp hạng trên đúng bộ test đó. Để mang thêm thành phần phức tạp vào bản thi, tôi muốn G trung bình dương trên tập giữ lại, không phát sinh lỗi/timeout quan sát được và lợi ích không đảo dấu chỉ vì bỏ một họ lớn, hoặc có quy tắc chọn trước cho đúng họ được lợi đã xác nhận trên dữ liệu mới. Nếu kết quả dao động mạnh thì ưu tiên bản gọn. Đây là tiêu chuẩn kỹ thuật đề xuất, không phải quy định BTC. Khi hòa, so thời gian kết thúc theo cách BTC xác nhận, không thay bằng thời điểm tìm thấy nghiệm đầu tiên.

### 8.3. Dự đoán chốt trước và cách bác bỏ

| Giả thuyết và dấu hiệu dự kiến | Kết quả khiến tôi đổi ý |
|---|---|
| **H1.** P1 giảm WA so với thêm nhiều lượt P2 ở nhóm không đồng nhất có số bộ trung bình. Nhiều lần thành công sẽ phải di chuyển mảnh cũ. | Cùng thời gian, P2 hoặc một solver ngoài bằng hay tốt hơn, hoặc chỉ chiều dài dải giảm. Chuyển sang phương án đơn giản thắng, không giữ tầng sửa riêng vì lý do hình thức. |
| **H2.** Mẫu nhỏ P2b thắng về thời gian đạt b cao khi số lần lặp lớn. | Sau tính tiền dựng mẫu và phần đuôi, P2b không hơn dựng xen kẽ ở chính nhóm nhiều bản sao. Loại lặp mẫu mặc định. Nếu P2b thường chạm cận, nâng nó lên hạng 1 cho nhóm đó. |
| **H3.** Tinh chỉnh góc tự do có lợi chủ yếu với mảnh dài, xiên hoặc chỉ lọt ở khoảng góc hẹp. | Góc căn cạnh hữu hạn có G ngang hoặc tốt hơn ở cả nhóm này. Chỉ giữ xoay liên tục cho lần cứu khi không lọt hoặc bỏ khỏi lịch thường. |
| **H4.** Chọn đồng thời ở P3 chỉ đáng tiền khi các tư thế khả thi riêng lẻ loại trừ nhau mạnh. | Trên cùng tập tư thế, quay lui đơn giản đạt cùng b nhanh hơn, hoặc lợi thế biến mất khi tính thời gian tạo tập. Bỏ IP. Nếu thêm tư thế mới cứu được cả hai, chuyển sang cải thiện bộ sinh. |
| **H5.** Cận H giúp dừng có chứng cứ ở một số ca, nhưng chi phí tính offset chính xác cho mọi hình có thể không đáng. | Đếm số lần cận giảm qua một ngưỡng nguyên, số lần b chạm cận mới và thời gian ròng tiết kiệm. Nếu rất hiếm, chỉ tính H khi rẻ, bỏ offset khỏi đường chạy chính. |
| **H6.** Điều phối học máy chưa phải ưu tiên. | Đổi ý nếu các phương án thắng chéo đủ lớn, đặc trưng rẻ dự đoán được phương án thắng trên họ chưa gặp và mô hình offline thắng lịch cố định cùng quy tắc đơn giản sau mọi chi phí. Không dùng điểm chọn lý tưởng sau khi biết kết quả để thay phép đo đó. |

**Chẩn đoán cần ghi.** Khi kẹt ở $b+1$, lưu số lượng thiếu từng loại trước khi sửa, số tư thế lọt tường, số tư thế không vướng, số cặp vi phạm thật, hình dạng khoảng trống, số lần đổi b và thời gian theo công đoạn. Phân biệt bốn trường hợp có hệ quả khác nhau. Không có góc lọt cần xét lại hướng và biên. Có góc nhưng mọi vị trí đều vướng cần đổi khởi tạo hoặc dời cụm. Có vị trí riêng mà không thể dùng đồng thời mới đáng thử P3. Có nghiệm nội bộ nhưng bị loại khi xuất phải sửa giao diện và số học trước.

## 9. Kết luận phản biện và ranh giới đóng góp

| Trục | Lập trường tại thời điểm A |
|---|---|
| **Điểm kỹ thuật** | Chọn P1 làm giả thuyết chính. P2 có quyền thắng và thay thế P1. Chưa có số WA thực, chưa dự báo hạng. |
| **Độ tin cậy** | Điều kiện để so công bằng là cùng hình học, đầu ra hợp lệ và cùng hạn. Không một bài báo hay README nào xác nhận thay checker BTC. Bản rỗng là lưới an toàn cuối cùng, không phải dấu hiệu giải tốt. |
| **Giá trị sản phẩm và điểm BGK** | Minh họa bằng một lần thêm trọn bộ, giải thích mảnh nào phải dời và tại sao. Tách phần đội làm trong giờ thi, thư viện có sẵn và phần dùng AI. Theo dõi yêu cầu phát triển thêm, không tự đặt trọng số quy đổi từ WA. |
| **Chất lượng nghiên cứu** | Một kết quả âm được đo đúng vẫn có giá trị, chẳng hạn chứng minh lợi ích do tạo được vị trí tốt hơn thay vì do bộ chọn phức tạp. Cần đo cơ chế, có đối chứng mạnh, tách họ và công bố cả thất bại. |
| **Tính mới** | Chưa xác lập. Tối đa đủ bộ đã có R1. Lặp nhóm có R1, R7, E3. Giảm va chạm có R2, E2. Chọn vị trí bằng IP có R9. Chọn vùng theo thất bại có R14. Đổi tên, thêm đồ thị, ghép các bước hay chuyển mục tiêu sang k chưa đủ chứng minh novelty. |

**Câu hỏi nghiên cứu tôi giữ lại.** Khi nhiều loại cùng thiếu, việc chọn vùng sửa theo số vị trí còn dùng được trên mỗi bản thiếu có tăng xác suất hoàn thành **đúng một bộ tiếp theo** dưới cùng ngân sách so với chọn theo vật cản đơn thuần hay không? Đáng theo nếu lợi thế tồn tại khi cố định bộ sinh, cùng kích thước vùng, cùng trạng thái ban đầu và vẫn còn sau khi tính chi phí toàn chương trình. Nếu không, dừng hướng này. Vẫn cần rà thêm prior art theo cơ chế cụ thể trước khi tuyên bố đóng góp mới.

**Đóng băng.** Bản A giữ nguyên để so với bằng chứng về sau. Mọi thay đổi quan điểm cần nêu giả thuyết nào bị bác, bằng chứng nào làm thay đổi và phần nào còn chưa được kiểm.

SHA-256 của ZIP A nhận được là `cea45b4caad34c31eee4d6db77b29a3f99a25d8528e06085f330ba9e809effcf`.

