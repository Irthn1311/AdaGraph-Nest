# R0.2 — Official specification audit

## Provenance
Đọc văn bản do BTC công bố, tên “02 - Đề thi IT Hackathon 2026.docx”, đề ngày 02/12/2026, modified 08/12/2026 theo metadata Drive, trong thư mục tài liệu người dùng cung cấp. Dùng connector đọc văn bản có quyền truy cập. Đã liệt kê file “03 - Thể lệ IT Hackathon.docx” (modified 15/12/2026), nhưng nội dung trả HTTP 403. Không tìm được checker executable trong vòng này; demo được đề dẫn tới. Nguồn public training README: https://github.com/miqua2308/ITHackathon/blob/main/README.md. Các thông tin sau là diễn giải từ đề chính thức, không sao chép toàn bộ văn bản.

## Rules confirmed
| Thuộc tính | Đã xác nhận từ đề | Tác động |
|---|---|---|
| Sheet | 6000mm × 1500mm | A_sheet = 9e6 mm² |
| Objective | n complete sets; WA = L*W−n*A_set | tối đa hóa n mỗi test |
| Aggregate | Tổng WA của mọi tests; invalid/time-out WA = cả tấm; tie tổng WA <0.01 mm² xét runtime | không được bỏ failed tests; không chỉ đếm tổng n |
| Time | tối đa 2 phút/test; cách đo thời gian công bố sau | clock bảo thủ end-to-end, chưa biết CPU/thread/startup |
| Input | JSON L,W,pieces; type id, integer quantity; vertices CCW hoặc integer radius ≥1 | parse đúng shape, không tự sửa polygon output |
| Geometry | Simple polygon không holes, có thể lõm; 3–256 đỉnh; circle | native circle trong validator; nonconvex containment |
| Cardinality | tối đa 30 loại, tổng ≤40 mảnh/bộ | tính UB và bộ nhớ; không dựa 6–16 type train |
| Rigid | góc tự do [0,360°), translation; không reflection/scaling | preserve original coordinates, orientation-preserving |
| Boundaries | gap giữa mọi cặp ≥1mm, mép vải được chạm | item-bin spacing khác item-item |
| Checker | double; fits rigid transform bằng vertex means/complex rotation, residual ε=1e-6 mm; kiểm hình đã fit | validate đúng bản fitted, không trust rounded points |
| Tolerance | min gap g−ε, bounds mở rộng ε, residual ≤ε | search margin >ε, không exploit tolerance |
| Output | JSON object với placements array; set_id integer, piece_id, vertices hoặc center | đúng thứ tự/tổng vertices; không output góc thay tọa độ |
| Empty result | placements rỗng hợp lệ, n=0 | checkpoint fallback hợp lệ ngay cả khi không fit |
| Internal representation | cho dùng SVG/raster/grid, approximations, geometry libraries ví dụ Shapely | internal search linh hoạt, nhưng chứng nhận vector |
| Offline | cấm network khi chạy, cấm nhận diện test để trả bố cục dựng sẵn | no runtime API, no solution cache keyed by test identity |
| Finals | cần phát triển kế thừa sản phẩm vòng loại; yêu cầu mới công bố sau | modular architecture, không dự đoán nội dung vòng sau |

Chênh lệch metadata train: đề ghi 8–40 mảnh/bộ, README public ghi 9–40. Cả hai đều đề cập 1000 files, 6–16 loại và 4–96 đỉnh. Không coi lower bound train chính xác trước khi scan. Giới hạn đề chung (30 loại, 40 mảnh/bộ, 3–256 đỉnh, circles) có ưu tiên hơn mô tả train.

