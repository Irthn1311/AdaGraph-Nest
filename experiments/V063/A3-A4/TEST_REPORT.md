# Báo cáo kiểm thử

| Phạm vi | Kết quả đã chạy |
|---|---|
| C0 tích hợp ba đường reference, 4 input | 12/12 đầu ra qua external recheck. |
| C0 tích hợp năm arm admission, 4 input | 20/20 đạt external recheck. Receipt ghi 32 lần sử dụng hybrid thực tế. |
| Windows focused lúc khóa C1 | 98 đạt, 3 skip theo điều kiện build cục bộ. |
| Windows focused có DLL A2 và executable đội | 81 đạt, gồm team native, admission, fit/wall, ABI, fallback và Job timeout. |
| GitHub Actions tại `fd7e355` | Windows 723 đạt, 62 skip. Ubuntu legacy smoke thành công. |
| GitHub Actions tại `6377486` | Windows 723 đạt, 62 skip. Ubuntu legacy smoke thành công. |
| Suite Windows sau khi C5 đóng, có DLL A2 và executable đội | 757 đạt, 28 skip. Thời gian 155,64 giây. |
| Ma trận đã đối chiếu C0–C5 | 1.294/1.296 lượt hợp lệ. Hai terminal failure ở C3 giữ điểm phạt. Sáu attempt gián đoạn C3 giữ riêng trong SQLite. |

```powershell
$env:PYTHONPATH = (Resolve-Path src).Path
python -m pytest -q tests/r07/test_sota_native.py tests/r07/test_v063_hybrid.py tests/r07/test_v063_verify_worker.py tests/r07/test_v063_fit_wall.py tests/r07/test_v062_native_verifier.py tests/r07/test_isolated_verify.py
```

Để chạy cả nhánh native cục bộ, trỏ `AGN_V062_TEST_LIBRARY` và `AGN_TEAM_NATIVE_EXE` tới các build đã chuẩn bị. Dùng oracle độc lập của harness khi chấm mỗi lượt. [Build](BUILD_PROVENANCE.json) · [CI](https://github.com/Irthn1311/AdaGraph-Nest/actions/runs/50447990007)
