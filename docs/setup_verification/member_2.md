# M2 — ML

## Setup cơ bản

- [x] Có Git; version đã kiểm tra: `2.51.0.windows.1`.
- [x] Có repo local và tạo nhánh `m2/m02-evaluation-contract` từ code Phase 2 của M1.
- [x] Có `.env` local; file này được Git ignore.
- [ ] Cấu hình editor/interpreter `.venv` Python 3.11 và xác minh imports.
- [ ] Đọc README, setup cơ bản và phân vai.
- [ ] Biết cách giữ `.env`, credentials và dataset ngoài Git.
- [ ] Đọc `docs/team_sync.md` và dùng đúng tên biến/config chung.

## Setup theo role — kết quả kiểm tra local

- Trạng thái: **runtime local đã được kiểm tra; preparation ML, tái lập từ clone sạch và cloud còn chờ**.
- Ngày kiểm tra: **05/11/2026**, múi giờ `Asia/Bangkok`.
- Người thực hiện: **Member 2 — ML**, cung cấp log lệnh trong phiên làm việc; hồ sơ được điền từ log này, không chạy lại thay cho M2.
- Commit được kiểm tra: `68ab662049d04fd92e2bf6ac7081e634787b48b1`.
- Nhánh hiện tại: `m2/m02-evaluation-contract`; base là `m1/phase2-local`, chưa merge vào `main` tại thời điểm kiểm tra.
- Hệ điều hành / terminal: Windows x64, PowerShell; container Linux `amd64`.
- Hướng dẫn: [setup chung](../team_setup.md), [dependencies/editor](../person1/setup/dependencies.md), [quy ước theo role](../role_setup.md), [contracts](../../contracts/README.md).

### Công cụ và runtime

| Thành phần | Phiên bản / kết quả |
|---|---|
| Git | `2.51.0.windows.1` |
| WSL | `3.0.3.0` |
| Docker Desktop | `4.98.0 (245422)` |
| Docker Engine | Client và Server `29.9.2`; context `desktop-linux` |
| Docker Compose | `v5.6.1` |
| Container OS | `linux` |
| Python trong container | `3.11.14` |
| Java trong container | `11.0.29` |
| PySpark trong container | `3.5.3` |

Image ID local của `bigdata-project-runtime:0.1.0`:

```text
sha256:28ace6bec4ccf1a48d91dd166fe0e492c8216246bf9fb7bc1042175f4c635491
```

Docker được cài theo user. Terminal ban đầu chưa nhận lệnh `docker`; M2 đã thêm thư mục CLI vào PATH của terminal hiện tại:

```powershell
$dockerBin = Join-Path $env:LOCALAPPDATA 'Programs\DockerDesktop\resources\bin'
$env:Path = "$dockerBin;$env:Path"
```

### Lệnh kiểm tra và kết quả

| Lệnh | Kết quả M2 cung cấp |
|---|---|
| `docker version` | Có cả Client và Server |
| `docker compose version` | `v5.6.1` |
| `docker info --format '{{.OSType}}'` | `linux` |
| `docker compose config --quiet` | Thành công, không báo lỗi |
| `docker compose build dev` | Build image thành công |
| `docker compose run --rm spark-test` | **PASS**; `rows=10`, `worker_sum=55`; versions khớp baseline |
| `docker compose run --rm -T dev pytest -q tests/environment tests/ingestion tests/contracts tests/processing` | **76 passed, 2 warnings**, trong `25.81s` |
| `docker compose run --rm quality` | **PASS**; Black báo `20 files would be left unchanged`, Flake8 không báo lỗi |

Hai CSV synthetic fixture đã được đưa về LF theo `.gitattributes` trước khi chạy tests. Hai warning pytest là lỗi quyền ghi cache tại `.pytest_cache/v/cache`; tests vẫn hoàn tất thành công.

### Phạm vi xác nhận và công việc còn lại

- **Runtime chung:** Python/Java/PySpark khớp baseline của M1; Spark smoke, environment, ingestion, contract và processing tests hiện có đã pass trên máy M2.
- **Tích hợp dữ liệu với M1/M3:** chưa chạy consumer validator riêng của M2 trên Silver thật; chưa xác nhận contract acceptance hoặc tích hợp end-to-end với M3. Tests hiện có chưa xác nhận module ML.
- **Tái lập từ clone sạch:** chưa thực hiện; lần kiểm tra này dùng working copy hiện tại.
- **ML fixture/validator:** chưa có `silver_ml_fixture`, expected split/interactions/maps/labels và tests riêng của M2.
- **Evaluation protocol:** chưa tạo/freeze windows, weights, candidates, evaluation population và final-test policy trong config ML.
- **Backup drill:** chưa thực hiện runbook vận hành của M1.
- **Cloud:** chưa xác minh Cloud CLI/ADC/IAM hoặc GCS/Dataproc trên máy M2. Quyền cần kiểm tra khi tích hợp gồm đọc Silver, ghi ML artifacts và quyền backup theo phân công; xem [access matrix](../access_matrix.md).
- **Tiếp theo:** chuẩn bị evaluation protocol và ML fixture/expected results, xin review M1/M3, rồi triển khai temporal preparation và tests chống leakage.
- **Xác nhận:** M2 đã cung cấp kết quả chạy local; review độc lập của thành viên khác còn chờ.