## Output và full-set proof
Nội bộ dùng copy_id, type_id, pose. Nếu valid subset có counts c_i, đặt n_safe=min_i floor(c_i/q_i); chọn đúng n_safe*q_i của từng type, bỏ các bản sao thừa. Vì việc bỏ các hình khỏi tập hợp vốn hợp lệ không tạo collision, subset sau cắt vẫn hợp lệ. Gán set_id 1..n_safe và mỗi bộ đúng q_i bản sao từ từng type; nhóm này là định danh logic, không phải bắt buộc nằm gần nhau theo đề. Kiểm lại toàn bộ layout đã serialize. Đây là chứng minh đơn giản về khả năng "trim" nghiệm không đủ cân bằng, **không phải** chứng minh tối ưu. Không áp dụng min-count cho layout chồng lấn hay containment fail. Nếu chưa có nghiệm, emit {"placements":[]}. Không xuất mảnh dở dang.

## Validator: rigid fitting giống mô tả checker
Input matched ordered vertex sequences P_j và Q_j:
- Tính centroid trung bình đỉnh p̄, q̄ (không nhầm với polygon area centroid).
- Mã hóa thành complex: z_j=P_j−p̄, w_j=Q_j−q̄. Let C=sum_j w_j * conjugate(z_j). Nếu |C|>0, e^{iθ}=C/|C|; translation q̄−R p̄. Với nondegenerate original, reject degenerate fit if C gần zero; không chấp nhận reflection dù có area giống.
- Reconstruct fitted P'_j=R P_j+t; require max Euclidean residual ≤ε theo mô tả. Đây là một cách tự triển khai fit tương thích trên lý thuyết, chưa parity với checker thực tế về tolerance, accumulation, xử lý edge cases.
- Run boundary and pairwise distance on fitted geometry; circle dùng center và original r.
- Print ≥9 decimal digits theo khuyến nghị của đề; search margin dựa trên lỗi thực tế, không dựa vào lợi dụng epsilon. Tốt nhất xuất bằng f64 và kiểm output readback được parse.
- Count by (set_id, piece_id), reject missing/extra/unknown ID, count sets after verified constraints. Nếu collision/invalid count, phải regenerate/trim hoặc fallback.

## Ambiguous invalid treatment
Đề có một đoạn mô tả checker trừ các bộ vi phạm nhưng phần chấm chính thức quy định test invalid hoặc quá 2 phút nhận WA=9e6. Tạm áp dụng conservative policy: chỉ công bố fully valid layout, coi test checker báo invalid như thất bại toàn test. Không tận dụng partial-credit chưa rõ. Cần hỏi BTC nếu có điểm bị trừ theo bộ và cách xác định invalid.

Tie: chênh lệch dưới 0.01 mm² được coi bằng; WA_total = sum per test, không phải max sum n nếu A_set khác. Ví dụ thêm một bộ có area 0.5m² giá trị gấp đôi một bộ 0.25m² trong tổng WA. Trong một instance n equivalence vẫn đúng.

## Unresolved questions (không phóng đại việc đã xác minh)
1. Full thể lệ: HTTP 403 khi tải, chưa kiểm được deadline vòng thi, cách tổ chức, số worker, giới hạn RAM/CPU, cách đo runtime.
2. Chính thức: third-party solver (Sparrow / PackingSolver), model pretrained, offline training data ngoài train, license và allowed asset policy? Đề cho geometry library, không đủ để suy tất cả solver được phép.
3. Checker: đề nói công bố trên web; chưa có bản executable hoặc source kiểm chứng parity. Demo link không phải bằng chứng checker chạy tương đương.
4. Exact time semantics: compile, process startup, IO, model load, parse, serialization, subprocess; hardware/OS; tie aggregation and rounding.
5. Dataset hidden test distribution, circles, input corner cases. Không nhận diện bằng hash/name để chọn bố cục dựng sẵn. Hash chỉ dùng provenance/offline evaluation; routing dùng shape features tính từ input như một phần thuật toán chung.

## Consequence
R0.1 model đúng về geometry phần lớn, nhưng đã giải được các O liên quan objective/score/schema/circles/empty fallback/offline. Giữ open các O trên. Đừng đưa link tài liệu có quyền truy cập hạn chế vào repo; người dùng có folder gốc. Chỉ ghi thông số cần cho implementation.
