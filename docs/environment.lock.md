# Phiên bản môi trường chung

Status: **baseline local được chọn cho setup 2026-11-02; chờ team tái lập/review và xác minh cloud**. Phiên bản có thể đọc bằng máy ở `configs/toolchain.lock.json`. Đây chưa phải chứng nhận hoàn tất foundation W1.

| Thành phần | Baseline local / trạng thái | Người chuẩn bị / kiểm tra |
|---|---|---|
| Python | 3.11.14 trong container | M1 + M2 |
| Java | Temurin 11.0.29 trong container | M1 + M2 |
| Spark / PySpark | 3.5.3 trong container | M1 + M2 |
| Docker / Compose và base image digest | Compose >= 2.24; Linux containers; digests phía dưới | M1; cả ba xác minh |
| Dataproc image đầy đủ và region hỗ trợ | Target `2.2.88-debian12`; chưa chạy cluster/kiểm tra region | M1 |
| Google Cloud CLI / bq | 591.0.0; bq đi kèm archive đã khóa SHA-256 | M1 + M3 |
| Dependency runtime chung / lock | `requirements/common.in` và `common.txt`, cài có hash | M1; M2/M3 kiểm tra phần sử dụng |
| Entry point / editor | `requirements.txt` include cùng lock; `.venv` Python 3.11 cho imports/tests local | M1 |
| Dependency chuyên môn | Chưa tạo theo role | Owner role, ràng buộc runtime chung |
| BigQuery connector có version hoặc GCS Parquet load API | Chưa chọn | M1 + M3 |

Theo foundation guide, M1 cung cấp Docker/Compose để giảm khác biệt máy. M2 tái lập từ clone sạch; cả ba xác minh. Tự setup máy riêng không có nghĩa tự chọn Spark/Python/Java khác nhau.

Lock dependencies đã bổ sung Windows marker cho `colorama==0.4.6` và resolve
đa nền tảng; các version Linux hiện tại giữ nguyên. `.venv` editor trên máy
đã kiểm tra dùng Python 3.11.13 đang có; runtime chuẩn trong container vẫn
là Python 3.11.14 / Java 11.0.29 / PySpark 3.5.3. Xem [dependency recheck](person1/setup/dependencies.md).

## Runtime và dependencies đã chọn

- Kiến trúc: `linux/amd64`; timezone: UTC; local Spark: `local[2]`, driver memory `1g`, shuffle partitions `4`.
- Python base: `python:3.11.14-slim-bookworm@sha256:65a93d69fa75478d554f4ad27c85c1e69fa184956261b4301ebaf6dbb0a3543d`.
- Java stage: `eclipse-temurin:11.0.29_7-jre-jammy@sha256:88f8545b78c72f0233157a6a36d63dfb8a448891cff38f661ee0fe38ccb53d4b`.
- QA: pytest 8.3.4, Black 24.10.0, Flake8 7.1.1; hỗ trợ chung: NumPy 1.26.4, PyYAML 6.0.2, python-dotenv 1.0.1. Dependency gián tiếp khóa trong `common.txt`.
- Phase 2 local (04/11): thêm google-cloud-storage 3.4.1 vào cùng lock; giữ nguyên các version đã có. Docker build/pip check, Spark Silver và package rehearsal local đã chạy; chưa xác minh Dataproc/GCS thật. Evidence ở [Phase 2 results](person1/ingestion/phase2_results.md).
- Git >= 2.28 và Compose >= 2.24 cần tương thích; không bắt mọi máy dùng cùng patch Git/Docker. Runtime và Cloud CLI dùng đúng baseline.

[Dataproc 2.2 table](https://docs.cloud.google.com/managed-spark/docs/concepts/versioning/image-release-2.2) ghi Spark 3.5.3, Python 3.11 và Java 11 cho target image line. Patch Python/Java và Spark do Google patch có thể khác container local; vẫn cần cloud smoke. Các ví dụ Spark 3.5.6 trong plan được kiểm tra API cần dùng bằng environment tests trên 3.5.3, không tự đổi version theo link ví dụ.

Cloud CLI Windows dùng archive portable có Python riêng. URL/hash được khóa trong `toolchain.lock.json`, lấy từ [archive table của Google](https://docs.cloud.google.com/sdk/docs/downloads-versioned-archives). Nó không thay Python chạy Spark.

Base image đã khóa digest và pip kiểm tra hash. Apt packages có thể cập nhật khi rebuild; nếu cần image giống từng byte cho milestone, chia sẻ cùng image digest và ghi nó trong evidence.

## Evidence cần có trước freeze

- Python/Java/Spark thực tế local và Dataproc tương thích; ghi rõ patch version/digest và khác biệt đã kiểm tra.
- Output `git --version`, `docker --version`, `docker compose version`, `gcloud version` và các lệnh phiên bản trong container.
- Lock dependencies được tạo từ môi trường dự án, không từ global environment cá nhân.
- Spark sanity: tạo session và xác nhận `spark.range(10).count() == 10`; fixture tests áp dụng cho role.
- Cách build package Python, SHA-256 package, cách phân phối config qua `--py-files`/`--files`, URI/checksum config và tên config driver đọc.
- Command, commit SHA, image digest và hạn chế trong setup record; M2 tái lập độc lập.

Kết quả đã thực hiện ghi trong [local setup result](person1/setup/local_setup_result.md); phần package/config distribution, IAM và cluster thật vẫn chờ triển khai. Ghi quyết định vào [decision log](decision_log.md); thay đổi baseline cần issue/affected-owner review và chạy lại kiểm tra thích hợp. Làm theo [setup cả team](team_setup.md) để tái lập.
