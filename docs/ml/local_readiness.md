# M2 local readiness — clean clone và reproducibility

Ngày kiểm chứng: **2026-11-11**, Asia/Bangkok. Owner: M2; M1 review input,
runtime và runner; M3 review semantics và serving handoff. Đây là bằng chứng
**synthetic/local**, chưa xác nhận real Silver, cloud, scale hoặc consumer acceptance.

## Clone sạch và runtime

Đã tạo local clone độc lập bằng `git clone --no-hardlinks --no-checkout`,
checkout detached tại `9edbd81dd1abc84cf7637d76ee5ef6f20b7277f6` và kiểm tra
tracked tree sạch. Không copy `.env`, `.venv`, credentials, datasets hoặc
GitNexus. CSV fixtures ra đúng LF nhờ `.gitattributes`, không sửa bytes thủ công.

Build image riêng `bigdata-m2-repro:9edbd81`; Compose project riêng
`m2repro20261111`. Chỉ clone được mount vào `/workspace`. Build sử dụng cache
Docker hiện có; đây không phải kiểm tra bootstrap trên máy hoàn toàn mới.

| Kiểm tra tự chạy từ clone | Kết quả |
|---|---|
| `scripts/verify.ps1 -Scope all -Build` | PASS; repository check, quality, Spark smoke và **259 tests** trong 655,81 giây |
| Runtime | Python 3.11.14, Java 11.0.29, PySpark 3.5.3; Spark `local[2]`, UTC, 4 shuffle partitions |
| Warnings pytest | 2 deprecation warnings PySpark SQLContext hiện có |

Image ID:

```text
sha256:8360f52bdf382bdf3f7d5f65d4011ddc39652e707b09fe570a93ceb07b128a7d
```

## Hai lần fit độc lập từ cùng Silver receipt

Lượt đầu chạy runner thật với `configs/pipeline_ml_local.yaml`: Bronze →
Silver → ML; analytics vẫn là placeholder được khai báo trong config.
Lượt hai gọi `models.run_ml` với **đúng Silver manifest, source package,
code/config và seed 42 của lượt đầu**, dùng attempt mới; không reuse model.
Giữ nguyên rank 8, 10 iterations và mọi policy/limits đã versioned.

Run ID `repro-fixture`, ML attempts `01` và `02`; root trong clone là
`artifacts/reproduction-02/runs/`. Lượt runner đầu mất 187,61 giây (đo wall
time gồm wrapper); lượt ML thứ hai mất 147,82 giây. Hai khoảng thời gian
không cùng phạm vi công việc, không dùng để so tốc độ.

| Population | Cả hai lượt |
|---|---:|
| Development Silver / train / holdout events | 20 / 10 / 10 |
| Train interactions / users / candidate items | 6 / 3 / 3 |
| Evaluation users / excluded label users | 2 / 3 |
| Cold users / cold items | 2 / 2 |
| Generated users / served users / missing predictions | 3 / 3 / 0 |
| Global fallback versions trong mỗi attempt | 1 |

Đã validate cả hai outer receipts bằng owner validator, rồi đối chiếu **11
bảng**: 5 preparation tables, 4 prediction/per-user-metric tables và 2 raw-ID
serving tables. Schema, counts, mappings, labels, IDs và thứ tự recommendation
phải khớp. Tolerance khai báo trước hai lượt: `rel_tol=1e-6`, `abs_tol=1e-8`
cho scores/metrics; preparation values so exact. Các negative controls chứng
minh phép đối chiếu từ chối IDs đổi, đảo thứ tự, float lệch lớn và NaN.

**Kết quả: PASS; cả 11 bảng khớp exact về giá trị sau khi bỏ riêng
`model_version` của serving; sai khác float lớn nhất quan sát được là 0.**
Trước khi bỏ version, mỗi bảng đã được kiểm tra mang đúng version trong receipt.
Metrics cũng khớp: ALS MAP@10 = 0,5; popularity MAP@10 = 2/3; cả hai Recall@10
và catalog coverage = 1. Đây là fixture nhỏ có K hiệu dụng 3, không dùng để
chọn model hoặc kết luận chất lượng trên dữ liệu thật.

Input/config/package references và counts trong hai receipts giống nhau.
Paths, attempt IDs, timestamps, receipt checksums và content-bound export
versions khác nhau đúng theo provenance của từng attempt. Không yêu cầu
Parquet/model files hoặc receipts giống byte-for-byte qua hai lần fit.
Một lần đối chiếu thành công không bảo đảm mọi môi trường Spark refit đều
cho scores giống bit-for-bit.

Các SHA-256 chính:

```text
protocol       411b42bd4ad695f7ac47049eafefae63ceb62b95f9fb7930f7833fae896ec5a0
source ZIP     a105ee66377476e6b6c041d3d2af42cfef7d49afac5481166e9d0ebd8f9e90d0
Silver receipt 2a7536bb291f670d9b64b503d780d62836f093e151255f5978cbe98d77f5e10c
ML attempt 01  62e31dd4adfb4051c152e6b1c92698a1c39c66fbf8b2c50022d7fdb8aa98a1ae
ML attempt 02  a827f0d33524692b118438d4e0e9851c513787ee60195b8e23c327e403ffd1d2
```

## Bounded synthetic benchmark

