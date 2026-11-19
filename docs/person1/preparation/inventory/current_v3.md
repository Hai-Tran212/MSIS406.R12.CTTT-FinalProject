# Inventory — snapshot H02 v3

Mục đích: chuẩn bị M1-05/T07 bằng các identities đã có. Đây là snapshot
ngày 17/11/2026, **chưa phải freeze input cho comparison chính thức**.
Thay đổi hiện tại của M1 chỉ là tài liệu; ML/config/runtime giữ nguyên.

## 1. Source và runtime

| Thành phần | Identity / giá trị |
|---|---|
| Integration baseline | `eeb9e52fda2f54159ddbbb61318c3c6cb597f908` |
| Source M2 dùng tạo H01 | `22a17ff81c27b2e9835fb1224aea52a7058fcdd0` |
| Source archive M2 trong H02 | `project-source.zip`; SHA-256 `c5f9c2e3a5f3c527f7c18834c6c4781537231491b71becbb4bd6cac4b81e8318` |
| Runtime pin | Python 3.11.14 / Java 11.0.29 / Spark 3.5.3 |
| Compose settings | `local[2]`, driver-memory setting `1g`, shuffle partitions `4` |
| Docker capacity trong evidence M1 | 8 CPUs / 8.218.955.776 bytes RAM; không phải peak usage |

Hai source identities khác nhau được giữ đúng vai trò. ML/common code,
ML configs, Compose và toolchain lock của baseline tích hợp khớp bản Git
H01; không dùng SHA cũ thay cho source thực chạy ở lượt sau.

## 2. Config/runtime files hiện tại

Các paths dưới đây tương đối với repository root. SHA-256 là bytes của
checkout M1 lúc ghi snapshot, không phải hash sau chuẩn hóa nội dung.

| File | Bytes | SHA-256 |
|---|---:|---|
| `configs/evaluation_protocol.yaml` | 2190 | `411b42bd4ad695f7ac47049eafefae63ceb62b95f9fb7930f7833fae896ec5a0` |
| `configs/als.yaml` | 994 | `2ea04c1fb8aa01b22eb97b10d9b51dd0cedd704300eb7b0e5907549f783101dc` |
| `configs/popularity.yaml` | 330 | `805a1b5c3d45a2e2d025d8fd951629b610b8315c4267d14ff212b8e32c7843a5` |
| `configs/project.yaml` | 915 | `1fb4cc21f2c8af25292e1200f401d7f9e66dea701f166377428a567c41ee71db` |
| `configs/data_contract.yaml` | 6563 | `2a5e02c5b1d9485b6a56b48f0baeccf2b24bd0d57ff8a42d483172a54d31bd86` |
| `configs/toolchain.lock.json` | 509 | `96c477d3b482953c0c65991d025119fda175fc2fb070cf8bf95d013410139d9a` |
| `compose.yaml` | 849 | `3a6f86887b14c5c94211b51994ebca8edab1a320ffcc2ed3535a3d793d160c1a` |
| `docker/Dockerfile` | 1594 | `74d0a839cd2be11d6c97329bc2515eda220dcdf8fb5305f2012d7d2538b07e7b` |

Toolchain lock trong archive H01 là bản CRLF 524 bytes; bản Git checkout
là LF 509 bytes. Nội dung chuẩn hóa giống nhau, byte identity khác nhau;
không sửa checksum trong receipt để gộp hai bản.

Sampling/lineage dùng các snapshots `configs/cohort_h02_v1.yaml`,
`configs/cohort_h02_v2.yaml` và `configs/cohort_h02_v3.yaml`; identities và
policy thực của từng run được giữ trong evidence H02 bên dưới.

## 3. Data và gói chuyển M2

| Thành phần | Reference |
|---|---|
| H02 ZIP cuối | `artifacts/handoffs/m1-h02-cohort-20261117/attempt-03/h02-m1-to-m2-20261117.zip` |
| ZIP bytes / SHA-256 | 2.904.963 / `17c24b2632cf5383929077e37f4721e1b1a997effea6d8190a841ea3bac6f552` |
| Silver manifest | `artifacts/cohort-h02-v3-20261117/runs/run_id=cohort-h02-v3-20261117/stage=bronze_to_silver/attempt_id=01/manifest.json` |
| Manifest bytes / SHA-256 | 62.756 / `2b031731e13e1c4ed21c9b6855ced9bdede90084674d873c83d3aba9552ac0a6` |
| Silver directory | `output_uri` trong manifest, thêm `/silver` |
| Detailed evidence | [h02-cohort-validation.json](../../evidence/h02-cohort-validation.json) |
| Counts/limitations | [Phụ lục v3](../report/cohort_v3_en.md) |

Nguồn local là `data/raw/2019-Oct.csv` (5.668.612.855 bytes) và
`data/raw/2019-Nov.csv` (9.006.762.395 bytes). Source identity trong evidence
là metadata size/mtime; không có checksum toàn hai CSV. Hash của selected
CSV/Silver không phải hash toàn nguồn. Không quét/hash lại nguồn cho snapshot này.

## 4. Review M2 đã nhận

Gói `m2-h02-review-20261117.zip` có SHA-256
`7c0250bb3c94455a6cff352fd28eee82cc4fcf0d7b6dbebe54680340a5a48cf1`.
Nó đang ở Downloads của M1, chưa được copy/integrate vào repository.
`receiver/` chứa dữ liệu/preparation; `provenance/` chứa source/logs.

Theo artifacts M2 gửi, preparation có manifest SHA-256
`354e8cb7f0101cfa074d3e3c694f72fc665bde5191328bc85084e2f7378ae875`
và năm bảng đã được M2 read-back. Đây là evidence M2 cung cấp, không phải
một lần chạy mới của M1. Chưa có model comparison hoặc eval-only implementation.

Khi tiếp tục M1-05, bổ sung identities của source/config/input/output thực
được chọn, runtime/timing thực và comparison references. Chưa chốt cohort
thì giữ trạng thái snapshot, không đổi protocol status hay receipts cũ.
