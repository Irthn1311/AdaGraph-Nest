# Tích hợp đóng góp của thành viên

| Nhánh đã đọc | Commit | Quyết định |
|---|---|---|
| `docs/team-onboarding` | `68bcef5` | Đã là tổ tiên của checkpoint A2. |
| `fix/readable-team-benchmarks` | `c633f97` | Đã là tổ tiên của checkpoint A2. |
| `feat/linux-sota-a2` | `780cc68` | Tích hợp kernel C++20 vào arm Windows `team-native`, commit `fd7e355`. |

Kernel của thành viên khởi tạo theo motif, tile và interleave. Sau khi có layout đầu, nó thử thêm kit, ép strip rộng hơn về đúng chiều dài và đổi trọng số vùng xung đột. Các heuristic double bên trong dựng proposal. Adapter Windows chỉ ghi điểm quota có exact-byte token từ oracle Python, trong Job và lease. Nó dùng binary build trước và mặc định một thread. Arm đo so ghép cặp được đặt trong C2 component với Cardinal-Direct A1 và các arm A3–A4. [Commit gốc](https://github.com/Irthn1311/AdaGraph-Nest/commit/780cc68dcac6e5a1c6560562c5b6e6a44742e7a4) · [Mã đã tích hợp](https://github.com/Irthn1311/AdaGraph-Nest/commit/fd7e35559bb4d491ddaaa979665d37007ea2a515)

Bản Windows qua 5 test tập trung gồm fixture polygon lõm với disk, proposal chồng lấn, quá hạn và cleanup chưa xác nhận. Branch A3–A4 qua CI tại checkpoint `fd7e355`. Branch nguồn có sáu lỗi lúc thu thập test trong cấu hình CI cũ, gồm phụ thuộc `spyrrow` và import `scripts`. Đây là kết quả của lần CI đó. [CI nhánh nguồn](https://github.com/Irthn1311/AdaGraph-Nest/actions/runs/50310826437) · [CI checkpoint tích hợp](https://github.com/Irthn1311/AdaGraph-Nest/actions/runs/50447990007)

POSIX runner và thay đổi broadphase của reference ở nhánh nguồn cần qualification riêng. `RLIMIT_AS` giới hạn từng tiến trình, trong khi profile Windows đang báo cap toàn Job. Bộ lọc edge box làm rộng hộp ra ngoài để giảm phép tính exact, nhưng reference dùng cho campaign đã đóng băng. Phép thử phù hợp tiếp theo là kiểm tra Linux process tree và kiểm đầy đủ `VerifyResult` của lọc edge box khi opt-in.

C2 component ở 30 giây cho `team-native` 349 bộ và 46,273495 m² WA. A1 cùng panel đạt 351 bộ và 45,028836 m². Arm thành viên thắng `set_000205.json` với 18 so với 17 kit và `set_000326.json` với 31 so với 26 kit. Nó hòa 11 và thua 7 ca. Cả 20 output qua oracle. Vì cơ chế admit ở cuối native action, thời gian commit cuối chỉ phản ánh lúc nghiệm được xác minh. `set_000326.json` có mức giảm WA lớn nhất trong hai ca thắng và là ca được chọn cho replay 120 giây trên một P-core. [Kết quả ghép cặp 30 giây](COMPONENT_ABLATION.md)

Trong replay đó, `team-native` dừng ở nghiệm rỗng hợp lệ và A1 đạt 16 bộ. Cả proposal cuối lẫn snapshot dự phòng bị cắt trong reference verifier. Hai Job đã dọn xong và token đều rỗng. Phép so C4 dùng seed `306331`, còn screen C2 dùng `306321`. Kết quả chỉ ra một trường hợp mất toàn bộ quota ở admission và giữ arm thành viên ở chế độ đối chứng. [Replay 120 giây](CONTROLLED_REPLAY.md)

Hậu kiểm sau deadline trên một E-core nhận đủ 32 bộ ở proposal cuối và 31 bộ ở snapshot. Hybrid-fit và reference khớp đầy đủ token trên cùng byte. Wall chẩn đoán của hybrid-fit là 2,570 và 3,481 giây. Reference mất 25,186 và 24,169 giây. Điểm của lượt 120 giây giữ 0 bộ. [Receipt hậu kiểm](EXPERIMENT_LEDGER/team-cutoff-diagnostics.json)

Commit `4a989e4` thêm `--native-library` để dùng hybrid-fit qua cùng bridge Job, kiểm đúng problem, quota và hash output trước cutoff. Phép so fresh bổ sung trên `set_000326.json` đạt **31 bộ** với tùy chọn này, **0 bộ** ở team reference và **15 bộ** ở A1. Tất cả qua recheck cuối. Giữ đối chứng này ở phạm vi một input và một seed. [Kết quả](CONTROLLED_REPLAY.md)

## Build trên Windows

```powershell
g++ -O3 -std=c++20 -pthread -static src/adagraph_nest/r07/cpp/sota_solver.cpp -o sota_solver.exe
python -m adagraph_nest.r07.sota_native set_000123.json --backend-path ./sota_solver.exe --work-dir ./team-run --seconds 28.75 --seed 306321 --threads 1
```

Để chấm benchmark, dùng outer 30 giây và oracle cuối từ harness. Chạy trực tiếp lệnh trên dùng thời gian solver 28,75 giây như manifest C2. Muốn bật hybrid-fit, thêm `--native-library <đường-dẫn-DLL>`. Dùng cùng binary và seed khi so với chế độ reference mặc định. Executable và DLL build cục bộ có hash trong build provenance.
