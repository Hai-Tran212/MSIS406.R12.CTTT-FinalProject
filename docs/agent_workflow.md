# Làm việc với agent trong team M1/M2/M3

Bộ harness dùng chung gồm [AGENTS.md](../AGENTS.md),
[verify.ps1](../scripts/verify.ps1), [setup_team.ps1](../scripts/setup_team.ps1),
[.dockerignore](../.dockerignore) và CI. Mỗi member giữ ownership nghiệp vụ;
agent hỗ trợ thực hiện và cung cấp bằng chứng. Harness không tự cấp quyền
cloud hoặc bật branch protection trên GitHub.

## 1. Chung trong Git và riêng trên từng máy

| Thành phần | Phạm vi / người quản lý |
|---|---|
| `AGENTS.md`, scripts, Docker/CI và dependency lock | Chung; M1 điều phối, affected owners review |
| ML protocol, fixtures, tests và code ML | Chung; M2 chịu trách nhiệm, M1 review input và M3 review semantics/export |
| Analytics/serving config, fixtures, tests và code | Chung; M3 chịu trách nhiệm, consumers review |
| Data contract, CLI và manifest | Chung; producer cùng affected consumers thống nhất |
| Decision log, PR và handoff | Chung; owner ghi quyết định/kết quả, reviewer xác nhận |
| `.env`, `.tools`, `.venv`, credentials | Riêng từng member, Git ignore |
| Chat/ghi chú cá nhân, worktrees, datasets và output | Riêng từng nhiệm vụ; kết luận cần chia sẻ được đưa vào docs/config/evidence nhỏ |

Không phụ thuộc các plan local đã ignore để tái lập công việc. Đưa yêu cầu
đã thống nhất vào config/contract versioned và [decision log](decision_log.md).
Giữ `AGENTS.md` ngắn; chỉ thêm hướng dẫn theo thư mục khi module cần quy tắc
riêng, và ghi rõ phạm vi để cả source lẫn tests đều có hướng dẫn phù hợp.

## 2. Setup và lệnh kiểm tra

Chạy ở repo root. Windows PowerShell 5.1:

```powershell
# Lần đầu: tạo .env nếu thiếu, build và kiểm tra toàn bộ local.
powershell -NoProfile -ExecutionPolicy RemoteSigned -File scripts/setup_team.ps1

# Tài liệu/harness: không cần Docker hoặc tài khoản cloud.
powershell -NoProfile -ExecutionPolicy RemoteSigned -File scripts/verify.ps1 -Scope repo

# Đã có image: lint, Spark smoke và toàn bộ Python tests hiện có.
powershell -NoProfile -ExecutionPolicy RemoteSigned -File scripts/verify.ps1 -Scope all

# Build lại khi Dockerfile/dependency/runtime thay đổi.
powershell -NoProfile -ExecutionPolicy RemoteSigned -File scripts/verify.ps1 -Scope all -Build
```

PowerShell 7 trên Windows/Linux/macOS dùng `pwsh -File` thay cho
`powershell -NoProfile -ExecutionPolicy RemoteSigned -File`. Cần Git,
Docker/Compose và Linux containers cho các scope runtime; phiên bản tối thiểu
đọc từ toolchain lock. Script nhận Docker Desktop per-user ở vị trí mặc định
nếu PATH chưa có, chỉ bổ sung PATH trong process hiện tại.

| Scope | Tests được chọn |
|---|---|
| `repo` | File bắt buộc, Markdown được Git quản lý/file mới không bị ignore và JSON mẫu |
| `data` | `tests/environment`, `tests/contracts`, `tests/ingestion`, `tests/processing` |
| `ml` | `tests/environment`, `tests/contracts`, `tests/models` |
| `analytics` | `tests/environment`, `tests/contracts`, `tests/features` |
| `serving` | `tests/environment`, `tests/contracts`, `tests/serving` |
| `all` | `pytest tests`: tất cả Python tests hiện có, tự bao gồm module mới |

Mọi scope runtime đều chạy quality và Spark smoke trước pytest, dừng ngay
khi lỗi và trả exit code khác 0. Cache pytest được tắt cho các lần chạy
container ngắn để tránh phụ thuộc quyền ghi cache host. `-Scope repo -Build`
không hợp lệ. Scope role thiếu thư mục/tests sẽ fail rõ ràng; `all` chỉ xác
nhận code hiện có, không chứng nhận module chưa được triển khai.
Scope `ml`/`analytics`/`serving` còn kiểm tra collection riêng để bộ tests
chung không che việc module mới chưa có test cases thực sự.

Tests regression cho scripts chạy trên host, không cần Docker:

```powershell
powershell -NoProfile -ExecutionPolicy RemoteSigned -File tests/harness/test_repository_tools.ps1
```

