# Cấu hình chung

`project.yaml` là nơi cả team thống nhất tên project cloud, region, bucket, dataset, database, phạm vi dữ liệu và timezone. Các giá trị `null` chưa được chốt; module cần giá trị đó phải báo thiếu cấu hình, không tự tạo giá trị mặc định khác.

| Giá trị trong YAML | Biến môi trường thống nhất |
|---|---|
| `project.name` | `PROJECT_NAME` |
| `cloud.project_id` | `GCP_PROJECT_ID` |
| `cloud.region` | `GCP_REGION` |
| `cloud.gcs_bucket` | `GCS_BUCKET` |
| `cloud.bigquery_dataset` | `BIGQUERY_DATASET` |
| `cloud.firestore_database` | `FIRESTORE_DATABASE` |

Compose tự đọc `.env` để resolve `LOCAL_UID`/`LOCAL_GID` cho container. Việc này chưa phải loader YAML/cloud của module Python.

Thứ tự resolve mà các role phải triển khai cho module: đọc YAML chung → áp dụng biến môi trường **không rỗng** → ghi lại cấu hình thực dùng và checksum trong manifest. `.env` cá nhân chỉ nạp khi chạy local; biến cùng tên đã có trong process được ưu tiên hơn `.env`. Loader này chưa được triển khai ở bước setup chung. Khi cloud đã chốt, không đổi resource chung qua `.env` trong một lần chạy tích hợp mà không ghi quyết định và config thực dùng.

Cấu hình chuyên môn nằm ở file của role (`data_contract.yaml`, `evaluation_protocol.yaml`, `analytics.yaml`, `serving.yaml`) khi được tạo. Chúng phải tham chiếu cấu hình chung thay vì tự định nghĩa resource/study window khác.

[data_contract.yaml](data_contract.yaml) đã có ở Phase 1: schema/rules của
Bronze → Silver/quarantine, với `shared_config: configs/project.yaml` để lấy
study months. Contract đang chờ consumer review; Phase 2 đã dùng cùng contract
cho Spark/Parquet và mẫu thật local theo [runbook](../docs/person1/ingestion/runbook.md#phase-2--bronze-silver-và-samples-local).

[sampling.yaml](sampling.yaml) giữ giới hạn prefix ETL và chính sách ML
`xxhash64`/`pmod`, study window, buckets và source manifest ID. Mẫu ML giữ
history trong Silver snapshot được khai báo; prefix ETL không xác nhận history
đầy đủ từ hai source gốc. Khi đổi snapshot, cập nhật source manifest ID trước
khi chạy ML sample. Cloud vẫn nhận bucket/object qua CLI tường minh; chưa có
resource chung hoặc loader cloud/env được freeze.

[pipeline.yaml](pipeline.yaml) là config runner Phase 3. Mặc định chỉ chạy
ba commands synthetic local, với validator/contract version rõ ràng. Runner
không tự chạy cloud khi thiếu resource. Mode Dataproc đọc project/region/bucket
từ `shared_config` chung, từ chối giá trị lặp khác file chung và input/output
không phải GCS trước khi tạo cluster. Các settings riêng của cluster và
commands/validators thật cần chốt theo [runbook Phase 3](../docs/person1/ingestion/runbook.md#phase-3--runner-local-retry-và-cleanup).

Runner giữ ba stage trên và cho phép thêm duy nhất `stages.serving` trong
`execution: local`, dùng cùng cấu trúc `command`, `validator`, `config`, `files`,
`contract_version`. Stage này nhận exact accepted **ML manifest** và ML output
root; analytics/ML vẫn là hai consumer Silver độc lập. Validator serving của
owner phải pass để cả run đạt. Không cấu hình serving thì behavior cũ giữ nguyên.
Config có serving trong Dataproc mode bị từ chối; cloud serving chưa triển khai.
Xem [hướng dẫn tích hợp local](../docs/person1/ingestion/runbook.md#phase-4--phần-m1-cho-sample-local).

- Chỉ commit cấu hình có thể chia sẻ trong team.
- Giá trị cá nhân hoặc bí mật dùng `.env`/credential riêng và phải được bỏ qua bởi Git.
- Dùng đường dẫn tương đối của repo; không ghi đường dẫn riêng của máy.
- Thay cấu hình ảnh hưởng module khác cần trao đổi với người nhận dữ liệu trước khi merge.
