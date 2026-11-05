# Tự setup GCS lần đầu — Person 1 / Windows PowerShell

Ngày đối chiếu tài liệu: 04/11/2026. Hướng dẫn này chuẩn bị project/billing,
bucket private và kiểm tra upload/retry/read-back bằng code hiện có.
Đây là hướng dẫn để bạn tự thực hiện, chưa phải evidence cloud đã chạy.
Dataproc cluster/job/cleanup sẽ làm sau khi các bước GCS đạt.

## 1. Tạo project và liên kết billing trên trình duyệt

1. Mở [Google Cloud Console](https://console.cloud.google.com/), đăng nhập tài
   khoản Google bạn sẽ dùng cho đồ án.
2. Nếu trường/lab đã cấp project hoặc credits, dùng project/billing được cấp.
   Nếu tự làm bằng tài khoản cá nhân: mở menu chọn project trên thanh trên cùng,
   chọn **New project**.
3. Đặt project name dễ đọc, ví dụ `Ecommerce Big Data`. Trước khi tạo, xem
   **Project ID** được Google sinh ra; có thể sửa sang tên còn trống. Ghi lại
   chính xác ID. Name, ID và project number là ba giá trị khác nhau.
4. Tạo project, chọn lại đúng project vừa tạo trên thanh trên cùng.
5. Mở **Billing**, liên kết billing account phù hợp; nếu chưa có thì làm luồng
   đăng ký/xác minh của Google. Credit/trial phụ thuộc tài khoản; không giả
   định mọi thao tác miễn phí. Nếu là tài khoản trường bị chặn tạo project hoặc
   billing, cần người quản trị cấp project/quyền tương ứng.

Project ID là duy nhất toàn hệ thống và không đổi sau khi tạo; lưu ID này cho
cả team. [Google: tạo project](https://docs.cloud.google.com/resource-manager/docs/creating-managing-projects).

## 2. Đặt budget trước khi upload

Trong **Billing → Budgets & alerts → Create budget**:

1. Scope chọn project đồ án, tên ví dụ `ecommerce-study-budget`.
2. Chọn loại budget cảnh báo thông thường (**Alerts-only**, nếu giao diện có
   nhiều loại), kỳ theo dõi và mức tiền bạn/nhóm chấp nhận theo currency billing.
3. Thiết lập actual-spend alerts tại 50%, 80%, 100%; kiểm tra nơi nhận email.
4. Lưu budget; ghi mức tiền/currency/thresholds vào `docs/milestones.yaml`.

Budget Alerts-only **không tự chặn chi phí**. Theo dõi Billing và chỉ tạo
cluster khi đã chuẩn bị cách cleanup. Không cần thêm hệ thống tự động tắt
billing trong lần setup này. [Google: budgets](https://docs.cloud.google.com/billing/docs/how-to/budgets).

## 3. Mở terminal và activate CLI của repo

Mở PowerShell tại `bigdata_project` — thư mục có `compose.yaml`:

```powershell
Set-Location 'D:\tranh\Documents\Study\BigData\bigdata_project'
Test-Path ./compose.yaml
Set-ExecutionPolicy -Scope Process -ExecutionPolicy RemoteSigned
. ./scripts/activate_tools.ps1
gcloud version
```

Mong đợi `True` và `Google Cloud SDK 591.0.0`. CLI portable đã có ở
`.tools/google-cloud-sdk`; nếu thiếu, dùng installer theo
[team setup](../../team_setup.md#41-google-cloud-cli--lệnh-gcloud).
Process execution policy chỉ áp dụng terminal hiện tại; policy tổ chức vẫn
cần tuân theo. Mỗi terminal mới cần activate lại.

Đặt ba biến, thay Project ID ví dụ bằng ID thật đã tạo:

```powershell
$projectId = 'ecommerce-bd-2026-ab12'
$region = 'asia-southeast1'
$bucketName = "$projectId-data"
```

`asia-southeast1` là Singapore, là lựa chọn minh họa gần Việt Nam; nếu
trường/nhóm yêu cầu location khác, dùng location đó. Khi chọn Dataproc và
BigQuery sau này, cần kiểm tra tương thích location với bucket. Đây không
phải khẳng định region rẻ nhất. [Google: locations](https://docs.cloud.google.com/storage/docs/locations).

## 4. Đăng nhập CLI, chọn project và bật Storage API

```powershell
gcloud auth login
gcloud auth list
gcloud config set project $projectId
gcloud config get-value project
gcloud projects describe $projectId
gcloud services enable storage.googleapis.com --project=$projectId
```

Trình duyệt sẽ mở để bạn đăng nhập. Dùng đúng tài khoản ở bước 1. Tài khoản
đang active có dấu `*`; project được in ra phải là ID bạn vừa chọn. Nếu một
lệnh lỗi, xử lý trước khi chạy bước kế tiếp. Bật API cần quyền quản lý service
usage trên project. [Google: bật APIs](https://docs.cloud.google.com/service-usage/docs/enable-disable).

## 5. Tạo một bucket private

Bucket là nơi chứa object/file. Dùng một bucket cho đường chạy nhỏ của đồ án,
chọn **Standard**, location tường minh, IAM Uniform và public access prevention:

```powershell
gcloud storage buckets create "gs://$bucketName" --project=$projectId --location=$region --default-storage-class=STANDARD --uniform-bucket-level-access --public-access-prevention --labels=project=ecommerce-bigdata,environment=dev
```

Nếu tên đã bị dùng, đổi `$bucketName`, ví dụ thêm hậu tố riêng, rồi chạy lại.
Tên bucket cũng duy nhất toàn hệ thống. Các flags đã đối chiếu với CLI 591.0.0
trong repo. Không bật thêm HNS, Autoclass, replication hoặc retention lock
cho đường nhỏ này. Giữ soft-delete mặc định, ghi lại policy; muốn thay đổi
chính sách retention/cleanup chung thì review với team trước.
[Google: bucket creation](https://docs.cloud.google.com/storage/docs/creating-buckets),
[CLI flags](https://docs.cloud.google.com/sdk/gcloud/reference/storage/buckets/create).

Kiểm tra:

```powershell
gcloud storage buckets describe "gs://$bucketName"
gcloud storage ls "gs://$bucketName/"
```

Bucket trống có thể chưa liệt kê object. Trong Console → Cloud Storage →
Buckets → bucket vừa tạo, kiểm tra location, Standard, Uniform và public
access prevention. Uniform dùng IAM thay cho ACL từng object;
public access prevention giúp ngăn public sharing qua IAM/ACL.
[Uniform](https://docs.cloud.google.com/storage/docs/uniform-bucket-level-access),
[public access prevention](https://docs.cloud.google.com/storage/docs/using-public-access-prevention).

Nếu tạo project cá nhân, tài khoản tạo thường đã có quyền quản trị project.
Nếu project do trường/nhóm quản lý, người quản trị cần cấp quyền tạo bucket
phù hợp. Với một bucket đã tạo sẵn, uploader cần quyền tạo và đọc object;
Object Creator một mình không đủ cho `exists/reload` khi retry. Phân quyền
hằng ngày ở phạm vi bucket với role phù hợp như Storage Object User; không
cấp Owner/Editor cả project cho cả nhóm để vượt lỗi. M2/M3 chỉ đọc có thể dùng
Storage Object Viewer trên phạm vi được chấp nhận, nhưng viewer ở cấp bucket
đọc được mọi object trong bucket. Việc chia sẻ quyền team cần review riêng.
[Google: Storage IAM roles](https://docs.cloud.google.com/storage/docs/access-control/iam-roles).

## 6. Đăng nhập ADC để Python uploader dùng được

CLI và thư viện Python dùng hai cơ chế credentials khác nhau. Đã login CLI
chưa đảm bảo Python `storage.Client()` chạy được:

```powershell
gcloud auth application-default login
gcloud auth application-default set-quota-project $projectId
```

Đăng nhập cùng tài khoản với CLI. Quota-project cần quyền
`serviceusage.services.use`; nếu bị từ chối trong project do người khác quản
lý, nhờ admin cấp quyền phù hợp như Service Usage Consumer trên project.
[ADC local](https://docs.cloud.google.com/docs/authentication/set-up-adc-local-dev-environment),
[quota project](https://docs.cloud.google.com/sdk/gcloud/reference/auth/application-default/set-quota-project).

Activation script chọn `CLOUDSDK_CONFIG=.tools/gcloud-config`. Đã kiểm tra
code google-auth Python đang cài: nó cũng tìm ADC trong config directory này.
Luôn chạy Python trong terminal đã activate. Không mở/chia sẻ/commit ADC,
không cần tải service-account key JSON cho bước local này. Login Windows
không tự đưa credentials vào Docker hoặc Dataproc. Các lệnh GCS bên dưới
chạy bằng `.venv` trên Windows; Spark local vẫn dùng Docker như trước.

## 7. Thử bằng sample nhỏ và immutable uploader

Mẫu October khoảng 1,35 MB đã có từ Phase 2. Cài dependency lock nếu cần:

```powershell
uv pip install --python .venv/Scripts/python.exe --require-hashes -r requirements.txt
$env:PYTHONPATH = 'src'
$samplePath = 'data/samples/run_id=phase2-real/stage=etl_sample/attempt_id=01/source-00.csv'
$objectName = 'bronze/samples/run_id=phase2-real/source-00.csv'
Test-Path $samplePath
```

Nếu `uv` chưa có, dùng `.venv/Scripts/python.exe -m pip install
--require-hashes -r requirements.txt` với cùng lock. Nếu sample không có,
tạo theo [runbook Phase 2](../ingestion/runbook.md#phase-2--bronze-silver-và-samples-local).

Upload lần đầu:

```powershell
.venv/Scripts/python.exe -m ingestion.upload_to_gcs --input $samplePath --bucket $bucketName --object $objectName --source-month 2019-10 --output artifacts --run-id gcs-setup-oct --attempt-id 01
```

Mong đợi `uploaded: gs://...`. Manifest local ở
`artifacts/run_id=gcs-setup-oct/stage=bronze_upload/attempt_id=01/manifest.json`,
chứa URI, generation, SHA-256, bytes và tháng source. Nếu bạn đã dùng attempt
này trước đó, chọn attempt mới. Không chỉnh manifest để làm một lần lỗi trông
như thành công. Prefix này là sample, không gắn nhãn full source.

Thử retry, **giữ nguyên object/input**, chỉ đổi attempt manifest:

```powershell
.venv/Scripts/python.exe -m ingestion.upload_to_gcs --input $samplePath --bucket $bucketName --object $objectName --source-month 2019-10 --output artifacts --run-id gcs-setup-oct --attempt-id 02
gcloud storage objects describe "gs://$bucketName/$objectName"
```

Mong đợi `skipped_same_checksum`; generation hai manifests giống nhau.
Đây là kiểm tra code của repo trên cloud thật, không chỉ test `gcloud cp`.

## 8. Download và đối chiếu bytes

```powershell
$readbackDir = 'artifacts/gcs-setup-readback'
New-Item -ItemType Directory -Force -Path $readbackDir | Out-Null
$downloadPath = "$readbackDir/source-00.csv"
gcloud storage cp "gs://$bucketName/$objectName" $downloadPath
$localSha = (Get-FileHash -LiteralPath $samplePath -Algorithm SHA256).Hash
$remoteSha = (Get-FileHash -LiteralPath $downloadPath -Algorithm SHA256).Hash
$localSha -eq $remoteSha
```

Mong đợi `True`. Lệnh download có thể cập nhật bản download trong thư mục
read-back riêng; không ghi đè sample/raw gốc. Lấy generation/checksum từ hai
manifest upload để đối chiếu thêm. Có thể lưu bucket/object metadata vào
`artifacts/gcs-setup-readback/` qua `Out-File -Encoding utf8`; các output này
chỉ local, không đưa credential vào evidence.

Nếu muốn thử collision: dùng sample November (`source-01.csv`) upload vào
cùng `$objectName` với run/attempt riêng. Mong đợi `immutable collision`,
exit nonzero và generation object gốc không đổi. Không sửa raw source để thử.

## 9. Ghi cấu hình và lưu bằng chứng

Mở `configs/project.yaml`, sửa đúng ba field, giữ các field còn lại:

```yaml
cloud:
  project_id: YOUR_REAL_PROJECT_ID
  region: asia-southeast1
  gcs_bucket: YOUR_REAL_BUCKET_NAME
  bigquery_dataset: null
  firestore_database: null
  bigquery_load_route: null
```

`gcs_bucket` là tên bucket, không có `gs://`. `.env` nếu dùng thì điền cùng
giá trị `GCP_PROJECT_ID`, `GCP_REGION`, `GCS_BUCKET`; env file không thay cho
CLI arguments vì loader cloud/env chưa được triển khai. Không đưa credentials
vào cả hai file. Các stage manifests cũ giữ checksum config cũ: sau khi sửa
config, validator checksum có thể báo mismatch; giữ nguyên evidence cũ và chạy
attempt mới nếu cần xác nhận với cấu hình mới.

Ghi kết quả thật vào `docs/access_matrix.md`, `docs/milestones.yaml` và hồ sơ
M1; chỉ đánh dấu phần đã kiểm tra. Tối thiểu giữ project/bucket/location,
bucket policies, upload manifests, SHA read-back, budget scope/thresholds.
Tài khoản thật/credential giữ riêng; evidence versioned tránh token và thông
tin cá nhân không cần thiết. Không sửa `phase2-validation.json` local cũ thành
cloud passed chỉ vì bucket đã tạo được.

## 10. Upload source đầy đủ khi sample/retry/read-back đã đạt

Đây là bước tùy thời điểm thực hiện: hai CSV tổng khoảng 14,7 GB. Upload/hash
toàn file sẽ lâu hơn sample; cần mạng, thời gian và ngân sách đã chốt.

```powershell
.venv/Scripts/python.exe -m ingestion.upload_to_gcs --input data/raw/2019-Oct.csv --bucket $bucketName --object bronze/source/2019-10/2019-Oct.csv --source-month 2019-10 --output artifacts --run-id bronze-source-oct --attempt-id 01
.venv/Scripts/python.exe -m ingestion.upload_to_gcs --input data/raw/2019-Nov.csv --bucket $bucketName --object bronze/source/2019-11/2019-Nov.csv --source-month 2019-11 --output artifacts --run-id bronze-source-nov --attempt-id 01
```

Không dùng upload Console hoặc `cp` để ghi đè Bronze đã chốt. Giữ manifests
của cả hai tháng; retry chọn attempt mới, giữ URI source/checksum nếu cùng file.

## Tiêu chí đã setup GCS xong

- [ ] Đúng project, billing liên kết, có budget cảnh báo.
- [ ] Bucket Standard/region đã chọn, Uniform, public access prevention.
- [ ] CLI và Python ADC đều hoạt động với tài khoản đúng.
- [ ] Sample upload được; retry cùng checksum skip và generation không đổi.
- [ ] Download read-back cùng SHA-256.
- [ ] Config và evidence ghi đúng resource thật.

Sau đó mới chuẩn bị Dataproc: API/quota, VM service account, IAM/network,
dependency distribution, một cluster/run với timeout/idle/max-age, GCS job và
cleanup/absence proof. Những mục đó vẫn cần để hoàn tất Phase 2 cloud; setup
bucket và upload thành công chưa chứng nhận Dataproc đã chạy.

## Lỗi thường gặp

| Lỗi | Kiểm tra |
|---|---|
| `gcloud` không tìm thấy | Activate lại `scripts/activate_tools.ps1` trong terminal này |
| `403` / permission denied | `gcloud auth list`, project đang chọn và quyền cụ thể bị thiếu; nhờ admin cấp ở đúng phạm vi |
| Python `DefaultCredentialsError` | Login ADC trong terminal đã activate; nếu trước đây có đặt `GOOGLE_APPLICATION_CREDENTIALS`, kiểm tra nó có đang trỏ credential cũ không |
| CLI chạy được nhưng Docker báo thiếu ADC | Windows login không tự mount credentials vào container; dùng host `.venv` cho tutorial này |
| Quota project / `serviceusage.services.use` | Set-quota-project đúng project và kiểm tra role Service Usage Consumer nếu thiếu |
| Bucket name unavailable | Chọn tên bucket khác, cập nhật biến/config tương ứng |
| Billing disabled | Kiểm tra billing account đã liên kết và trạng thái tài khoản |
| Attempt manifest đã tồn tại | Chọn `--attempt-id` mới, không xóa/ghi đè evidence cũ |

Các thay đổi IAM/Billing dùng chung cần M1/M3 review theo plan; không cần tạo
service-account key hoặc cấp quyền public để giải quyết lỗi đăng nhập.
