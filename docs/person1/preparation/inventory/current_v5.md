# Inventory — H02 v5 đã giao M2

Snapshot data/runtime ngày 18/11/2026; trạng thái cập nhật 20/11/2026.
H03 v5 đã nhận và M1 đã read-back model/predictions/metrics. M3 đã giao receipts
independent H04 comparison PASS. M1 chấp nhận data/cohort v5 cho development
comparison. Follow-up 20/11 ghi ACK ML baseline M2 và producer History +
Popularity; M3 replay phương pháp thêm còn pending. Identities lịch sử giữ nguyên.

## 1. Source và config

| Thành phần | Identity |
|---|---|
| Data-production execution source base | `6c77ea1b70cf3d20fc4fd5e99369a4330820bc57` |
| Delivered source archive | `project-source.zip`, 725.306 bytes |
| Source archive SHA-256 | `18ec96284927aac102e3a84e7d84dbfb358bde46e521d333904b314a64aecafe` |
| Generation config | `configs/als_eval_only.yaml`, `generation_scope=evaluation_users` |
| Eval-only config SHA-256 | `e6a3216939513e5e144576efb25f2dc720cf15f97ec65eb140260e4916c07dfb` |
| Evaluation protocol SHA-256 | `411b42bd4ad695f7ac47049eafefae63ceb62b95f9fb7930f7833fae896ec5a0` |
| V4 policy SHA-256 | `28dce0f151002bafe4f08c4e7baf6d477b82d4cc07b1e811ed88922a21ef1e97` |
| V5 policy SHA-256 | `34a9888ac53aa8045a5799995bf4f2aee90ab3c48dc7018317b567ef6ed4e8e8` |

V4/v5 policies là per-run files chưa commit lúc execution; exact bytes có trong
data/source snapshots và evidence. Không suy từ base SHA rằng các policy đó
đã nằm trong Git tree `6c77ea1`. Commit publish tài liệu/config về sau không
thay `code_sha` hoặc checksum của các run và ZIP lịch sử.

Đủ 12 config/runtime references, bytes và SHA-256 được ghi trong
[evidence v5](../../evidence/h02-expanded-cohort-20261118.json), mục
`configuration_references`. Default `als.yaml` vẫn là all-train generation.

## 2. Input và lineage

| Thành phần | Reference |
|---|---|
| V5 Silver manifest | `artifacts/cohort-h02-v5-20261118/runs/run_id=cohort-h02-v5-20261118/stage=bronze_to_silver/attempt_id=01/manifest.json` |
| Manifest bytes / SHA-256 | 62.888 / `db824408546b3c4b8d9cf2bc45b7ef17c0eaa524292c0876e32e4e39f91ad4a1` |
| Primary data ZIP SHA-256 | `10d179775c4b76c959327680c6dd93921112f732d743abcf5c672d67bd3cffeb` |
| Parent-v4 ZIP SHA-256 | `3f1a8af5e7d20d8d72a42ea9f9cf0e714d26572fc5267e8fbd9e973e1c4b51e5` |
| Counts/coverage | [Phụ lục v5](../report/cohort_v5_en.md) |

Effective policy: v4 raw-source hash selection, sau đó v5 giữ residues 0–59
modulo 101. V5 giữ đầy đủ history của retained users từ v4; không phải một
lần scan original sources độc lập. V4 và v5 đều giữ nguyên artifacts cũ.
Raw source identity là size/mtime, không phải full-source SHA-256.

## 3. Runtime và validation đã quan sát

Python 3.11.14 / Java 11.0.29 / Spark 3.5.3, UTC, actual master `local[2]`.
Image `bigdata-project-runtime:0.1.0` có ID
`sha256:6f2061a3ba1887f2dfbdfbe19eb7c411f593084450822bcabb12a75b69fa1734`.
Driver-memory setting 1g, shuffle 4; Docker capacity 8 CPUs và 8.218.959.872
bytes RAM. Đây không phải peak RAM hoặc bằng chứng multi-node scalability.

