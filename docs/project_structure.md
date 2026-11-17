# Cấu trúc repo và lý do tổ chức

Repo chia **môi trường chung**, **code**, **cấu hình**, **hợp đồng bàn giao** và **dữ liệu local** để M1/M2/M3 phát triển song song mà vẫn tích hợp được.

Phần thực thi có **một runtime image**, setup/profiler/contract và Phase 2 local: immutable uploader, Spark Silver/quarantine, ETL/ML samples và package rehearsal. Cloud thật vẫn chờ triển khai/xác minh.

Phase 3 thêm một runner tuần tự, retry/reuse và lifecycle tests local; xem
[kết quả và output](person1/ingestion/phase3_results.md).

> **Setup riêng theo role vẫn phải chạy được trong pipeline chung.** Các role dùng cùng baseline Python/Java/Spark; mọi dependency mới phải được khai báo/version trong repo và có trên môi trường thực thi stage. M1 tích hợp môi trường pipeline với owner của từng module. Việc một member cài thêm thư viện và chạy được trên máy mình **không đủ** để bàn giao module.

## 1. Structure hiện tại

```text
bigdata_project/
├── README.md                       Điểm bắt đầu, link hướng dẫn
├── AGENTS.md                       Hướng dẫn chung cho coding agents
├── .dockerignore                   Loại dữ liệu/secrets/output khỏi build context
├── compose.yaml                    Các service dev/spark-test/test/quality
├── docker/Dockerfile               Cách build runtime chung
├── configs/
│   ├── project.yaml                Config dự án, cloud values đang chờ chốt
│   ├── data_contract.yaml          Schema/rules M1, chờ consumer review
│   ├── sampling.yaml               Bounded ETL và stable user-hash ML policy
│   ├── pipeline.yaml               Ba stage commands/validators cho rehearsal
│   └── toolchain.lock.json         Version runtime/CLI và hash archive
├── requirements/
│   ├── common.in                   Package chung được khai báo trực tiếp
│   └── common.txt                  Dependency lock có version và hash
├── requirements.txt               Entry point dùng chung lock cho pip/Docker
├── .vscode/settings.json          Interpreter .venv và import path src cho editor
├── src/common/                     Spark, contract, local/GCS I/O và manifest M1
├── src/ingestion/                  Profiler, immutable uploader, samples, smoke
├── src/processing/                 Bronze → Silver/quarantine/session bằng Spark
├── scripts/
│   ├── setup_team.ps1              Điều phối setup/checks trên Windows
│   ├── verify.ps1                  Kiểm tra repo hoặc module theo scope
│   ├── install_cloud_cli.ps1       Cài/kiểm tra gcloud và bq portable
│   ├── activate_tools.ps1          Chọn CLI/config cho terminal hiện tại
│   ├── spark_smoke.py             Kiểm tra Spark/worker/Parquet
│   ├── validate_fixture.py         Oracle/validator synthetic fixture Phase 1
│   ├── build_job_package.py        Một source zip + config/lock có checksum
│   ├── run_pipeline.py             Order, validation, retry/reuse và lifecycle
│   └── check_repository.ps1        Kiểm tra cấu trúc/link/JSON
├── contracts/                      Quy ước CLI/data handoff, manifest template
├── tests/
│   ├── environment/                Tests cho runtime/config chung
│   ├── ingestion/                  Tests health check/profiling
│   ├── contracts/                  Tests contract/expected results/manifest M1
│   ├── processing/                 Spark/Parquet và ML history tests
│   ├── infrastructure/             Runner, timeout và cluster cleanup mock
│   └── fixtures/                   Bronze fixture và expected Silver/quarantine
├── docs/
│   ├── setup.md                   Điều hướng bắt đầu, không lặp lệnh cài
│   ├── team_setup.md              Hướng dẫn chi tiết theo category/tech/tool
│   ├── project_structure.md       Giải thích structure (file đang đọc)
│   ├── environment.lock.md        Baseline và giới hạn xác minh
│   ├── README.md                  Danh mục tài liệu chung theo category
│   ├── person1/                   Tài liệu M1: setup/ingestion/evidence
│   └── setup_verification/        Xác nhận riêng của từng thành viên
├── .github/                        CI, PR template, CODEOWNERS example
├── data/raw/                       Dataset gốc trên máy
├── data/samples/                   Mẫu dữ liệu trên máy
├── artifacts/                      Output sinh ra khi chạy
├── .env.example                    Mẫu để setup tạo .env nếu thiếu
├── .env                            Cấu hình cá nhân, Git ignore
└── .tools/                         Cloud CLI portable/config local, Git ignore
```

Tree lược bớt file phụ và các tài liệu phối hợp như `team_sync.md`, `role_setup.md`, `repository_setup.md`, `milestones.yaml`. `.env` và `.tools/` được tạo trên từng máy, không đi theo `git clone`. `.gitkeep` chỉ còn ở `data/raw/`, `data/samples/`, `artifacts/`; `src/`, `scripts/`, `tests/` đã có nội dung nên không cần placeholder.

## 2. Vì sao chia như vậy?

