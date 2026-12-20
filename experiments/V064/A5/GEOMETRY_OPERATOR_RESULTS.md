# Cơ chế hình học và sửa bố cục

A5 bổ sung quota frontier để thử `k+1` từ incumbent đã admit. Nó kiểm các vị trí khả dĩ của mảnh thiếu quota và có thể dời một blocker của nguồn. Kernel v4 của Khoa và NestCore của Phát là hai đường tìm kiếm C++ bổ sung với neighborhood và chi phí khác nhau.

## Quota frontier

1. Worker bind SHA-256 của wire và nhận đúng đích `k+1`. Mỗi type được dựng từ proper rotation theo đỉnh đầu của polygon hoặc tâm disk. Source qua strict audit, được nudge tường hoặc chiếu khe sát biên nếu nằm trong dải sửa hẹp. Trim nguồn và dời blocker dùng chung allowance tối đa hai pose, trong đó chỉ có một lượt chủ động dời blocker cho mỗi sweep. [Dựng trạng thái](../../../src/adagraph_nest/r07/v063_state.py) · [Worker](../../../src/adagraph_nest/r07/v064_search.py)
2. Type thiếu được xếp theo số góc có khả năng khớp strip chia cho số bản cần đặt, sau đó theo số góc có thể nằm trong tấm và kích thước hộp. Polygon thử tối đa hai góc thường gặp ở nguồn và các góc cardinal. Disk dùng một góc. Các feature này dùng để xếp thứ tự thử.
3. Probe thử khoảng trống giữa các hộp gap-padded, rồi thử anchor tiếp xúc và một số anchor lọt trong hộp của hàng xóm. Kiểm tra geometry strict trên các hàng xóm từ spatial index chấp nhận pose khi cả wall và quan hệ cặp đều `COMPATIBLE`. Cách sinh anchor cho phép tận dụng concavity dù hai AABB giao nhau.
4. Nếu một ứng viên chỉ vướng một pose nguồn, worker thử chuyển blocker sang anchor khác rồi chèn cả hai. Nếu quét lần đầu hụt quota, nó có thể thử hướng đối diện trong cùng lease. Proposal chỉ được serialize khi đủ mọi type. [Sinh góc và anchor](../../../src/adagraph_nest/r07/v064_geometry.py) · [Quota, blocker và cutoff](../../../src/adagraph_nest/r07/v064_search.py)

| Fixture hoặc replay đã định nghĩa | Điều được kiểm bằng assertion |
|---|---|
| Disk tăng từ 2 lên 3 bộ | Python oracle nhận layout mới. Một pose nguồn được dời. Tắt relocation trong cùng fixture dẫn đến `sampled_frontier_exhausted`. |
| Polygon thanh dài ở góc nguồn nghiêng | Contact probe tạo 2 bộ `VALID` bằng góc ngoài cardinal và giữ nguyên pose nguồn. |
| Disk gần tường và clearance ở ngưỡng epsilon | Layout nguồn qua reference. Sửa và audit lại seed trước khi tạo đủ 3 bộ. |
| Polygon xoay với disk có quantity 2 | Đủ quota từng type và hai lần cùng seed trả cùng byte. |
| Thiếu quota, sai hash hoặc trễ | Worker giữ trạng thái miss, import failure hoặc deadline riêng. Job wrapper có test kiểm exact output với verifier độc lập. |

Các fixture xác định điều kiện mà từng toán tử được dùng. Hụt trên danh sách góc/anchor hữu hạn có phạm vi của probe và layout nguồn đó. [Fixture và assertions](../../../tests/r07/test_v064_search.py)

## Cơ chế C++ có thể bổ trợ

| Solver | Cơ chế quan sát trong mã | Biến cần tách khi đối chứng |
|---|---|---|
| Team-native v4 | Ghép motif, tile/interleave, thêm kit rồi thử nén strip mở rộng, giảm chồng lấn với loss có trọng số. V4 cắt sớm khi loss đã vượt ngưỡng của phép thử và chỉ micro-polish các dịch chuyển nhỏ gần nghiệm. Có thể bắt đầu bằng pose nguồn di động. | Chi phí dựng motif, thời gian tới quota nội bộ, native restart, số proposal early/final và verified gain. D1 tách cold/warm với cùng kernel. |
| NestCore | Chọn góc từ cạnh và hộp định hướng, ghép motif có đối xứng 180°, dựng BLF và dùng spatial grid cho broad phase. Surrogate disk hỗ trợ xếp hạng thử dịch chuyển trong GLS. Native self-check và independent admission kiểm đầu ra trước khi tính điểm. | Chi phí preprocessing/BLF so với separator và compression. Cần so khả năng bổ trợ trên nhóm lặp theo type, quota dày và polygon lõm. |
| D4 repair | Dựng pool hữu hạn và dùng quan hệ conflict/compatibility sau strict import. Quota frontier thử insertion trực tiếp trên snapshot và chỉ dời một blocker. | Số type thiếu, thời gian dựng pool/graph, số pair checks, thời điểm có proposal và tỉ lệ admit trên cùng witness. |

Team-native và NestCore đều đưa candidate qua bước tự kiểm nội bộ, còn verifier độc lập xác nhận thành công trên tấm R0.7. [Kernel v4](../../../src/adagraph_nest/r07/cpp/v064_sota_solver.cpp) · [NestCore preprocessing](../../../nest_cpp/src/preprocess.hpp) · [NestCore geometry](../../../nest_cpp/src/geometry.hpp) · [NestCore search](../../../nest_cpp/src/search.hpp)