V4 scan: 1.111,54 giây; v5 bounded retention: 14,73 giây. Silver/readiness/EDA
và clean receiver counts/checks đã pass. Full quality/runtime verification:
365 tests pass, 2 deprecation warnings, 644,37 pytest seconds. Source/config
refs và log identity nằm trong evidence; không chạy lại suite chỉ để viết docs.

## 4. ZIP chuyển M2

Outer ZIP: `h02-expanded-m1-to-m2-20261118.zip`, **16.779.445 bytes**.
SHA-256: `18a745ba9a30476d1920299a5f5635855dd18fc3c282cf1c577d6a64ec431b64`.

Theo yêu cầu người dùng, ZIP và `.sha256` đã chuyển ra ngoài repository, tại
`D:\tranh\Documents\Study\BigData\`. Internal payload/receipts giữ nguyên.
Metadata/inner archives vẫn ở
`artifacts/handoffs/m1-h02-expanded-20261118/attempt-01/` trên máy M1.
Git push không chuyển dataset hoặc ZIP này.

Người dùng xác nhận đã gửi ZIP cho M2. Giữ [inventory v3](current_v3.md)
làm lịch sử; không relabel source/receipts của gói H02 bằng SHA H03.

## 5. H03/H04 bổ sung ngày 19/11/2026

Execution source H03 và M3 H04: `9ed413c5f6fa2120b9a5f8fa0b9d6d2b790a746e`.
H03 data overlay `m2-h03-v5-20261119.zip`: 16.661.171 bytes, SHA-256
`f69c6fa3cb5c3feadc10bc884ac1e70d8cfb7d2e66ccf5f528aff1a635e48745`.
Silver input vẫn đúng manifest M1 đã giao. Có đủ năm preparation tables,
saved ALS model, metrics, bốn prediction/per-user tables, commands và logs.

M1 xác minh 239 source files/483 payload files và đọc lại model, full train
factors, predictions/per-user/scalar metrics PASS trong
`artifacts/m1-reviews/m2-h03-v5-20261119/attempt-01/`.
M3 receipts của run `m3-h03-v5-rerun-20261119-02`, attempt `01` đã nhận tại
`artifacts/handoffs/m3-h04-v5-20261119/attempt-01/`; manifest hashes,
counts và metrics khớp H03, comparator PASS/differences rỗng.
Gói M3 không chứa model/Parquet của rerun để M1 kiểm lại payload đó.

[H04](../reproduction/h04_draft.md) ghi exact commands, metrics/tolerance và
timing. [M1 acknowledgement](../reproduction/h04_m1_acknowledgement_20261119.md)
và [review evidence](../../evidence/h04-v5-review-20261119.json) ghi rõ phần đã
xác nhận tại snapshot 19/11; follow-up bên dưới bổ sung trạng thái mới.

## 6. H03/H04 extension — 20/11/2026

M2 execution source: `959b812c8c51551c9d0dd4928d03e70bb8e7449c`;
M2 report publication: `a61663e4328617047e9560c703eee7c866c887e0`.
Run `m2-history-popularity-v5-20261120`, stage
`history_popularity_development`, attempt `01` dùng exact H03 preparation
SHA-256 `a49cf4560fa80e207584fbca9ba88f3e6e395253395e3a1b6df48d1a97c76fdd`.

Overlay `m2-history-popularity-v5-20261120.zip`: 138.181 bytes, SHA-256
`56c0397ac0fbe3659ebb7ab03112151d6d9cef1e020f2e873980a60b34b1ccb2`.
Giữ H03 ZIP cũ làm input; ZIP mới không chứa source hoặc monthly raw CSVs.
M1 kiểm source 254 files, 37 payload files mới và 484 H03 files; đọc lại
predictions/per-user/scalar metrics và analysis ba methods PASS, không refit.
Kết quả là M2 producer chính thức, không dùng M1 smoke thay thế.

[Follow-up evidence](../../evidence/h03-h04-history-review-20261120.json)
ghi source/hash/output references và nội dung ACK baseline M2 nhận từ file
mang tên draft. [H04 extension](../reproduction/h04_history_popularity_20261120.md)
có exact receive/replay commands và expected results; M3 independent replay
phương pháp thứ ba còn pending. Không relabel source/receipts lịch sử.
