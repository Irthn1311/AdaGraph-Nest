# Đánh giá policy A5

Trong D2, P3 và P4 cùng đạt **500 bộ và 47,221610 m² WA**, hòa 24/24 block với hai anchor. P3 gọi 207 action direct và P4 gọi 205 action direct. Chênh lệch một bộ so với P0 cùng menu xảy ra trong một block và dữ liệu dispatch cho thấy toàn bộ action của P3 và P4 vẫn là direct. D2 chưa ghi nhận gain từ chuyển solver theo hai policy này.

P5 ghi nhận **492 bộ, WA 50,064273 m²**. Các action đã dispatch gồm 157 direct, 50 warm và 26 repair. P2 gọi 36 action Team và cả 36 không cải thiện incumbent trong D2. Điểm thấp hơn cho thấy cost của cách dùng action ở ngang mức 30 giây. Phạm vi áp dụng là panel và resource đã khóa.

P0 chung menu, hai anchor, Team improved và P3 đi vào D3 fresh 120 giây. Kết quả theo action và điểm sẽ được đọc từ các block hoàn thành. [Số liệu D2](COMPONENT_ABLATION.md) · [Coverage](LEARNING_ELIGIBILITY.md)
