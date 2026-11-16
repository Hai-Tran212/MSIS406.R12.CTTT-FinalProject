# M2 → M1 — input kỹ thuật cho Phase 4 sample local

**Bổ sung H01 cho scope rút gọn:** [M2 local comparison handoff](../../ml/h01_local_handoff.md)
cung cấp code/config, readiness và chuỗi CLI preparation → ALS/popularity →
metrics. Các yêu cầu runner/serving phía dưới được giữ như hồ sơ của đường
Phase 4 trước đó; chúng không chặn comparison local trong scope rút gọn.

Ngày: **16/11/2026**. Mục tiêu: M1 chuẩn bị đúng development cohort, gọi ML stage
và nối output vào serving local. Không yêu cầu cloud, credentials hoặc đủ 1M events.
Danh sách dưới đây chỉ là technical inputs/artifacts; không đặt ETA hay yêu cầu
M2 có model thật trước khi M1 chuẩn bị dữ liệu.

## A. Input cần trước khi tạo cohort / gọi readiness

| Input | Nội dung cần bàn giao |
|---|---|
| Exact code version | Branch + full commit SHA hoặc source package/checksum, gồm readiness, ML adapter và owner validators. Code đang local cần cung cấp file/package đúng bytes |
| Development protocol/config graph | `evaluation_protocol.yaml`, `ml_pipeline.yaml`, ALS/popularity/export configs và các supporting files thực dùng; paths, versions và SHA-256 |
| Window và data semantics | UTC, train/holdout start-inclusive/end-exclusive; contract Silver version, event weights, positive-interaction rules, candidate/known-user/label/evaluation-user và seen-item policies |
| Readiness executable | Script/module cùng dependencies và command đầy đủ để chạy từ repo/container root trên Silver path + exact completed manifest; output location, JSON schema và exit-code behavior |
| Resource guards | Các limits thực dùng; công thức scoring/workload tương ứng scorer hiện tại, ý nghĩa từng count và điều kiện pass/fail trước fit |
| ML command + validator | Command prefix stage `ml`, command validator nhận `--manifest`, config/support files cần khai báo trong runner; runtime/dependencies theo lock chung |

Các cửa sổ thời gian M2 đang thông báo:

```text
train:   [2019-10-01T00:00:00Z, 2019-11-01T00:00:00Z)
holdout: [2019-11-01T00:00:00Z, 2019-11-15T00:00:00Z)
```

M1 cần exact config hiện hành để giữ nguyên các semantics này, không cần mở
final-test labels/metrics. [Readiness JSON M2 đã gửi](../evidence/m2-readiness-phase2-real-01.json)
cho snapshot `phase2-real/01` hiện ghi limits:
`max_train_interactions=100000`, `max_scoring_pairs=1000000`, serving cap `20`.
Nếu implementation/limits đã đổi, bàn giao config và cách tính của version mới.

Readiness đã gửi dùng các paths `/inspection-scripts/`, `/inspection-src/`,
`/inspection-configs/`. JSON chỉ chứa references, chưa chứa executable/config
bytes để M1 tái lập. Cần các files tương ứng hoặc version mới có provenance rõ:

```text
check_ml_readiness.py SHA-256:
648f7ce7f4b37c5cbdd464c7868da684b915ff75980481fe8715c5076417b724
evaluation_protocol.yaml trong inspection SHA-256:
411b42bd4ad695f7ac47049eafefae63ceb62b95f9fb7930f7833fae896ec5a0
models/preparation.py trong inspection SHA-256:
c5d4270566984d5627e83196ba97e52474c8e35b2aa2fe983fdafdb8e6971eb3
```

Code ML trên nhánh `m2/m02-evaluation-contract` đã có adapter/validator/config.
Input cần bổ sung là **exact version thực dùng**, đặc biệt readiness/scorer và
population split mới, để đưa vào cùng checkout tích hợp; không yêu cầu viết lại
phần đã có.

## B. Giao diện ML stage mà runner M1 sử dụng

Command nhận `--input --input-manifest --output --config --run-id --attempt-id
--code-sha` và optional `--python-package`. Validator nhận `--manifest <uri>`;
validation không fit lại model. Command/dependencies/support files cần có tại
đúng paths trên container local.

Completed receipt `stage=ml` dùng namespace
`run_id=<id>/stage=ml/attempt_id=<id>/manifest.json`, gồm:

```text
status, stage, run_id, attempt_id, code_sha, contract_version
input_manifests [{uri, sha256, bytes}], input_sources
config {uri, sha256, bytes}, python_package (reference hoặc null)
output_uri, output_checksums [{uri, sha256, bytes}]
counts, duration_seconds
```

M1 cần output aliases hoặc child-manifest references để resolve exact
`top_k_serving`, `popularity_fallback`, model/mappings và metrics của cùng run.
Retry dùng attempt mới; completed model/export cũ và byte identities giữ nguyên.

## C. Input trả lại sau khi M1 bàn giao cohort mới

1. **Readiness report của đúng Silver manifest mới**, có source/config/code
   identities, date/event coverage, train users/items/interactions, evaluation
   users, cold/missing/excluded counts, scoring workload và kết quả từng guard.
   Report cũ có `evaluation_users=0`; không dùng nó xác nhận cohort mới.
2. **ML/export completed artifacts sau run thành công**, cùng exact paths,
   checksums và manifests. Đây là output để nối serving, không là prerequisite
   trước bước tạo cohort/readiness.
3. **Export schema/version và population config đã thống nhất với M3**:

```text
top_k_serving:
  user_id: raw BIGINT
  model_version: string
  k_requested: integer
  k_effective: integer
  recommendations: ordered array<{product_id: raw BIGINT, rank: integer, score: number}>

popularity_fallback:
  cùng model_version, K/rank/item schema; global fallback không cần user_id
```

Các counts `evaluation_users`, `generation_users`, `served_users` phải tách
riêng. Cần policy/artifact xác định served subset và mapping từ export schema
sang loader M3. Không cắt train/evaluation users để vừa cap 20. K hiện thấy ở
protocol M2 là 10, config M3 là 3; M1 cần config values và versions khớp nhau,
không tự chọn hoặc truncate recommendations. `k_effective=min(K, eligible candidates)`.

Nếu bộ pilot được nhắc tới với 314.804 interactions / 89.124 users / 46.897 items
thực sự tồn tại: input cần là exact selection/Silver manifests, logs, scope và
checksums tương ứng. Nếu chưa có thì không cần tạo pilot đó để trả lời tài liệu này.
