# Big Data Project

Khung repo cho team 3 người thực hiện dự án E-Commerce Clickstream Analytics và Batch Recommendation.

Repo cung cấp runtime Python/Java/Spark chung, setup Google Cloud CLI, quy ước Git/config và hợp đồng bàn giao. Công cụ chuyên môn được thêm theo role, dưới ràng buộc phiên bản chung; M2 tái lập từ clone sạch và cả ba xác minh setup trên máy của mình.

Đọc [setup theo category và từng tech/tool](docs/team_setup.md) để kiểm tra version/cài phần còn thiếu; xem [giải thích structure hiện tại](docs/project_structure.md) để hiểu vị trí file và lý do tổ chức repo.

Danh mục: [tài liệu chung](docs/README.md) · [tài liệu Person 1](docs/person1/README.md).

**Cập nhật 20/11/2026:** M2 đã có producer ba phương pháp trên H02 v5,
giữ nguyên ALS/popularity và exact preparation. M1 nhận/read-back extension
PASS; M3 baseline H04 đã PASS, còn replay/ACK cho phương pháp thứ ba.
Xem [H03 extension](docs/ml/history_popularity_v5_20261120.md),
[H04 cho M3](docs/person1/preparation/reproduction/h04_history_popularity_20261120.md)
và [owner-status follow-up](docs/person1/evidence/h03-h04-history-review-20261120.json).
Các mô tả phase/synthetic/cloud bên dưới là lịch sử implementation, không
thay cho evidence/acceptance của experiment hiện tại.

Làm việc với agent: đọc [hướng dẫn chung](AGENTS.md) và
[workflow M1/M2/M3](docs/agent_workflow.md). Bộ harness dùng chung;
credentials, dữ liệu và môi trường cá nhân được giữ riêng trên mỗi máy.

**Scope cập nhật 13/11/2026 theo xác nhận của người dùng về yêu cầu giảng viên:**
ưu tiên chạy pipeline bằng module thật trên sample local và lưu bằng chứng
output/validation/retry. Khi triển khai cloud, sample đủ chứng minh hoạt động
là phạm vi cần dùng; không bắt buộc upload/xử lý 100% CSV trên cloud. Cloud
resources không chặn tích hợp local; ~1M/full-source không là gate cho demo sample.
Xem quyết định SCOPE-001 trong [decision log](docs/decision_log.md).