| Nhóm | Vai trò và lý do tách riêng |
|---|---|
| `docker/`, `compose.yaml` | **Runtime** là môi trường thực thi. Một **image** đóng gói Python/Java/Spark. `dev` mở shell; `spark-test`, `test`, `quality` chạy checks rồi thoát. Đây là các cách dùng cùng môi trường, không phải bốn hệ thống độc lập. |
| `configs/` | **Config** là tham số chạy. Tách khỏi code để thống nhất resource/timezone. `project.yaml` còn giá trị draft; `toolchain.lock.json` ghi baseline local đã chọn, không chứng nhận cloud ready. |
| `requirements/` | **Dependency** là package code phụ thuộc. File `.in` ghi lựa chọn trực tiếp; **dependency lock** `.txt` khóa cả package gián tiếp và hash. Role khai báo thư viện mới trong repo; M1 phối hợp resolve/lock và đưa vào môi trường chạy stage. Cài cá nhân không thay cho bước này. |
| `src/` | Chứa code sản phẩm. `common/` gom logic dùng chung; các module riêng của role sẽ thêm khi triển khai, tránh trộn với script setup. |
| `scripts/` | Chứa lệnh vận hành như setup tools, activate terminal và smoke test. Người dùng chạy script, còn logic nghiệp vụ thuộc `src/`. |
| `contracts/` | **Contract** thống nhất interface/schema và cách bàn giao. **Manifest** mô tả input/output/version/checksum của một lần chạy, giúp consumer nhận đúng artifact. File hiện tại vẫn là template. |
| `tests/` | `environment/` kiểm tra runtime; `ingestion/` kiểm tra profiler/uploader; `contracts/` kiểm tra contract/manifest; `processing/` kiểm tra Spark/Parquet/ML history; `fixtures/` có synthetic raw CSV và expected Silver/quarantine. |
| `docs/` | [Danh mục chung](README.md) chia tài liệu theo category. `team_setup.md` giữ hướng dẫn runtime chung; [person1/](person1/README.md) gom kết quả setup M1, ingestion runbook/results và evidence hiện tại/archive. `setup_verification/` giữ mẫu xác nhận chung của ba thành viên. |
| `.github/` | **CI** tự chạy checks khi PR thay đổi; PR template nhắc nội dung review. `CODEOWNERS.example` là mẫu phân reviewer, cần điền username và đổi tên mới có hiệu lực. |
| `data/`, `artifacts/` | Giữ dataset và output local tách khỏi code. Chỉ README/`.gitkeep` cần thiết được version trong các thư mục này; dữ liệu thật chia sẻ qua nguồn/GCS đã duyệt để repo gọn. |
| `.env.example`, `.env`, `.tools/` | Setup tạo `.env` nếu thiếu; Compose dùng UID/GID trong file này. `.tools/` giữ SDK/config cá nhân; activation chỉ đổi terminal hiện tại. Loader config nghiệp vụ/cloud vẫn do role triển khai. |

`.gitignore` loại secrets, tools tải về, dataset và output khỏi Git; `.dockerignore` giới hạn build context. Dockerfile dùng các lệnh `COPY` chỉ rõ config/code/smoke script/environment tests cần cho runtime. Docker không tự áp dụng `.gitignore` ([Docker build context](https://docs.docker.com/build/concepts/context/)). Khi chạy Compose, repo trên host vẫn được bind mount vào `/workspace`; build ignore không giới hạn quyền truy cập bind mount.

Các file `.editorconfig`, `.gitattributes`, `pyproject.toml`, `.flake8` quy định định dạng/xuống dòng, pytest/Black và Flake8 để các máy xử lý file nhất quán.

## 3. Dùng structure này khi làm việc

1. **Setup:** Git lấy code → `setup_team.ps1` chuẩn bị `.env` → `verify.ps1 -Scope all -Build` kiểm tra repo, build image, quality, Spark smoke và toàn bộ Python tests hiện có. Cài gcloud/bq là tùy chọn `-WithCloudCli`; activation và cloud acceptance là bước riêng.
2. **Phát triển:** vào service `dev`; **bind mount** ánh xạ repo trên host tới `/workspace`, nên sửa file ở đây cũng sửa file trên máy.
3. **Theo role:** M1 thêm ingestion/processing/infrastructure; M2 thêm models; M3 thêm features/serving/SQL theo plan. Đây là hướng phát triển tiếp, chưa phải các module đã có.
4. **Tích hợp:** các role thống nhất contract, đọc đúng config và bàn giao manifest có version; dữ liệu/output lớn nằm ngoài Git.

**Riêng Dataproc:** cluster không tự dùng Docker hoặc các thư viện đã cài trên máy member. M1 phải phân phối code/config, chuẩn bị dependency cho driver/executors tương ứng và kiểm tra runtime cloud. Vì vậy `requirements/`, `docker/`, `configs/` và `contracts/` là phần nối giữa phát triển theo role và chạy pipeline chung, không phải các môi trường tách biệt.

**Tiêu chí tích hợp sau khi có đủ stage:** chạy end-to-end từ clone sạch bằng dependency/config/manifest đã khóa và ghi evidence theo plan. Setup local hoặc một module PASS chưa tương đương toàn bộ pipeline PASS. Xem [quy trình bàn giao dependency cho M1](team_setup.md#73-bổ-sung-setup-theo-role-và-bàn-giao-cho-m1--bắt-buộc-trước-tích-hợp).

Runtime, fixture/contract và Silver/sample local đã được kiểm tra; xem [Phase 2 results](person1/ingestion/phase2_results.md). Consumer fixtures M2/M3, end-to-end, IAM/Billing và Dataproc thật vẫn là công việc tiếp theo theo plan. Xem [setup từng tech/tool](team_setup.md) và [checklist đồng bộ](team_sync.md).
