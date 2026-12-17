# Tái lập AdaGraph-Nest v0.5

Mã và cấu hình đối chứng nằm trong nhánh công bố. [protocol.json](protocol.json) ghi tham số của từng arm, seed, thứ tự ghép cặp, deadline và SHA-256 của backend. [aggregate.json](aggregate.json) ghi điểm từ verifier tham chiếu, phân tổ thí nghiệm và SHA-256 của từng ledger gốc.

## Chuẩn bị

Dùng Windows 11 với Python tương thích R0.7 và tạo venv từ pyproject.toml. Harness dùng Windows Job Objects để giới hạn thời gian, CPU và bộ nhớ cây tiến trình. Thiết lập PYTHONPATH trỏ tới thư mục src của phiên bản cần chạy. Môi trường Spyrrow dùng extension Windows và Python khớp pin của native_engines.py.

- PackingSolver dùng bản Windows tại commit 43062ab1acda30b605fb406e0318a6a2eee1dbb0. [PackingSolver irregular](https://fontanf.github.io/packingsolver/irregular.html)
- Sparrow dùng tag v0.3.0 tại c5e64b3b7a0e102de851f44c1f8dd2520a30633b. Biên dịch cargo build --release --locked. Ghi hash tệp chạy của máy tái lập cùng Cargo.lock. [Sparrow](https://github.com/JeroenGar/sparrow/tree/v0.3.0)
- Nhánh Shadoks dịch chuyển dùng Python từ 8f392fa463735a346a9746a33101708aad4c91ca. [Shadoks CG:SHOP 2024](https://github.com/gfonsecabr/shadoks-CGSHOP2024)
- Bản v0.4 công khai có cùng cây src, scripts, tests và pyproject.toml với baseline implementation được đo. Có thể chạy module solve từ worktree tại public-v0.4 và dùng đúng đối số trong manifest. Định danh commit công khai và định danh commit implementation được lưu riêng. [Checkpoint v0.4](https://github.com/Irthn1311/AdaGraph-Nest/tree/public-v0.4)

## Dữ liệu

Dùng các input huấn luyện chính thức do ban tổ chức cấp nếu có quyền truy cập bộ đó. scripts/r07/v05_official_eda.py kiểm tra đủ 1.000 tệp và xuất cả bảng cận lẫn các strata phát triển. scripts/r07/v05_external_sources.json ghi nguồn và pin SHA-256 cho hình học có phép. scripts/r07/v05_external_data.py dựng input R0.7 từ các tệp nguồn và thực hiện sàng lọc giao hình học. Chạy --help để xem đường dẫn dữ liệu đầu vào được yêu cầu. Input so sánh phải qua parser R0.7 trước khi đo. [Nguồn và phạm vi phân phối](dataset-provenance.json)

## Chạy và đối chiếu

1. Chọn một phase trong protocol.json. Thay placeholder bằng executable, model nội bộ nếu arm cần, và đường dẫn của môi trường tái lập. Tạo manifest với input và SHA-256 chính xác. Giữ lịch và ngân sách giống nhau giữa các arm.
2. Chạy python -m adagraph_nest.r07.benchmark MANIFEST OUTPUT. Các đối chứng chạy tuần tự. Thời gian của solver được đo từ lúc khởi động process. Lượt recheck độc lập sau đó có giới hạn riêng.
3. Kiểm tra deadline, cleanup, token và liên kết byte SHA-256 trong từng thư mục verify-0001. Dùng WA từ external recheck để so cặp theo cùng input, seed và ngân sách. Các gain theo thời gian cần khớp chuỗi sự kiện đã đối soát.
4. Với BKS, dùng python -m adagraph_nest.r07.v05_bks --help và ghim SHA-256 của runs.jsonl. Lệnh verify kiểm tra lại capsule bằng đúng input và byte kết quả. Tối ưu được chứng minh khi n đã xác minh bằng cận có chứng nhận của mô hình chuẩn cục bộ.

Gói công khai chứa cấu hình, metadata nguồn và bằng chứng tổng hợp. Các ledger có hình học, các capsule BKS và mô hình chứa dấu vết dữ liệu huấn luyện nằm trong kho thực nghiệm có kiểm soát. Kết quả của checker chính thức cần được xác nhận riêng.

Các helper replay và tổng hợp trong thư mục này dùng cấu trúc workspace của chiến dịch và cần artifact cục bộ tương ứng. `holdout-verified-scores.json` cho phép kiểm tra lại bảng ghép cặp 30/120 giây và đường gain theo thời gian từ dữ liệu đã lọc. Dùng `execution-environment.json` để đối chiếu model, Python và giới hạn đo giữa các máy.
