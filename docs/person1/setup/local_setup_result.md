# Kết quả setup local

Ngày: 2026-11-02 (Asia/Saigon). Phạm vi: máy Windows hiện tại, Docker Linux containers `amd64`.

Trạng thái: **PASS — đã chạy trọn `scripts/setup_team.ps1` trên máy hiện tại**. Không thay thế xác nhận của M1/M2/M3 hoặc clean-clone reproduction trên máy khác.

| Công cụ | Phiên bản thực tế | Kết quả |
|---|---|---|
| Git | 2.50.1.windows.1 | Đã có, giữ nguyên; chạy được |
| Docker Desktop / Engine | 4.48.0 / 28.5.1 | Đã có, Linux daemon chạy được |
| Docker Compose | 2.40.0-desktop.1 | Đã có, Compose config/build PASS |
| Google Cloud CLI | 591.0.0 | Đã cài portable và kiểm tra version/activation |
| BigQuery CLI | 2.1.41 | Đi kèm Cloud CLI; `bq version` PASS |
| Python | 3.11.14 | Trong container, đúng toolchain lock |
| Java | 11.0.29 | Trong container, đúng toolchain lock |
| Spark / PySpark | 3.5.3 | Trong container, đúng toolchain lock |

Google Cloud CLI Windows archive đã đối chiếu SHA-256: `f011188d735a63ee5278ce41e6f1a9388dbd17232238be31a1c2cfc39933bada`.

| Kiểm tra | Kết quả |
|---|---|
| Installer chạy lại khi Cloud CLI đã có | Nhận đúng 591.0.0, giữ nguyên cài đặt |
| Session activation `activate_tools.ps1` | `gcloud` và `bq` chạy được trong terminal |
| Container build / pip hash check / pip check | PASS; không có dependency hỏng |
| Black / Flake8 | PASS |
| Spark smoke | PASS; 10 dòng, Python worker sum 55, Parquet round trip 10 dòng |
| Environment tests | 3 passed: UTC/invalid timestamp, NumPy trong worker, shared YAML config |
| PowerShell script syntax | PASS |
| Repository files / Markdown links / JSON syntax | PASS |

Image hiện tại sau cập nhật cách copy runtime: `bigdata-project-runtime:0.1.0`, ID `sha256:5597bf6d7b369bdf76d2791a5ae1692fbc117073db8abcd93ba70f7fadb48f3a`.

Đã bỏ Docker ignore file theo yêu cầu, giữ `.gitignore` cho Git và chuyển Dockerfile sang `COPY` các đầu vào runtime cụ thể. Build PASS; 3 environment tests chạy trực tiếp từ image PASS; kiểm tra `.env`, `.tools`, `.git`, `credentials`, `secrets` không có trong image PASS. Khi chạy không có bind mount, pytest cảnh báo không ghi được cache vào workspace; không ảnh hưởng kết quả tests.

Git/Docker có sẵn được giữ nguyên; CLI được cài dưới `.tools/` và chỉ thêm vào PATH khi activate terminal. Python/Java/Spark của host không được thay đổi. `.env` local được tạo từ mẫu nếu chưa có; cloud resource values vẫn để trống.

Chưa thực hiện đăng nhập tài khoản cloud, cấu hình IAM/Billing, tạo cluster Dataproc hoặc tải dataset.

Linux/macOS và GitHub-hosted workflow chưa được chạy trong lần xác minh này. Các thành viên làm theo [hướng dẫn setup team](../../team_setup.md) và ghi kết quả máy riêng.

## Recheck phạm vi setup — 2026-11-02

Đối chiếu foundation guide mục 2–4 và general plan M01–M03: Git, Docker/Compose, Cloud CLI/bq, Python/Java/Spark, YAML/config và pytest/Black/Flake8 đều phục vụ yêu cầu môi trường chung. Chỉ có một runtime image; các service Compose dùng image này cho shell và checks. Dependency chuyên môn được thêm sau theo role.

Đã gộp hướng dẫn cài đặt về `team_setup.md`, bỏ `.gitkeep` ở các thư mục đã có code, sửa chú thích `.env` và kiểm tra thêm `bq` khi installer phát hiện SDK đã tồn tại. Đã ghi rõ cách chọn required CI checks khi có path filter.

Chạy lại `scripts/setup_team.ps1`: PASS toàn bộ, gồm existing gcloud/bq, build, quality, Spark smoke, 3 environment tests và repository check. Setup không tự chạy pipeline, tạo tài nguyên cloud hoặc cấp IAM. Templates contract/governance là chuẩn bị cho các bước của plan, chưa phải các deliverable đó đã hoàn thành.