Ở A3, replay ba witness từng có `reference_not_clean` đã qua import trong 12 lượt frontier/blocker của D4/D5. Tám lượt hết giờ ở graph, bốn lượt hụt quota pool hoặc đã duyệt hết pool, và 0/12 có next-kit qua oracle. D1 dùng cùng witness cho các arm để đo quota frontier trước khi dành công cho neighborhood lớn hơn. [Repair A3](../../V063/A3-A4/LNS_AND_BLOCKER_REPAIR.md) · [Replay hình học A3](../../V063/A3-A4/GEOMETRY_STATE_RECONCILIATION.md)

## Căn cứ chọn cơ chế

- Egeblad, Nielsen và Odgaard dùng guided local search để thoát cực trị cục bộ bằng cách đổi trọng số các xung đột. Trong A5, phép đo hữu ích là đếm gain sau cả phí dựng hoặc sửa layout. [Fast neighborhood search](https://doi.org/10.1016/j.ejor.2005.11.063)
- Sparrow giải strip packing bằng các pha exploration và compression, lặp các bài toán khả thi và tách chồng lấn. Việc thử strip lớn rồi nén của kernel C++ phù hợp để đối chứng tại đúng đích quota của tấm cố định. [Gardeyn, Vanden Berghe và Wauters](https://arxiv.org/abs/2509.13329)
- No-fit polygon biểu diễn miền dịch chuyển cấm cho mỗi cặp góc cố định. Anchor theo hộp của quota frontier rẻ để sinh. NFP có thể là ablation nếu evidence chỉ ra các vùng lõm có giá trị liên tục bị bỏ sót và số query lặp đủ để bù chi phí dựng hình, offset clearance và xử lý suy biến. [Bennell và Song](https://doi.org/10.1016/j.cor.2006.02.026)

## Nơi đọc kết quả theo pha

D1 ghép `d1-geometry`, `d1-d4`, `d1-widen` và `d1-direct` theo witness, đích, allowance và seed. Khi có miss, đọc phase của worker, `missing_types`, sampled orientation coverage, số probe gặp blocker và stage cutoff. Khi có proposal, điểm `k+1` lấy từ admission và recheck đúng byte.

`COMPONENT_ABLATION.md` và `STAGNATION_ESCAPE_RESULTS.md` là nơi đối chiếu kết quả D1. D2 và D3 cần trace action để đo số lần policy thật sự gọi geometry, số gain và thời gian đã dùng sau plateau. Chênh lệch tổng WA của một portfolio phản ánh cả menu, lịch cấp thời gian và admission. Đọc cùng `DECISION_POLICY_EVALUATION.md`, `INTEGRATED_120S_RESULTS.md` và `EXPERIMENT_LEDGER/results.csv` khi pha tương ứng đóng. [Recipe từng pha](../../../scripts/r07/v064_campaign.py) · [Danh mục ca](CASE_REGISTRY.json)

## D1 · Replay 30 block ghép cặp

Receipt của cả 30 lượt engine D4 ghi strict seed clean và không bỏ pose ở bước dựng seed. Cả 30 lượt quota frontier cũng không bỏ pose và có tập residual issues rỗng. Ở engine D4, 20 lượt thiếu quota trong pool đã lấy mẫu, 10 lượt vét cạn pool. Quota frontier vét cạn frontier ở 28 lượt và sinh hai proposal được oracle công nhận. Cả hai block thành công cũng có gain ở direct.

| Thành phần · trung vị trên các receipt có mẫu | D4 | Quota frontier |
|---|---:|---:|
| Fit wire → pose | 1,896 s | 1,928 s |
| Kiểm seed | 2,984 s | 2,915 s |
| Graph | 1,066 s | — |
| Frontier | — | 0,433 s |

Ở panel này, nguồn đã vào được working representation. Bước lấy mẫu ứng viên và phạm vi vùng repair là giới hạn còn quan sát được. Receipt tách phase fit và seed audit theo đồng hồ của từng worker. Các median theo phase không nên cộng thành median của cả action. Kết quả không đưa được hình học đã thử ra khỏi nhóm ca direct giải được và nên ưu tiên tăng chất lượng pool trước khi mở graph lớn hơn. [D1 theo operator](STAGNATION_ESCAPE_RESULTS.md) · [Thống kê retention theo lượt](EXPERIMENT_LEDGER/d1-retention.csv)

20 lượt engine D4 thiếu quota trong pool thuộc 10 input. Có 64 lượt xuất hiện của type thiếu ứng viên, đều là polygon lõm theo feature đã ghi. Trong 28 lượt quota frontier vét cạn, trung vị còn thiếu chín type và 19,5 pose. Cả 282 lượt xuất hiện của type thiếu đều có ít nhất một góc đã thử nằm vừa tấm. Trong đó 258 lượt không có góc thử vừa một strip đã lấy mẫu. Đếm theo type trong mỗi block, nên hai seed trên cùng input có thể đóng góp cùng một type. Các số liệu chỉ ra nhu cầu thử mở rộng vùng chèn bằng neighborhood nhiều pose hoặc dùng contact anchors tận dụng góc lõm. Chúng chưa xác định được mức đóng góp riêng của độ lõm hoặc chứng minh k+1 bất khả thi.
