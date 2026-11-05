# Hướng dẫn setup cho cả team

Hướng dẫn chi tiết dành cho **Windows x64 + PowerShell**, theo môi trường đã kiểm tra trong repo. Linux/macOS xem mục 9. Thực hiện theo thứ tự; công cụ đã có và đạt version yêu cầu thì bỏ qua bước cài của công cụ đó.

Đây là hướng dẫn cài đặt chi tiết duy nhất. [Bắt đầu setup](setup.md) chỉ điều hướng; [structure explanation](project_structure.md) giải thích file/thư mục. Sau Category A và B, có thể chạy setup tự động ở Category F; Category C–E dùng để check từng tool hoặc xử lý khi một bước chưa đạt.

> **Bắt buộc đồng bộ để chạy toàn bộ đồ án:** M1/M2/M3 dùng cùng baseline Python/Java/Spark. Setup theo role chỉ bổ sung công cụ/dependency chuyên môn, không tạo ba runtime độc lập. **Cài thư viện trên máy một member chưa đủ để pipeline chạy:** dependency phải được khai báo trong repo, khóa version tương thích và có trên môi trường thực thi stage đó. M1 phụ trách tích hợp môi trường pipeline; mỗi role chịu trách nhiệm khai báo và kiểm tra dependency của module mình.

## 1. Danh mục và cách đọc hướng dẫn

| Category | Tech/tool | Nơi chạy | Version cần đạt |
|---|---|---|---|
| A — Source control | Git | Máy cá nhân (host) | >= 2.28; không bắt buộc trùng patch |
| A — Container tools | Docker + Docker Compose | Host, Linux containers | Docker daemon hoạt động; Compose >= 2.24 |
| C — Cloud tools | Google Cloud CLI + bq | Host; bản portable của repo | gcloud 591.0.0; bq 2.1.41 đi kèm |
| D — Runtime | Python | Container | 3.11.14 |
| D — Runtime | Java | Container | 11.0.29 |
| D — Runtime | Spark / PySpark | Container | 3.5.3 |
| E — Quality tools | pytest | Container | 8.3.4 |
| E — Quality tools | Black | Container | 24.10.0 |
| E — Quality tools | Flake8 | Container | 7.1.1 |

Có **6 thành phần nền tảng** và **3 quality tools**. WSL 2 là prerequisite của Docker Desktop khi dùng WSL backend trên Windows, không tính thêm thành phần dự án. IDE/editor là lựa chọn cá nhân.

Các mục dành cho từng tool có ba phần: **kiểm tra hiện có → setup nếu thiếu/sai version → xác nhận**. Version runtime được kiểm tra trong container; version Python/Java đã cài trên host không thay cho kiểm tra này. Baseline lưu tại [toolchain lock](../configs/toolchain.lock.json) và [environment lock](environment.lock.md).

## 2. Category A — Công cụ trên máy Windows

### 2.1. Git — lấy code và quản lý thay đổi

**Bước 1 — Kiểm tra hiện có**

```powershell
Get-Command git -ErrorAction SilentlyContinue
git --version
```

Nếu tìm thấy lệnh và version >= 2.28 thì giữ nguyên. Ví dụ máy đã kiểm tra dùng `git version 2.50.1.windows.1`. Nếu không tìm thấy hoặc báo `not recognized`, thực hiện bước 2.

**Bước 2 — Setup nếu thiếu hoặc version quá cũ**