Đã chạy serial hai workload bằng code preparation, ALS, ranking và evaluator
hiện có. Mỗi user có 10 train views ngày 2019-10-15 và 1 repeat purchase ngày
2019-11-05; markers/fingerprints được tạo synthetic, không giả làm output M1
đã accepted. Tất cả nằm trong development window. Giữ nguyên limits 100.000
train interactions và 1.000.000 scoring pairs.

| Số đo | Case nhỏ | Case lớn |
|---|---:|---:|
| Input events / train interactions | 1.100 / 1.000 | 11.000 / 10.000 |
| Train/evaluation/generated users | 100 / 100 / 100 | 1.000 / 1.000 / 1.000 |
| Candidate items / scored pairs | 50 / 5.000 | 500 / 500.000 |
| Missing predictions / cold users/items | 0 / 0 / 0 | 0 / 0 / 0 |
| Preparation + materialize 5 tables, giây | 14,61 | 5,19 |
| ALS fit + input/factor validation, giây | 11,63 | 5,69 |
| Scoring + materialize predictions, giây | 3,82 | 3,33 |
| Evaluation, giây | 9,35 | 4,78 |
| Model save, giây | 3,46 | 2,18 |
| Model bytes, không tính hidden CRC files | 5.129 | 16.769 |

Đây là **mỗi case một quan sát trong cùng JVM**, theo thứ tự nhỏ rồi lớn,
không phải benchmark kiểm soát warm-up/cache/JIT hoặc nhiều lần lấy median.
Case lớn chạy sau nhanh hơn không chứng minh scale tốt hơn. Thời gian bao
gồm validations/actions tương ứng nhưng không gồm full runner, source I/O,
serving export hay live distributed overhead. Không đo peak JVM memory/spill;
metrics của purchases synthetic lặp lại không chứng minh chất lượng model.

Hai mapping plans đều chứa `SinglePartition` cho global sorted-ID window.
ALS vẫn score exact Cartesian pairs `users × candidates`; case lớn sử dụng
500.000 pairs, **không phải pilot ~1M events hoặc production scale acceptance**.
M2 cần đo mapping/shuffle/spill và chọn scoring strategy trên scope development
thật đã accepted trước khi mở rộng. Không chỉ tăng limits; mọi thay đổi candidate
hoặc tie policy phải theo protocol/review, không làm ngầm để chạy nhanh hơn.

## Audit trước real final test

Đây là checklist chuẩn bị, **chưa phải release freeze hoặc authorization**.
Theo [protocol](protocol.md), final-test access vẫn tắt và `data_sha256=null`.

- M1 bàn giao exact completed real Silver manifest, scope/reconciliation,
  development partitions và quyền đọc tương ứng. Không thay bằng CSV raw
  hoặc ML-sample manifest không đúng contract.
- M1/M3 review protocol và export; ghi nhận acknowledgement thực tế trước
  khi đổi `pending_consumer_review`. M2 không phụ thuộc Gold analytics.
- Trước final run, ghi code SHA, immutable source-package checksum, protocol
  và config-graph checksums, input manifest checksum, mappings checksum,
  declared model parameters và training/evaluation/generation/served scopes.
- Freeze model/protocol bằng development evidence; ghi authorization riêng
  trước khi mở final-test data. Không thêm final-test mode vào lệnh development.
- Mỗi run/retry có attempt riêng, input/output receipts và log. Exact rerun
  phải giữ nguyên frozen code/config/data và lý do tái lập; không dùng final
  metrics để chọn lại parameters. Giữ bản gốc nếu sửa metric/data code sau đó.

## Method and limitations for the report

The ML pipeline predicts future purchases for users known in the training
window. It aggregates positive event weights after the temporal split, freezes
train-only ID mappings and candidate items, and compares implicit ALS with
weighted popularity on the same eligible users and labels. Missing predictions
remain in the evaluation population with zero contribution; repeat purchases
are allowed. Serving exports raw user/product IDs and a same-version popularity
fallback. Current evidence comes from synthetic local runs; real-data accuracy,
distributed execution, scale and consumer acceptance remain unverified.

AI assistance was used for implementation and local verification. The evidence
above records executed checks; M2 remains responsible for ML claims, and human
review/acceptance by the affected owners is still pending.

## Evidence và bước bàn giao

Logs, clean clone, helper scripts, package, Parquet và models chỉ giữ local
dưới `artifacts/m2-reproducibility-20261111/`, không đưa vào Git. Trong clone,
`artifacts/reproduction-02/comparison.json` lưu counts, metrics, semantic table
hashes và receipts; helpers phục vụ audit fixture này, không phải production CLI.
`artifacts/synthetic-benchmark/results.json` lưu counts/timings/model sizes;
`mapping-plan-100.txt` và `mapping-plan-1000.txt` giữ physical plans.
Các commands của pipeline/validator dùng lại từ [runner guide](runner_integration.md).

Để tiến tới baseline thật: M1 cung cấp completed Silver manifest/artifacts và
scope cho phép; để cloud smoke: M1/team chốt resource/IAM/runtime/budget;
để acceptance serving: M3 xác nhận schema, semantics, fallback và read-back.
Các điểm này vẫn theo [remote I/O handoff](remote_io.md), chưa được thay thế
bởi kết quả local ở đây.
