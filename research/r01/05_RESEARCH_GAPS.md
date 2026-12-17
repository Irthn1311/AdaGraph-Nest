# 05 — Research gap và giới hạn novelty

## Trùng lặp cần ghi nhận
- Pair clustering: Elkeran [R13]; periodic layout: Costa [R17], Nielsen [R18].
- Global collision-driven feasibility: Umetani [R10], Imamichi [R11], Sparrow [R14].
- Compatibility graph + GNN: Smart Nesting [R19].
- Failure-aware pocket/blocker neighborhood + learned graph policy: GeoNest [R20].
- Geometry-aware learned policy/rotation: [R25,R26].
- Adaptive operator selection/portfolio: [R21–R24].

**Quan điểm:** không đủ nói "xây graph rồi chia agent" là khoa học mới. GeoNest gần đặc biệt: cần đọc full method xem nó đã có joint target, conflict candidates, fixed pieces, repair subproblem ra sao; nếu có tương đương thì khác mục tiêu set chỉ là adaptation. Không kết luận novelty từ abstract.

## Candidate contribution (chưa chứng minh)
C1 — Set-aware target escalation: trực tiếp quản lý mục tiêu n+1, số lượng thiếu theo type, ưu tiên hoàn thành trọn bộ thay cho area utility. Kết hợp lấy proposal gần hợp lệ và global separation. Đây là adaptation hợp lý; mới hay không cần survey repeated assortment/kit packing.
C2 — Demand-aware motif reuse: tạo soft motifs có vector demand và compatibility under rotation, cho phép reuse với giới hạn counts rồi tháo để repair. Khác ép all kits làm tile; lợi ích giả thuyết là giảm search space nhưng không khóa nghiệm.
C3 — Joint deficit neighborhood selection: theo candidate pose groups, union blocker và mutual conflicts, solve nhiều loại thiếu trong cùng một neighborhood bounded. Nếu single repair đủ hiệu quả thì complexity này không đáng. Cần so GeoNest, generic LNS, random matched-size, exact candidate graph.
C4 — Time-aware decision policy: dự đoán giá trị của operator theo state còn bao lâu, cost và khả năng hoàn thành bộ; learn nhẹ nội bộ. ALNS/bandit đã có; điểm mới nếu chứng minh signal đặc thù target-set hiệu quả hơn controller thường.

## Đề xuất câu hỏi nghiên cứu
RQ1. Mục tiêu complete-set tạo ra failure modes nào mà fixed-item strip solver không nhắm tới?
RQ2. Motif mềm đa type có tăng valid n trong cùng budget hay chỉ cải thiện start?
RQ3. Joint missing-copy neighborhood giúp khi nào so direct/single/LNS không graph?
RQ4. Controller có nhận ra case cần tiếp tục toàn cục thay vì repair không?
RQ5. Sự khác biệt có tái lập trên family chưa thấy, runtime machine thật và checker không?

## Điều không hứa
Không claim state-of-the-art, tối ưu toàn cục, first graph nesting, first AI nesting, "learn tự động" nếu chỉ có rule. Một hệ thống thi tốt không nhất thiết có novelty học thuật. Ưu tiên hiệu quả và tính hợp lệ; sau cuộc thi có thể làm thesis/paper nếu đủ review và evidence.

## Novelty matrix cần hoàn thiện sau đọc sâu
Hàng: R13,R14,R17,R18,R19,R20,R25,R26 và nghiên cứu repeated assortment mới tìm. Cột: objective complete sets; rectangular fixed sheet; circle support; continuous rotation; variable n; repeated multi-type motif; explicit missing counts; joint candidate conflicts; destroy/repair; online adaptive controller; deadline. Giá trị chỉ Yes/No/Unclear với trang/section; không gán No vì abstract không nhắc.
