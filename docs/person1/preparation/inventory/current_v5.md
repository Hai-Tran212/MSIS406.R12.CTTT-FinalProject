# Inventory — H02 v5 đã giao M2

Ngày ghi nhận: 18/11/2026. Phần data/runtime của M1-05/T07 đã có snapshot
dùng được. Đây chưa phải freeze toàn experiment: source/output của comparison
v5 và expected metrics còn chờ H03 từ M2.

## 1. Source và config

| Thành phần | Identity |
|---|---|
| Execution source base | `6c77ea1b70cf3d20fc4fd5e99369a4330820bc57` |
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

Người dùng xác nhận đã gửi ZIP cho M2. Chưa có H03 v5 trả về trong lần cập nhật
này; không suy việc đã gửi thành consumer acknowledgement hoặc model completion.
Giữ [inventory v3](current_v3.md) làm lịch sử. H04 hiện tại nằm ở
[reproduction draft](../reproduction/h04_draft.md).
