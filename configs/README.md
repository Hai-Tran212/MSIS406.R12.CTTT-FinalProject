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

[evaluation_protocol.yaml](evaluation_protocol.yaml) là draft M02 của M2:
baseline-only, purchase objective, weights, windows, candidates/population,
metrics và final-window checksum. Chưa mở real final test hoặc xác nhận consumer
approval. Xem [ML protocol](../docs/ml/protocol.md) và fixture/expected results.

[popularity.yaml](popularity.yaml) khai báo weighted-popularity baseline bằng
tổng train preference và tham chiếu evaluation protocol; không định nghĩa lại
K/windows/weights. Công thức vẫn chờ consumer review. Xem
[pipeline development và evaluator](../docs/ml/popularity.md).

[als.yaml](als.yaml) khai báo một implicit ALS baseline local cố định, seed và
workload limits; tham chiếu cùng evaluation protocol và popularity config để
so sánh công bằng. Xem [ALS local và model persistence](../docs/ml/als.md).

[als_eval_only.yaml](als_eval_only.yaml) giữ cùng parameters/protocol/caps nhưng
chỉ generate cho toàn bộ frozen evaluation users; train vẫn dùng toàn bộ data.
Dùng direct `models.run_als`, không dùng serving pipeline `models.run_ml`.
Xem [preflight và bàn giao cohort mới](../docs/ml/eval_only_generation.md).

[serving_export.yaml](serving_export.yaml) là draft contract export của M2 cho
M3: all-train-user raw-ID top-K và global popularity fallback cùng version.
Không thay config vận hành serving hoặc cấp quyền activation của M3. Xem
[fixture và consumer checks](../docs/ml/serving_export.md).

[ml_pipeline.yaml](ml_pipeline.yaml) nối các component M2 qua một stage `ml`
đúng contract runner. [pipeline_ml_local.yaml](pipeline_ml_local.yaml) dùng
Silver/ML thật trên fixture và analytics placeholder; không thay rehearsal
`pipeline.yaml` hoặc cấu hình cloud. Xem [integration guide](../docs/ml/runner_integration.md).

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

[cohort.yaml](cohort.yaml) là policy opt-in ban đầu cho raw user-hash cohort,
giữ history trong declared window thay vì lấy prefix. Hai policy H02 riêng
[cohort_h02_v1.yaml](cohort_h02_v1.yaml) và
[cohort_h02_v2.yaml](cohort_h02_v2.yaml) dùng cùng sampler/window, giữ nguyên
config cũ. V2 chứa toàn bộ hash cohort v1 và thêm một bucket cố định trước
readiness v2. Tỷ lệ sampling không bảo đảm eligible users hoặc workload;
kiểm exact Silver bằng readiness M2 và ghi actual coverage/limitations theo
[H02 handoff](../docs/person1/ingestion/h02_cohort_handoff.md).

[cohort_h02_v3.yaml](cohort_h02_v3.yaml) là bước retention resource-only trên
CSV full-history v2: giữ residues 0–95 modulo 101, cố định trước readiness v3.
Mỗi retained user vẫn giữ đầy đủ history; phải kèm lineage v2, không gọi đây
là một lần quét original raw độc lập. Policy này xử lý v2 vượt scoring cap
bằng cùng sampler hiện có, giữ nguyên ML/caps và các config/run cũ.

[cohort_h02_v4.yaml](cohort_h02_v4.yaml) khai báo expansion 10x v2, giữ history
và dùng preflight eval-only M2. Policy/budget và output mới được ghi trong
[H02 v4](../docs/person1/ingestion/h02_v4_cohort_handoff.md); không đổi các
config/run v1/v2/v3 hoặc default ML path.

[cohort_h02_v5.yaml](cohort_h02_v5.yaml) giữ 60/101 hash residues từ CSV v4
sau khi v4 vượt cap scoring; giữ history của mỗi retained user và lineage v4.
Không quét lại raw hoặc cắt catalog/evaluation users. Counts và tradeoff nằm
trong [expanded-cohort results](../docs/person1/ingestion/h02_v4_results.md).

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

[history_popularity.yaml](history_popularity.yaml) là experiment bổ sung do
người dùng giao M1 ngày 19/11: weighted train history trước, popularity fallback
không trùng, stage/config riêng và cùng preparation/evaluator v5. Không sửa
ALS/popularity/protocol cũ. [Semantics, guards và commands cho M2](../docs/ml/history_popularity.md).

- Chỉ commit cấu hình có thể chia sẻ trong team.
- Giá trị cá nhân hoặc bí mật dùng `.env`/credential riêng và phải được bỏ qua bởi Git.
- Dùng đường dẫn tương đối của repo; không ghi đường dẫn riêng của máy.
- Thay cấu hình ảnh hưởng module khác cần trao đổi với người nhận dữ liệu trước khi merge.
