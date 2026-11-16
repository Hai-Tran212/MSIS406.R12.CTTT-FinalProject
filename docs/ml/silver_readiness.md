# M2 readiness — Silver sample thật 20k

Ngày kiểm tra: **2026-11-16**, Asia/Bangkok. Owner M2; input do M1 bàn giao.
Kết luận: **Silver hợp lệ trong phạm vi kiểm tra ML, nhưng chưa đủ điều kiện
cho development ALS/evaluation hiện tại**. Chưa train trên sample thật này hoặc
mở final test.

## Input và cách kiểm tra

Snapshot: `silver-handoff/`, completed `bronze_to_silver` manifest của
`phase2-real/01`, contract 1.0.0. Trước đó 17 files đã đối chiếu hash/bytes
với evidence M1. Manifest SHA-256:

```text
066db106a0d3045a588ffa7959f8743b14d250587064a43997e56d8679b7dd9a
```

[check_ml_readiness.py](../../scripts/check_ml_readiness.py) dùng lại
`development_inputs` và `prepare_development`. Nó chọn/hash exact development
Parquet trước `spark.read`, kiểm tra schema/required values/fingerprints,
reconciliation của toàn Silver được chọn, split/weights, train mappings và
label eligibility. Không đọc source CSV nhiều GB, quarantine hoặc final partitions.

Lượt thực tế mount snapshot **read-only**, source/scripts/config ML hiện tại
read-only ở các mount riêng và chỉ mount thư mục report để ghi. Working directory
là root snapshot, nên references `configs/project.yaml` và `data_contract.yaml`
resolve đúng config lịch sử M1. Không copy config checkout mới đè lên snapshot.
Protocol/ALS/serving settings dùng bytes hiện tại và được ghi checksum trong report.

Runtime: Spark 3.5.3, `local[2]`, UTC, 4 shuffle partitions. Spark cảnh báo global
mapping window dùng single partition; chưa có bằng chứng mapping chạy tốt ở scale.

## Counts quan sát được

| Đại lượng | Giá trị |
|---|---:|
| Silver events đã đọc/validate | 19.996 |
| Train events / holdout events | 9.996 / 10.000 |
| Positive train interactions | 7.026 |
| Train users / candidate items | 2.867 / 4.148 |
| Holdout purchase events / distinct purchase pairs | 102 / 86 |
| Raw holdout purchase users / items | 79 / 73 |
| Cold purchase users / cold purchase items | 79 / 31 |
| Eligible purchase pairs / evaluation users | **0 / 0** |
| Excluded label users | 79 |
| Scoring pairs nếu generate cho toàn bộ train users | **11.892.316** |

Cả 79 users có purchase trong holdout đều không nằm trong train user mapping.
Đây không phải thiếu purchase events: có purchases nhưng không có warm eligible
labels theo objective đã versioned. Không đổi known-user definition hoặc windows
để biến sample này thành một experiment đủ điều kiện.

## Các blockers tách biệt

| Gate | Hiện trạng | Owner cần xử lý |
|---|---|---|
| Schema và dữ liệu Silver cho ML | PASS | M2 đã kiểm tra trong scope này; human acceptance riêng |
| Evaluation population | **FAIL: 0 users** | M1/M2 cần development sample có train history và eligible purchases cho cùng cohort |
| Training cap 100.000 interactions | PASS: 7.026 | Giữ nguyên |
| Scoring cap 1.000.000 pairs | **FAIL: 11.892.316** | M2 cần scoring strategy/benchmark và scope đã khai báo |
| Local consumer cap 20 served users | **FAIL nếu export toàn bộ 2.867 train users** | M2/M3 chốt generation/served scope riêng; không cắt evaluation population |

Tăng workload limits không giải quyết evaluation population rỗng. Sample là
`first_10000_logical_records_per_source`, chỉ có ngày 01/10 và 01/11/2019;
không phải complete-user-history hoặc pilot ~1M. Không dùng counts ở đây thay
cho bộ số pilot trong ảnh/chia sẻ của thành viên khác.

## Cách chạy lại

Từ repo root, Docker Linux engine đang chạy, dùng report attempt mới:

```powershell
docker compose run --rm -T --workdir /workspace/silver-handoff dev `
  python /workspace/scripts/check_ml_readiness.py `
  --input artifacts/run_id=phase2-real/stage=bronze_to_silver/attempt_id=01/silver `
  --input-manifest artifacts/run_id=phase2-real/stage=bronze_to_silver/attempt_id=01/manifest.json `
  --config /workspace/configs/evaluation_protocol.yaml `
  --als-config /workspace/configs/als.yaml `
  --serving-config /workspace/configs/serving.yaml `
  --max-events 20000 --output /workspace/artifacts/silver-readiness-20261116/attempt-02/readiness.json
```

CLI trả 0 khi inspection hoàn tất, kể cả có blockers; đọc `checks`, `blockers`
và readiness flags trước bước train. Lỗi bytes/schema/config hoặc vượt bound
làm command fail. Output không overwrite report cũ. Report có kind
`ml_readiness_not_training_receipt`, không phải completed preparation manifest.

Readiness gọi explicit `require_evaluation_users=False` để nhận diagnostics khi
population rỗng. Các training stages vẫn dùng default `True` và fail như trước;
ML production validators không được nới. Không có ALS fit, cross join hoặc
Parquet/model outputs trong command này.

Evidence local: `artifacts/silver-readiness-20261116/attempt-01/readiness.json`
và `readiness.log`; report lưu input/config/code identities. Base HEAD lúc chạy
là `30af35d`; code readiness chưa commit, nhận diện bằng `inspection_code`
checksums. Snapshot và reports tiếp tục nằm ngoài Git.

Kiểm chứng code: **20 readiness/preparation tests pass**; full
`verify.ps1 -Scope all` đạt quality, Spark smoke và **301 tests pass** trong
444,60 giây, có 2 PySpark SQLContext deprecation warnings cũ. Có 7 regression
cases mới cho diagnostics/limits/protocol/bounds và bảo toàn guard mặc định.
Log: `artifacts/ml-readiness-verification-20261116.log`. Regression suite dùng
synthetic fixtures; không fit model trên Silver thật trong lượt readiness này.

## Input cần M1 / quyết định cần team

M1 cần bàn giao sample development theo deterministic user cohort, giữ complete
user history trong scope đã thống nhất qua train và holdout, cùng
completed manifest/checksums và coverage/sampling provenance. Tránh chọn cohort
bằng final-test labels. M2 sẽ kiểm lại số eligible users trước bất kỳ fit nào.
Nếu có pilot 1M khác, cần exact Silver/preparation manifests để kiểm chứng counts.

M2 tiếp tục được phát triển/benchmark scoring trên synthetic data. M2/M3 phải
review nếu đổi `all_train_users` generation policy, served-user scope hoặc
ranking/candidate semantics; không đánh dấu accepted từ readiness report này.
