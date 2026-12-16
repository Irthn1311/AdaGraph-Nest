# 04 — Data audit và bằng chứng hiện hữu

## Nguồn thật
README BTC [R01], đã fetch lại 17/12/2026, blob 4d0fe7ca0628980a23f79cbd2d4a7fb0258586c7. 1000 train JSON, L=6000/W=1500, 6–16 types, 9–40 pieces/set, 4–96 vertices. Không kiểm toàn bộ 1000 file trong vòng này. 12 file lịch sử P0/P1 có manifest SHA riêng, lưu trong handoff P1. Chỉ phân tích nhẹ dữ liệu cũ, không chạy tối ưu mới.

## Mô tả trực tiếp 12 file pilot
Shoelace area (diện tích từ đỉnh), monotone-chain convex hull (bao lồi), đếm loại có area/hull area < 0.999999; median solidity theo loại, không trọng số quantity. Area làm tròn chỉ để hiển thị, UB tính từ giá trị chưa làm tròn. Đây là sample có chủ đích đã dùng để tune, không đại diện thống kê cho 1000.
| Instance | Loại | Mảnh/bộ | Đỉnh min–max | A_set m² | Area UB | Median solidity | Loại lõm theo ngưỡng |
|---|---:|---:|---|---:|---:|---:|---:|
| 000000 | 6 | 12 | 4–74 | 0.2509 | 35 | .977 | 3 |
| 000001 | 10 | 19 | 7–81 | 0.3197 | 28 | .915 | 8 |
| 000002 | 14 | 26 | 4–81 | 0.2804 | 32 | .988 | 9 |
| 000017 | 15 | 29 | 4–89 | 0.5187 | 17 | .997 | 10 |
| 000083 | 15 | 40 | 4–81 | 0.8845 | 10 | .997 | 10 |
| 000154 | 13 | 22 | 4–96 | 0.3918 | 22 | .995 | 7 |
| 000250 | 15 | 27 | 4–89 | 0.2142 | 42 | .988 | 12 |
| 000399 | 13 | 26 | 4–74 | 0.5548 | 16 | 1.000 | 7 |
| 000512 | 16 | 39 | 4–89 | 0.9638 | 9 | .992 | 11 |
| 000645 | 12 | 22 | 4–75 | 0.2996 | 30 | .997 | 9 |
| 000800 | 10 | 20 | 5–89 | 0.5119 | 17 | .880 | 7 |
| 000999 | 12 | 18 | 4–89 | 0.3649 | 24 | .911 | 7 |

100/151 type records có solidity < .999999; một số chỉ lõm nhẹ, không hàm ý đều có pocket lớn. Không circle trong 12 file đã đọc. Ví dụ set 000250 có cận 42 × 27 = 1134 mảnh, so với set 000512 cận 9 × 39 =351; độ phức tạp phụ thuộc cả số instance copies, không chỉ số type. Cận diện tích có thể lỏng. Không suy ra distribution test.

## Historical results (P)
Đọc lại báo cáo P1 hiện ở workspace. Đơn vị WA là tổng m² trên 12 tấm (mỗi tấm 9m²).
| Arm | Tổng số bộ | Tổng WA m² |
|---|---:|---:|
| P0 Greedy | 184 | 39.651071 |
| P0 Portfolio | 193 | 35.920145 |
| B1 Sparrow + incumbent P0 | 208 | 30.369737 |
| + window harvesting | 208 | 30.369737 |
| + graph repair | 209 | 29.851061 |
| B1 + extra Sparrow | 209 | 30.089326 |

P1 dùng validator nội bộ GEOS độc lập, 18/18 unit tests; không có official validator parity. B1 tốt hơn P0 ở 9/12, 3 tie; graph bổ sung 1 win so B1, 11 tie. Graph vs extra Sparrow: 1 win/10 tie/1 loss. Tổng số bộ bằng nhau nhưng WA khác do A_set khác nhau. Graph graph cap 4s sau harvest, median toàn bộ 4.26s; extra Sparrow median 3.80s, 5 timeout; B1 search 12s danh nghĩa, median bổ sung 9.95s, chưa tính P0. Không dùng số 0.79% WA thấp hơn extra Sparrow để claim causal gain. Không cùng ngân sách 120s end-to-end.

Case 000017: 12 bộ incumbent, proposal 13 bộ ~6049.87mm; cửa sổ trong 6000mm giữ 372/377 mảnh, thiếu năm. 3 direct insert sau đó repair hai pose, thành 13 bộ. Ablation 2s cùng window seed 555: direct-only thiếu 2; single repair đủ 13 (~0.54s); joint đủ 13 (~0.59s). Sparrow seed 555, probe 3s đã từng đạt 13 (~5997.49mm), extra seed khác timeout. Case 000002 extra Sparrow thắng graph. Bằng chứng cho target gần khả thi và portfolio, không bằng chứng joint graph là cần thiết.

## Data audit sau khi có máy thật
1. Fetch 1000 train theo commit BTC, ghi SHA256/manifest; không public reupload khi license chưa rõ.
2. Validate schema, finite coords, q_i integer, valid simple polygon circle positive radius, unit consistency, duplicate, transform.
3. Tính A_set, UB, estimated mảnh/instance, số đỉnh weighted q_i, perimeter/area normalized, solidity, bbox fill, aspect ratio, longest edge, angles, size dispersion, counts và entropy type. Circle riêng, không ép polygon hóa trong metric.
4. Detect family gần trùng: normalize translation/rotation/scale để tạo fingerprint shape multiset; giữ cả scale, quantities, ID metadata. Phản chiếu có thể dùng để nhóm data chống leakage nhưng không cho phép flip trong solver. Confirm near duplicate bằng edge-length/turning signatures và tolerance; không tin hash đơn thuần. Nhóm family trước split.
5. Lập histogram và stratified sample theo empirical quantile (số mảnh mục tiêu, shape complexity, area UB, sizes). 20–30 dev, 50–100 held-out theo family, ưu tiên đủ độ đa dạng. Giữ 12 cũ chỉ regression. Test locked tuyệt đối trước tune, không xem từng test để chọn threshold.
6. Stress ngoài train: circle mixed, reflex vertices, thin sliver, near-collinear, edge gap 1, wall 0, many tiny pieces, symmetry, extreme counts. ESICUP strip tests chỉ dùng đối chiếu engine, không gộp điểm thi.
7. Sau khi full scan, lưu data profile aggregate và split manifest; không cần train model nếu rule đủ tốt. Không gọi dữ liệu 12 mẫu là toàn bộ.