1. Mở [Git for Windows chính thức](https://git-scm.com/install/windows), tải installer x64.
2. Chạy installer; cho phép dùng Git từ command line trong tùy chọn PATH nếu được hỏi.
3. Hoàn thành cài đặt và mở lại PowerShell để terminal nhận PATH mới.
4. Chạy lại `git --version`; xác nhận version đạt yêu cầu.

**Bước 3 — Kiểm tra Git identity cho commit**

```powershell
git config --global user.name
git config --global user.email
```

Nếu giá trị còn trống, điền thông tin **của chính bạn**, thay các giá trị mẫu:

```powershell
git config --global user.name "Ten cua ban"
git config --global user.email "email-cua-ban@example.com"
```

Git identity ghi tác giả commit; đây không phải bước đăng nhập GitHub. Không dùng thông tin của thành viên khác.

### 2.2. WSL 2 — prerequisite cho Docker Desktop

Nếu Docker đã có Server hoạt động và `docker info --format '{{.OSType}}'` trả `linux`, có thể bỏ qua phần cài WSL.

**Bước 1 — Kiểm tra hiện có**

```powershell
wsl --version
wsl --status
```

Với Docker Desktop dùng WSL backend, đối chiếu version WSL với [yêu cầu Docker hiện hành](https://docs.docker.com/desktop/setup/install/windows-install/). Tài liệu tại thời điểm chuẩn bị repo yêu cầu WSL >= 2.1.5.

**Bước 2 — Setup nếu chưa có**

1. Mở PowerShell bằng **Run as administrator**.
2. Chạy `wsl --install` theo [hướng dẫn Microsoft](https://learn.microsoft.com/en-us/windows/wsl/install).
3. Restart Windows khi cài đặt yêu cầu.
4. Hoàn thành thiết lập Linux distribution nếu được yêu cầu; mở PowerShell lại và kiểm tra version.

**Bước 3 — Cập nhật nếu WSL quá cũ**

1. Trong PowerShell có quyền phù hợp, chạy `wsl --update`.
2. Restart theo yêu cầu của công cụ, rồi kiểm tra lại `wsl --version`.

### 2.3. Docker Desktop / Docker Engine — chạy container

**Bước 1 — Kiểm tra hiện có và trạng thái daemon**

```powershell
Get-Command docker -ErrorAction SilentlyContinue
docker --version
docker version
docker info --format '{{.OSType}}'
```

Đạt khi `docker version` có cả **Client** và **Server**, và OS type là `linux`. Chỉ thấy Client chưa chứng minh daemon đã chạy. Không bắt mọi máy dùng cùng patch Docker; máy đã kiểm tra dùng Docker Desktop 4.48.0 / Engine 28.5.1.

**Bước 2 — Setup nếu chưa có Docker**

1. Hoàn tất prerequisite WSL ở mục 2.2.
2. Tải Docker Desktop x64 từ [Docker chính thức](https://docs.docker.com/desktop/setup/install/windows-install/).
3. Chạy installer, chọn WSL 2 backend nếu có lựa chọn; hoàn thành và restart khi được yêu cầu.
4. Mở Docker Desktop, chờ Docker Engine sẵn sàng.
5. Chạy lại các lệnh ở bước 1.

**Bước 3 — Xử lý khi đã cài nhưng chưa chạy đúng**

1. Nếu báo không kết nối daemon: mở Docker Desktop và chờ khởi động xong.
2. Nếu OS type là `windows`: chuyển sang **Linux containers** trong Docker Desktop.
3. Nếu Docker báo WSL/virtualization chưa sẵn sàng: xử lý theo phần prerequisite trong tài liệu Docker rồi kiểm tra lại.

Docker Desktop trên Windows yêu cầu tối thiểu 8 GB RAM hệ thống theo tài liệu Docker. Runtime mẫu nên có khoảng 4 GB RAM khả dụng cho Docker và vài GB dung lượng trống.

### 2.4. Docker Compose — chạy các service của repo

**Bước 1 — Kiểm tra version**

```powershell
docker compose version
```

Đạt khi version >= 2.24. Máy đã kiểm tra dùng `v2.40.0-desktop.1`.

**Bước 2 — Setup nếu thiếu/quá cũ**

1. Trên Windows, Compose được cung cấp cùng Docker Desktop; cài hoặc cập nhật Docker Desktop theo mục 2.3.
2. Mở lại Docker Desktop và PowerShell.
3. Kiểm tra lại `docker compose version`.

Dùng lệnh **`docker compose`**, không thay bằng bản `docker-compose` độc lập cũ.

## 3. Category B — Repo và cấu hình local

### 3.1. Clone lần đầu hoặc pull khi đã có repo

**Bước 1 — Kiểm tra repo đã có chưa**

Trong thư mục bạn cho là repo, chạy:

```powershell
git rev-parse --show-toplevel
git remote -v
```

Nếu đúng repo của team, kiểm tra `git status` rồi `git pull` khi các thay đổi local đã được xử lý. Không clone lồng thêm một repo bên trong repo đang có.

**Bước 2 — Nếu chưa clone**

1. Nhận URL repo từ team; thay placeholder dưới đây bằng URL thật.
2. Chạy:

```powershell
git clone <TEAM_REPO_URL>
cd <REPOSITORY_DIRECTORY>
```

3. Với repo private, hoàn thành đăng nhập GitHub bằng tài khoản đã được mời khi Git yêu cầu.
4. Mở đúng thư mục chứa `compose.yaml`, rồi kiểm tra:

```powershell
Test-Path ./compose.yaml
git remote -v
```

`Test-Path` phải trả `True`. Từ đây, các lệnh còn lại chạy tại thư mục này.

### 3.2. File `.env` — cấu hình riêng trên máy

**Bước 1 — Kiểm tra hiện có**

```powershell
Test-Path .env
```

**Bước 2 — Tạo nếu chưa có**

```powershell
if (-not (Test-Path .env)) {
    Copy-Item .env.example .env
}
```

**Bước 3 — Xác nhận**

```powershell
git check-ignore .env
```

Kết quả cần có `.env`. Giữ `LOCAL_UID=1000`, `LOCAL_GID=1000` trên Windows. Các giá trị GCP chỉ điền sau khi team chốt project. Không copy đè `.env` đã có của mình và không commit file này.

## 4. Category C — Cloud tools trên host

### 4.1. Google Cloud CLI — lệnh `gcloud`

**Bước 1 — Kiểm tra bản trên PATH và bản local của repo**

```powershell
Get-Command gcloud -ErrorAction SilentlyContinue
Test-Path .tools/google-cloud-sdk/bin/gcloud.cmd
```

Nếu `gcloud` đã ở PATH, chạy `gcloud version` để xem version hiện có. Nếu file local tồn tại, kiểm tra trực tiếp:

```powershell
& ./.tools/google-cloud-sdk/bin/gcloud.cmd version
```

Repo dùng bản portable **591.0.0** trong `.tools/`. Có bản gcloud ở nơi khác chưa thay thế việc kiểm tra bản portable này. Nếu local đã đúng version và `bq` cũng chạy được theo mục 4.2, chuyển sang bước 3.

**Bước 2 — Setup nếu thiếu hoặc local sai version**

1. Ở repo root, chạy installer đã có:

```powershell
powershell -NoProfile -ExecutionPolicy RemoteSigned -File scripts/install_cloud_cli.ps1
```

2. Script tải archive chính thức, kiểm tra SHA-256 rồi giải nén vào `.tools/google-cloud-sdk`; không sửa PATH hệ thống và không đăng nhập tài khoản.
3. Nếu script báo SDK đã có nhưng sai version hoặc không đầy đủ, giữ lại SDK cũ bằng cách đổi tên thư mục `.tools/google-cloud-sdk` sang một tên backup chưa tồn tại, rồi chạy lại installer. Giữ nguyên `.tools/gcloud-config` chứa cấu hình cá nhân.

Version và hash nguồn được khóa tại [toolchain lock](../configs/toolchain.lock.json), dựa trên [archive chính thức của Google](https://docs.cloud.google.com/sdk/docs/downloads-versioned-archives). Python bundled trong SDK chỉ phục vụ CLI, độc lập với Python chạy Spark.

**Bước 3 — Activate trong terminal và xác nhận**

```powershell
Set-ExecutionPolicy -Scope Process -ExecutionPolicy RemoteSigned
. ./scripts/activate_tools.ps1
gcloud version
```

Kết quả cần có `Google Cloud SDK 591.0.0`. Activation chọn SDK của repo và config riêng trong `.tools/gcloud-config`. Mở terminal mới thì activate lại. `RemoteSigned` ở đây chỉ áp dụng process hiện tại; không đổi policy lâu dài của máy. Máy có policy do tổ chức quản lý phải theo quy định của tổ chức.

### 4.2. BigQuery CLI — lệnh `bq`

**Bước 1 — Kiểm tra sau khi activate Cloud CLI**

```powershell
Get-Command bq -ErrorAction SilentlyContinue
bq version
```

Version mong đợi: `This is BigQuery CLI 2.1.41`.

**Bước 2 — Setup nếu thiếu hoặc sai version**

1. Nếu terminal chưa nhận `bq`, activate lại theo mục 4.1 bước 3.
2. Kiểm tra file local và version trực tiếp:

```powershell
Test-Path .tools/google-cloud-sdk/bin/bq.cmd
& ./.tools/google-cloud-sdk/bin/bq.cmd version
```

3. Nếu file local thiếu hoặc không đúng bản đi kèm SDK, khôi phục bộ portable theo mục 4.1 bước 2. `bq` đi cùng Cloud CLI archive; không cài một package Python tên tương tự để thay thế.

## 5. Category D — Runtime trong container

### 5.1. Kiểm tra và build image chung

Python, Java và Spark dùng chung image `bigdata-project-runtime:0.1.0`. Kiểm tra image trước khi chạy các lệnh version ở mục 5.2–5.4:

```powershell
docker image inspect bigdata-project-runtime:0.1.0 --format '{{.Id}}'
```

Nếu báo không có image, hoặc các version bên dưới sai/thiếu, thực hiện:

1. Xác nhận Docker/Compose đã đạt mục 2 và terminal ở repo root.
2. Tạo `.env` nếu thiếu theo mục 3.2.
3. Kiểm tra cấu hình:

```powershell
docker compose config --quiet
```

4. Build runtime:

```powershell
docker compose build
```

5. Kiểm tra lại image và version từng runtime bên dưới.

Dockerfile tự tải Python/Java/PySpark theo baseline và cài dependency lock. Image chỉ copy config/code/smoke script/environment tests cần thiết; khi chạy Compose, repo đầy đủ được mount vào `/workspace`. `.gitignore` dùng cho Git, không lọc Docker build context. Lần đầu build có thể mất vài phút, gồm PySpark khoảng 317 MB. Nếu build đã thành công nhưng version vẫn sai, kiểm tra `git status` xem Dockerfile/lock/Compose có bị sửa local hay không; nhờ M1 kiểm tra trước khi tự đổi baseline.

### 5.2. Python — runtime cho code dự án

**Kiểm tra version trong container:**

```powershell
docker compose run --rm dev python --version
```

**Mong đợi:** `Python 3.11.14`.

**Nếu thiếu/sai version:**

1. Thoát shell Python/host đang dùng.
2. Build image theo mục 5.1.
3. Chạy lại lệnh trên và đối chiếu version.

Không lấy version `python --version` trên Windows làm kết quả kiểm tra runtime dự án.

### 5.3. Java — JVM cho Spark

**Kiểm tra version trong container:**

```powershell
docker compose run --rm dev java -version
```

**Mong đợi:** output có `openjdk version "11.0.29"`.

**Nếu thiếu/sai version:**

1. Kiểm tra đang gọi qua `docker compose`.
2. Build image theo mục 5.1.
3. Chạy lại lệnh trên và đối chiếu version.

Không cần sửa `JAVA_HOME` hoặc thay Java đang có trên Windows.

### 5.4. Spark / PySpark — xử lý dữ liệu phân tán

**Kiểm tra version của cả Spark và package PySpark:**

```powershell
docker compose run --rm dev spark-submit --version
docker compose run --rm dev python -c "import pyspark; print(pyspark.__version__)"
```

**Mong đợi:** cả hai có version `3.5.3`.

**Nếu thiếu/sai version:**

1. Kiểm tra image theo mục 5.1.
2. Build image từ Dockerfile/lock của repo.
3. Chạy lại cả hai lệnh và đối chiếu version.

Không tải một bản Spark riêng hoặc `pip install pyspark` trên host để thay runtime chung.

**Xác nhận Spark thực sự chạy được:**

```powershell
docker compose run --rm spark-test
```

Mong đợi `status: PASS`, `rows: 10`, `worker_sum: 55`. Smoke test còn kiểm tra Python worker và Parquet round trip; version đúng nhưng smoke fail vẫn chưa đạt setup.

## 6. Category E — Quality tools và dependency chung

### 6.1. pytest — chạy tests

**Kiểm tra version:**

```powershell
docker compose run --rm dev pytest --version
```

Mong đợi `pytest 8.3.4`. Nếu thiếu/sai:

1. Build image theo mục 5.1.
2. Kiểm tra lại version.
3. Chạy `docker compose run --rm test`; hiện có **3 environment tests** cần pass.

Đây chưa phải fixture nghiệp vụ.

### 6.2. Black — format Python code

**Kiểm tra version:**

```powershell
docker compose run --rm dev black --version
```

Mong đợi version `24.10.0`. Nếu thiếu/sai:

1. Build image theo mục 5.1.
2. Kiểm tra lại version.
3. Chạy `docker compose run --rm quality` để kiểm tra format và lint; lệnh này không tự sửa code.

### 6.3. Flake8 — lint Python code

**Kiểm tra version:**

```powershell
docker compose run --rm dev flake8 --version
```

Mong đợi version đầu output là `7.1.1`. Nếu thiếu/sai:

1. Build image theo mục 5.1.
2. Kiểm tra lại version.
3. Chạy `docker compose run --rm quality`.

### 6.4. Các package hỗ trợ đã đóng gói

| Package | Dùng để làm gì | Lệnh kiểm tra trong container | Mong đợi |
|---|---|---|---|
| NumPy | Tính toán số; hỗ trợ module ML | `python -c "import numpy; print(numpy.__version__)"` | 1.26.4 |
| PyYAML | Đọc config YAML | `python -c "import yaml; print(yaml.__version__)"` | 6.0.2 |
| python-dotenv | Hỗ trợ đọc `.env` khi module triển khai loader | `python -c "from importlib.metadata import version; print(version('python-dotenv'))"` | 1.0.1 |

Vào shell bằng `docker compose run --rm dev`, rồi chạy các lệnh trong bảng. Nếu thiếu/sai package: 1. Thoát shell. 2. Build image theo mục 5.1. 3. Kiểm tra lại package. Các dependency gián tiếp cũng được khóa trong `requirements/common.txt`; không cài/nâng chúng độc lập để chia sẻ với team.

## 7. Category F — Setup tự động và làm việc hằng ngày

### 7.1. Chạy setup tự động sau khi Git/Docker đã sẵn sàng

```powershell
powershell -NoProfile -ExecutionPolicy RemoteSigned -File scripts/setup_team.ps1
```

Script thực hiện đúng các thành phần trong structure hiện tại:

| Thứ tự | File được dùng | Kết quả |
|---|---|---|
| 1 | `.env.example` | Tạo `.env` nếu thiếu; giữ nguyên file đã có |
| 2 | `scripts/verify.ps1 -Scope all -Build` | Repo check, Git/Compose version và Docker Linux daemon |
| 3 | `compose.yaml`, `docker/Dockerfile`, `requirements/common.txt` | Validate Compose và build một runtime image chung |
| 4 | Service `quality`, `spark-test`, `dev pytest tests` | Black/Flake8, Spark/worker/Parquet smoke và toàn bộ Python tests hiện có |
| 5, tùy chọn | `scripts/install_cloud_cli.ps1` | Chỉ cài/kiểm tra portable gcloud/bq khi thêm `-WithCloudCli` |

Script không tự cài Git/Docker nếu máy thiếu; dùng Category A trước. `scripts/activate_tools.ps1` là bước riêng để dùng Cloud CLI trong terminal hiện tại, không phải cài thêm runtime. Có thể chạy lại setup sau khi pull thay đổi môi trường.

Setup mặc định dành cho local, không tải Cloud CLI hoặc đăng nhập tài khoản.
Windows cần CLI có thể chạy cùng lệnh với `-WithCloudCli`, hoặc dùng installer
ở mục 4.1. `contracts/` đã có fixture/validator M1; các cloud values trong
`configs/project.yaml` vẫn chờ chốt. Setup không cấp IAM hoặc tạo cloud resources.

Làm việc hằng ngày dùng `scripts/verify.ps1 -Scope all`; tài liệu dùng
`-Scope repo`, module dùng `data`/`ml`/`analytics`/`serving`. Scope thiếu tests
sẽ fail. [Agent workflow](agent_workflow.md) giải thích ownership, worktree,
giới hạn kiểm chứng và lệnh regression checks cho scripts.

### 7.2. Bắt đầu công việc của role

1. Mở Docker Desktop.
2. Vào repo, xử lý thay đổi local trước khi `git pull`.
3. Nếu runtime/lock thay đổi, chạy lại setup; nếu chỉ sửa code/docs thì dùng môi trường đang có.
4. Vào shell:

```powershell
docker compose run --rm dev
```

Code ở `/workspace` được mount từ repo trên máy; sửa code trong container sẽ xuất hiện trên host. Gõ `exit` để ra. Cloud CLI chạy ở PowerShell host sau activation, không phải trong service `dev`.

### 7.3. Bổ sung setup theo role và bàn giao cho M1 — bắt buộc trước tích hợp

1. **Mỗi role khai báo dependency trong repo:** ghi package/version, hướng dẫn chạy và checks của module; bổ sung dependency chuyên môn theo [quy ước requirements](../requirements/README.md). Không chỉ chạy `pip install` trên máy hoặc trong một container tạm rồi coi như đã bàn giao.
2. **M1 kiểm tra tương thích và chuẩn bị môi trường thực thi:** giữ baseline chung, resolve/lock dependency với owner của module, cập nhật image nếu stage chạy local hoặc cấu hình cài dependency nếu stage chạy cloud. Các stage phải có đủ thư viện thực sự sử dụng, không phụ thuộc môi trường Windows của member.
3. **Producer/consumer thống nhất interface:** dùng CLI, schema, config, URI và completed manifest theo [contracts](../contracts/README.md). Đủ thư viện chưa đảm bảo các stage trao đổi dữ liệu đúng.
4. **Với Dataproc:** cluster **không tự kế thừa Docker image, package hoặc file local của member**. M1 phải kiểm tra runtime tương thích, phân phối code/config có version qua đường đã kiểm tra (`--py-files`/`--files` theo plan), và chuẩn bị dependency bên thứ ba cho driver/executors cần chúng. Không coi việc gửi code là đã cài mọi dependency; không dùng lock local để tùy tiện ghi đè Spark/PySpark có sẵn trên cluster.
5. **Nghiệm thu tích hợp:** khi các stage đã được triển khai, M1 phối hợp owner chạy đường end-to-end từ clone sạch và các manifest/config đã khóa, ghi evidence và cleanup theo plan. Member chạy module riêng thành công hoặc setup local PASS **chưa chứng minh cả đồ án chạy được**.

Ví dụ: M3 dùng Firestore client nhưng chỉ cài trên máy M3 thì bước serving trên môi trường pipeline thiếu client vẫn lỗi. M3 cần khai báo dependency; M1 đưa đúng dependency vào môi trường chạy bước serving và cả hai xác nhận lại. Quy trình này dùng runtime và các file quản lý dependency hiện có, không yêu cầu dựng thêm ba hệ thống môi trường riêng.

Hiện repo mới có baseline chung và environment checks; dependency chuyên môn, đường phân phối Dataproc và pipeline end-to-end vẫn phải triển khai theo từng gate của plan.

## 8. Category G — Đăng nhập và quyền cloud khi có project thật

Chỉ thực hiện khi team đã điền resource chung và cấp quyền. Setup local không yêu cầu tài khoản GCP.

**Bước 1 — Activate Cloud CLI và kiểm tra tài khoản hiện có:**

```powershell
Set-ExecutionPolicy -Scope Process -ExecutionPolicy RemoteSigned
. ./scripts/activate_tools.ps1
gcloud auth list
gcloud config get-value project
```

**Bước 2 — Nếu chưa đăng nhập hoặc chưa chọn đúng project:**

1. Chạy `gcloud auth login`, chọn tài khoản riêng đã được cấp quyền.
2. Thay các placeholder dưới đây bằng giá trị team đã duyệt:

```text
gcloud config set project <APPROVED_PROJECT_ID>
gcloud config set compute/region <APPROVED_REGION>
```

3. Khi module cần Application Default Credentials (ADC), tự đăng nhập và đặt quota project:

```text
gcloud auth application-default login
gcloud auth application-default set-quota-project <APPROVED_PROJECT_ID>
```

4. Kiểm tra quyền đúng [access matrix](access_matrix.md); lỗi IAM giao M1/M3 xử lý. Không dùng chung credential/key. Không commit output chứa token/email.

ADC không được mount vào container local mặc định. Cloud clients, Dataproc smoke và Billing export được triển khai theo role/gate sau, không được coi là hoàn tất chỉ vì local smoke pass.

## 9. Category H — Linux/macOS

Script `setup_team.ps1` và installer portable chỉ hỗ trợ Windows x64. Runtime Compose có thể dùng trên Linux/macOS theo các bước dưới; lần setup hiện tại chưa xác minh hai hệ điều hành này.

1. Kiểm tra `git --version`, `docker version`, `docker compose version`. Nếu thiếu Git, cài từ [Git theo hệ điều hành](https://git-scm.com/install/); nếu thiếu Docker/Compose, làm theo [Docker installation](https://docs.docker.com/get-started/get-docker/) và chọn hệ điều hành tương ứng. Kiểm tra lại: Compose >= 2.24 và daemon chạy Linux containers.
2. Clone repo, mở thư mục chứa `compose.yaml`, tạo `.env` chỉ khi thiếu:

```sh
test -f .env || cp .env.example .env
```

3. Trên Linux, chạy `id -u` và `id -g`; điền kết quả vào `LOCAL_UID`/`LOCAL_GID` trong `.env` trước khi build. Dùng tài khoản phát triển không phải root. Windows/macOS thường giữ `1000:1000`.
4. Kiểm tra image bằng lệnh ở mục 5.1; nếu thiếu/sai runtime thì `docker compose build`. Các lệnh version tại Category D/E giống nhau giữa các hệ điều hành.
5. Kiểm tra `gcloud version`, `bq version`. Nếu thiếu hoặc sai, tải archive **591.0.0** đúng OS/architecture theo [Google versioned archives](https://docs.cloud.google.com/sdk/docs/downloads-versioned-archives), giải nén và chạy `google-cloud-sdk/install.sh` theo hướng dẫn nguồn; mở terminal mới và kiểm tra lại version. Không lấy một archive latest khác baseline mà không báo team.
6. Chạy `docker compose run --rm spark-test`, `docker compose run --rm test`, `docker compose run --rm quality` và ghi kết quả máy riêng.

Compose giữ kiến trúc `linux/amd64` để đồng bộ lock; Apple Silicon chạy giả lập nên có thể chậm hơn. Các bước cài host cho Linux/macOS dùng tài liệu chính thức theo OS; Category A là quy trình chi tiết dành cho Windows.

## 10. Checklist hoàn tất của từng thành viên

- [ ] Git, Docker/Compose và Cloud CLI/bq đạt các bước kiểm tra riêng.
- [ ] Python, Java, Spark/PySpark trong container đúng baseline.
- [ ] pytest, Black, Flake8 và package hỗ trợ kiểm tra được version.
- [ ] Spark smoke PASS, 3 environment tests PASS, quality PASS.
- [ ] Điền OS, commit SHA, version/check results và image ID vào `docs/setup_verification/member_<n>.md` của mình.
- [ ] Gửi PR xác nhận setup theo nhánh role; M2 tái lập từ clone sạch.

Lấy image ID để ghi evidence:

```powershell
docker image inspect bigdata-project-runtime:0.1.0 --format '{{.Id}}'
```

Chỉ ghi kết quả đã chạy. GCP/IAM chưa kiểm tra thì ghi rõ chưa kiểm tra. Xem [kết quả setup máy hiện tại](person1/setup/local_setup_result.md), [checklist đồng bộ](team_sync.md) và [giải thích cấu trúc repo](project_structure.md).
