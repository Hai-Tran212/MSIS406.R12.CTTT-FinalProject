# Cấu trúc repo và lý do tổ chức

Repo chia **môi trường chung**, **code**, **cấu hình**, **hợp đồng bàn giao** và **dữ liệu local** để M1/M2/M3 phát triển song song mà vẫn tích hợp được.

Phần thực thi hiện chỉ có **một runtime image**, các service Compose để vào shell/chạy checks và script setup CLI. Đây là foundation theo plan; tài liệu/contract mẫu chuẩn bị cho việc chia vai, chưa phải framework pipeline hoặc hạ tầng triển khai thêm.

## 1. Structure hiện tại

```text
bigdata_project/
├── README.md                       Điểm bắt đầu, link hướng dẫn
├── compose.yaml                    Các service dev/spark-test/test/quality
├── docker/Dockerfile               Cách build runtime chung
├── configs/
│   ├── project.yaml                Config dự án, cloud values đang chờ chốt
│   └── toolchain.lock.json         Version runtime/CLI và hash archive
├── requirements/
│   ├── common.in                   Package chung được khai báo trực tiếp
│   └── common.txt                  Dependency lock có version và hash
├── src/common/                     Code dùng chung; hiện có helper Spark local
├── scripts/
│   ├── setup_team.ps1              Điều phối setup/checks trên Windows
│   ├── install_cloud_cli.ps1       Cài/kiểm tra gcloud và bq portable
│   ├── activate_tools.ps1          Chọn CLI/config cho terminal hiện tại
│   ├── spark_smoke.py             Kiểm tra Spark/worker/Parquet
│   └── check_repository.ps1        Kiểm tra cấu trúc/link/JSON
├── contracts/                      Quy ước CLI/data handoff, manifest template
├── tests/
│   ├── environment/                Tests cho runtime/config chung
│   └── fixtures/                   Hướng dẫn phân công fixture nghiệp vụ
├── docs/
│   ├── setup.md                   Điều hướng bắt đầu, không lặp lệnh cài
│   ├── team_setup.md              Hướng dẫn chi tiết theo category/tech/tool
│   ├── project_structure.md       Giải thích structure (file đang đọc)
│   ├── environment.lock.md        Baseline và giới hạn xác minh
│   ├── local_setup_result.md      Evidence trên máy đã setup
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
| `requirements/` | **Dependency** là package code phụ thuộc. File `.in` ghi lựa chọn trực tiếp; **dependency lock** `.txt` khóa cả package gián tiếp và hash, giúp setup lặp lại được. |
| `src/` | Chứa code sản phẩm. `common/` gom logic dùng chung; các module riêng của role sẽ thêm khi triển khai, tránh trộn với script setup. |
| `scripts/` | Chứa lệnh vận hành như setup tools, activate terminal và smoke test. Người dùng chạy script, còn logic nghiệp vụ thuộc `src/`. |
| `contracts/` | **Contract** thống nhất interface/schema và cách bàn giao. **Manifest** mô tả input/output/version/checksum của một lần chạy, giúp consumer nhận đúng artifact. File hiện tại vẫn là template. |
| `tests/` | `environment/` kiểm tra runtime hiện có; **fixture** là dữ liệu tổng hợp nhỏ kèm expected result để test module độc lập. `fixtures/` hiện mới có phân công, chưa có bộ fixture nghiệp vụ chạy được. |
| `docs/` | `setup.md` điều hướng, `team_setup.md` giữ các bước cài duy nhất, file này giải thích structure. **Evidence** là kết quả thực tế ở `local_setup_result.md`/`setup_verification/`; các tài liệu phối hợp giữ quyết định và phần team còn phải chốt. |
| `.github/` | **CI** tự chạy checks khi PR thay đổi; PR template nhắc nội dung review. `CODEOWNERS.example` là mẫu phân reviewer, cần điền username và đổi tên mới có hiệu lực. |
| `data/`, `artifacts/` | Giữ dataset và output local tách khỏi code. Chỉ README/`.gitkeep` cần thiết được version trong các thư mục này; dữ liệu thật chia sẻ qua nguồn/GCS đã duyệt để repo gọn. |
| `.env.example`, `.env`, `.tools/` | Setup tạo `.env` nếu thiếu; Compose dùng UID/GID trong file này. `.tools/` giữ SDK/config cá nhân; activation chỉ đổi terminal hiện tại. Loader config nghiệp vụ/cloud vẫn do role triển khai. |

`.gitignore` loại secrets, tools tải về, dataset và output khỏi Git. Dockerfile dùng các lệnh `COPY` chỉ rõ config/code/smoke script/environment tests cần cho runtime; `.env`, `.tools/` và dữ liệu local không được copy vào image. Docker không tự áp dụng `.gitignore` ([Docker build context](https://docs.docker.com/build/concepts/context/)). Khi chạy Compose, repo trên host vẫn được bind mount vào `/workspace` như trước.

Các file `.editorconfig`, `.gitattributes`, `pyproject.toml`, `.flake8` quy định định dạng/xuống dòng, pytest/Black và Flake8 để các máy xử lý file nhất quán.

## 3. Dùng structure này khi làm việc

1. **Setup:** Git lấy code → `setup_team.ps1` chuẩn bị `.env`, kiểm tra gcloud/bq, build image → chạy quality/Spark/environment/repository checks. Cloud CLI dùng hằng ngày cần activate riêng.
2. **Phát triển:** vào service `dev`; **bind mount** ánh xạ repo trên host tới `/workspace`, nên sửa file ở đây cũng sửa file trên máy.
3. **Theo role:** M1 thêm ingestion/processing/infrastructure; M2 thêm models; M3 thêm features/serving/SQL theo plan. Đây là hướng phát triển tiếp, chưa phải các module đã có.
4. **Tích hợp:** các role thống nhất contract, đọc đúng config và bàn giao manifest có version; dữ liệu/output lớn nằm ngoài Git.

Runtime local hiện đã được kiểm tra. Pipeline nghiệp vụ, fixture đầy đủ, IAM/Billing và Dataproc thật vẫn là công việc tiếp theo theo plan. Xem [setup từng tech/tool](team_setup.md) và [checklist đồng bộ](team_sync.md).