Phạm vi hiện tại gồm **môi trường chung, Phase 0–1 và Phase 2 local**: profiler, contract/fixture, immutable uploader được unit test, Spark Silver/quarantine, ETL/ML samples và package/config rehearsal. [Phase 2 results](docs/person1/ingestion/phase2_results.md) ghi counts, đường dẫn output và giới hạn; [runbook](docs/person1/ingestion/runbook.md#phase-2--bronze-silver-và-samples-local) có lệnh tái lập/đọc sample. Contract chờ M2/M3 review; GCS/Dataproc thật và full-source chưa chạy. Các service Compose cùng dùng một runtime image.

**Phase 3 local** bổ sung [runner](scripts/run_pipeline.py), retry/reuse qua
accepted manifests và lifecycle tests bằng mock. [Phase 3 results](docs/person1/ingestion/phase3_results.md)
ghi summaries/output và lệnh tái lập. Consumers trong rehearsal là fixture
commands. [Config integration local](docs/ml/runner_integration.md) nối code Silver
và ML M2 thật trên fixture; analytics M3 vẫn là placeholder, cloud thật còn pending.

M2 đã có [protocol/fixture](docs/ml/protocol.md), [Spark preparation](docs/ml/preparation.md),
[popularity/evaluator](docs/ml/popularity.md), [ALS baseline local](docs/ml/als.md)
và [raw-ID export/fixture bàn giao M3](docs/ml/serving_export.md).
Phần ML hiện kiểm chứng trên synthetic fixtures; real-data/scale và consumer
acceptance còn chờ bàn giao/review, chưa chạy final test.

## Bắt đầu

1. Chuẩn bị **Git** và **Docker/Compose**, mở Docker Desktop ở chế độ Linux containers.
2. Khi repo của team đã được tạo, clone về máy và mở thư mục dự án.
3. Tạo nhánh riêng: `m1/setup`, `m2/setup` hoặc `m3/setup`.
4. Làm theo [hướng dẫn setup cả team](docs/team_setup.md); Windows có script tự động ở bên dưới.
5. Ghi nhận setup của mình trong `docs/setup_verification/member_<n>.md` khi thực hiện.

Có **6 thành phần nền tảng**: Git, Docker/Compose, Google Cloud CLI/bq, Python, Java và Spark/PySpark. Ba thành phần đầu chạy trên máy; ba runtime sau cùng nằm trong container chung. Pytest/Black/Flake8 được cài trong container. Bảng phiên bản ở [environment lock](docs/environment.lock.md).

Setup trên Windows x64, tại thư mục chứa `compose.yaml`:

```powershell
powershell -NoProfile -ExecutionPolicy RemoteSigned -File scripts/setup_team.ps1
```

Setup mặc định build và kiểm tra toàn bộ local; cài Cloud CLI là tùy chọn
`-WithCloudCli`. Đã có image thì chạy
`powershell -NoProfile -ExecutionPolicy RemoteSigned -File scripts/verify.ps1 -Scope all`.
Scope `repo` dành cho tài liệu, `data`/`ml`/`analytics`/`serving` dành cho từng
module; scope thiếu tests sẽ báo lỗi. Chi tiết ở [agent workflow](docs/agent_workflow.md).

Vào shell phát triển sau setup: `docker compose run --rm dev`. [Kết quả setup local](docs/person1/setup/local_setup_result.md) chỉ xác nhận máy đã kiểm tra, không thay thế xác nhận của các thành viên khác hoặc cloud smoke.

Để editor resolve `yaml`, `pytest` và `ingestion.profile_input`, dùng Python
3.11 trong `.venv` của dự án và cài dependencies bằng một trong hai lệnh:

```powershell
.\.venv\Scripts\python.exe -m pip install --require-hashes -r requirements.txt
uv pip install --python .venv/Scripts/python.exe --require-hashes -r requirements.txt
```

Lệnh chạy profiler với đầy đủ arguments cho uv/pip/Docker nằm trong
[runbook](docs/person1/ingestion/runbook.md).
Cả ba dùng chung output `docs/person1/evidence/phase0-profile.json`; team
chọn công cụ phù hợp, không tách kết quả theo pip/uv.
Cấu hình `.vscode/settings.json` đã khai báo interpreter và đường dẫn `src/`.
Xem [cài dependencies cho editor và kết quả kiểm tra](docs/person1/setup/dependencies.md).

## Cấu trúc

```text
bigdata_project/
├── README.md
├── .env.example              Mẫu .env, setup tạo bản local nếu thiếu
├── .gitignore                Bỏ qua secrets, dữ liệu và output
├── .editorconfig             Quy ước định dạng file
├── .gitattributes            Quy ước xuống dòng giữa các hệ điều hành
├── configs/project.yaml      Cấu hình chung và giá trị đang chờ chốt
├── configs/toolchain.lock.json Phiên bản runtime/CLI và hash archive
├── compose.yaml              Dev shell, Spark smoke, tests và quality
├── docker/Dockerfile         Image runtime chung, base image khóa digest
├── contracts/                Quy ước CLI, manifest và bàn giao dữ liệu
├── requirements/             Lock dependency chung và quy ước theo role
├── requirements.txt          Entry point cài dependency từ lock chung
├── src/common/               Spark, contract, local/GCS I/O và manifest M1
├── scripts/                  Setup Windows, activation tools và kiểm tra
├── tests/environment/        3 tests cho môi trường chung đã có
├── src/ingestion/            Profiler, immutable uploader, samples và smoke
├── src/processing/           Spark Bronze → Silver/quarantine/session
├── tests/ingestion/          Tests profiler/CSV/scope và failure paths
├── tests/contracts/          Checks contract/expected results/manifest Phase 1
├── tests/processing/         Spark/Parquet correctness và ML history policy
├── tests/fixtures/           Bronze CSV tổng hợp và expected Silver/quarantine
├── .github/                  2 CI workflows, PR template, CODEOWNERS example
├── data/raw/                 Dataset gốc local, không commit
├── data/samples/             Mẫu dữ liệu local, không commit
├── artifacts/                Output local, không commit
└── docs/                     Setup, structure, version lock và evidence
```

Tree chi tiết và lý do tổ chức nằm trong [structure explanation](docs/project_structure.md). `docs/setup.md` chỉ điều hướng; các bước cài và check version tập trung tại `docs/team_setup.md`. `.env`/`.tools` là nội dung local; `.gitkeep` chỉ còn ở `data/raw/`, `data/samples/`, `artifacts/` để giữ thư mục rỗng.

## Quy ước chung

- Nhánh theo vai trò và công việc: `m1/...`, `m2/...`, `m3/...`.
- Gửi Pull Request và nhờ một thành viên review trước khi merge vào `main`.
- Chỉ thêm dependency cần cho module mình phụ trách, kèm hướng dẫn cài và phiên bản đã kiểm tra.
- Chốt contract tối thiểu, fixture/expected result/validator và CLI từ W1 Tue; phát triển trên fixture, không đợi tới lúc tích hợp mới thống nhất.
- Giá trị cá nhân dùng `.env` nếu module cần; cấu hình dùng chung đặt trong `configs/`.
- Không commit mật khẩu, API key, credential, dataset thật hoặc output sinh ra.

Trên Windows, chạy kiểm tra cấu trúc/tài liệu, không cần Python/Spark. `RemoteSigned` dưới đây chỉ áp dụng cho process kiểm tra, không đổi execution policy của máy:

```powershell
powershell -NoProfile -ExecutionPolicy RemoteSigned -File scripts/check_repository.ps1
```

Máy không có PowerShell có thể dùng kết quả CI cho repository check. CI shared runtime kiểm tra local Spark; CI nghiệp vụ và cloud smoke sẽ bổ sung khi role triển khai module. Xem thêm [checklist đồng bộ](docs/team_sync.md) và [setup theo role](docs/role_setup.md).

## Dataset theo plan

Kaggle [eCommerce Behavior Data from Multi-Category Store](https://www.kaggle.com/datasets/mkechinov/ecommerce-behavior-data-from-multi-category-store), phạm vi tháng 10–11/2019. Dữ liệu thật nằm local trong `data/raw/`, được Git ignore. Phase 0 đã có health check, profiling và fixture tổng hợp; xem [kết quả đối chiếu plan](docs/person1/ingestion/phase0_results.md) và [lệnh tái lập](docs/person1/ingestion/runbook.md). Mặc định kiểm tra 10.000 records đầu mỗi file, không hash toàn bộ source; báo null/blank, duplicate, parseability, rules, phân bố giá/cardinality và độ phủ ngày/event type. Kết quả mẫu không xác nhận toàn bộ source sạch.