Setup mặc định không cài Cloud CLI và không đăng nhập. Khi cần cài CLI trên
Windows x64, dùng `setup_team.ps1 -WithCloudCli` hoặc chạy installer ở
[team setup](team_setup.md). ADC/IAM/cloud smoke là bước riêng. Ghi kết quả
thật vào `docs/setup_verification/member_<n>.md`; evidence của member khác
không thay thế lần tái lập trên máy mình hoặc từ clone sạch.

## 3. Ownership và kiểm soát theo nhiệm vụ

| Owner | Phạm vi chính | Review / acceptance |
|---|---|---|
| M1 | Runtime, Bronze/Silver, GCS/Dataproc, orchestration | Consumers xác nhận Silver; M1 chịu trách nhiệm data/runtime |
| M2 | Temporal preparation, mappings, ALS/popularity, evaluation, top-K | M1 review input compatibility; M3 review metric/export meaning; M2 ký metrics/leakage claims |
| M3 | RFM/funnel, BigQuery, Firestore, cost và report | M2 review serving input; owners ký từng phần báo cáo |

Giao một nhiệm vụ bằng Issue hoặc nội dung chat theo mẫu ngắn:

```text
Owner / reviewer:
Mục tiêu và hành vi cần đạt:
Base branch/SHA, task branch/worktree:
Phạm vi file/module được sửa; consumers bị ảnh hưởng:
Config/contract/input manifest cần đọc:
Acceptance tests và verify scope:
Dataset/sample/output namespace được phép dùng:
Giới hạn cloud/full-source/final-test nếu áp dụng:
```

Agent đọc trạng thái/diff trước, thực hiện trong phạm vi đã giao và chạy
checks. Khi hoàn thành, ghi changed files, lệnh/kết quả, SHA/config/input,
limitations và reviewer vào [PR template](../.github/pull_request_template.md)
hoặc [handoff](handoff_template.md). Phân biệt evidence tự chạy với log do
người khác cung cấp; fixture pass không đồng nghĩa real-data/cloud pass.

Một thành viên khác review thay đổi thông thường; compatible contract cần
affected consumers; breaking contract, sensitive IAM, destructive data hoặc
release switch cần cả hai thành viên còn lại theo [repository policy](repository_setup.md).
Không yêu cầu cả team duyệt từng lệnh local đã được giao. Agent review bổ
sung không thay thế human acceptance. Commit/push/merge chỉ trong phạm vi
người dùng đã giao; không tự stage thay đổi có sẵn của người khác.

## 4. Nhiều agent và worktree

Một nhiệm vụ đơn có thể dùng nhánh hiện tại. Khi nhiều agent cùng sửa code,
mỗi nhiệm vụ dùng branch/worktree riêng. Chọn base đã thống nhất; nếu phụ
thuộc nhánh chưa merge, ghi dependency trong PR. Ví dụ Git worktree tạo từ
SHA/branch đã chọn, thay placeholder trước khi chạy:

```text
git worktree add .worktrees/<task> -b m2/<task> <agreed-base>
```

Thư mục `.worktrees/` được ignore. Worktree không có sẵn dữ liệu và môi
trường cá nhân đã ignore; cấu hình lại theo task. Ưu tiên fixture để tránh
copy dataset lớn. Nếu cần dữ liệu chung, thiết kế mount riêng, read-only cho
input và output riêng; không dùng `git add -f` để đưa dữ liệu vào worktree.

Compose cho phép đặt `RUNTIME_IMAGE` trong process hoặc `.env` local để
tách image khi các nhánh thay đổi runtime khác nhau. Dùng tên project Compose
riêng qua `COMPOSE_PROJECT_NAME` nếu các worktree trùng tên. Giới hạn Spark
jobs đồng thời theo RAM; mọi stage dùng run/attempt riêng. Các hướng dẫn này
không tự khởi chạy thêm agent hoặc tạo cloud resources.

## 5. Kiểm soát phải được thực thi ở đâu?

`AGENTS.md` hướng dẫn hành vi; tests và CI kiểm tra quy tắc có thể đo được.
M1 cấu hình và M3 xác minh branch protection/required reviews trên GitHub.
[CODEOWNERS.example](../.github/CODEOWNERS.example) cần username thật và đổi
tên mới có hiệu lực; harness không tự kích hoạt nó. Quyền cloud được cấp
theo [access matrix](access_matrix.md), không chia sẻ credentials.

Repo CI chạy trên mọi PR; runtime CI dùng paths rộng cho mọi source/test/
config và gọi cùng `verify.ps1 -Scope all -Build`. Không đặt một workflow có
path filter làm required check cho mọi PR khi chưa xử lý trường hợp skipped.
