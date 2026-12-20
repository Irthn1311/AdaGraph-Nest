# Đánh giá policy A5

Trong D2, P3 và P4 cùng đạt **500 bộ và 47,221610 m² WA**, hòa 24/24 block với hai anchor. P3 gọi 207 action direct và P4 gọi 205 action direct. Chênh lệch một bộ so với P0 cùng menu xảy ra trong một block và dữ liệu dispatch cho thấy toàn bộ action của P3 và P4 vẫn là direct. D2 chưa ghi nhận gain từ chuyển solver theo hai policy này.

P5 ghi nhận **492 bộ, WA 50,064273 m²**. Các action đã dispatch gồm 157 direct, 50 warm và 26 repair. P2 gọi 36 action Team và cả 36 không cải thiện incumbent trong D2. Điểm thấp hơn cho thấy cost của cách dùng action ở ngang mức 30 giây. Phạm vi áp dụng là panel và resource đã khóa.

P0 chung menu, hai anchor, Team improved và P3 đi vào D3 fresh 120 giây. P3 gọi 727 action Direct, 87 action Team và bốn action mở góc. Direct tạo đủ 1.203 bộ của arm. P3 kém P0 ba block và hòa 61 block, trong cùng giao diện menu và lease. P3 đạt best gain sớm hơn theo median nhưng kết quả cuối thấp hơn. D3 hỗ trợ giữ static làm ứng viên chính. [Số liệu D2](COMPONENT_ABLATION.md) · [Kết quả D3](INTEGRATED_120S_RESULTS.md) · [Coverage](LEARNING_ELIGIBILITY.md)

87 action Team của P3 chiếm tổng **2.994,13 giây**, khoảng 46,8 giây tính trên mỗi invocation. Trung vị một action Team là 43,04 giây. 65 action chạy cold ghi 64 kết quả không có gain và một timeout. 22 action nhận incumbent đều kết thúc thiếu proposal. Lịch P3 đang trả chi phí lớn cho chuyển engine mà chưa thu được quota mới. Thiết kế tiếp theo nên thử probe ngắn với điều kiện chuyển rõ hơn, giữ cùng menu và lấy matched intervention làm đối chứng cho mỗi lần đổi.
