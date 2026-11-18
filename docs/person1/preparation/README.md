# M1 — inventory, reproduction và report

Cập nhật 18/11/2026: v5 là input đã được M1 đóng gói và người dùng xác nhận
đã gửi M2. Folder này phục vụ M1-05/M1-06/M1-08 trong new plan. Chưa có H03
của v5 để điền metrics/tolerance; không cần chạy lại data để cập nhật tài liệu.

| Category | Task trong new plan | Nội dung | File |
|---|---|---|---|
| Inventory — hiện tại | M1-05, T07 | Source/config/data/runtime và ZIP đã giao của v5 | [Snapshot v5](inventory/current_v5.md) |
| Reproduction | M1-06, T07/T10 | Bindings v5, direct CLIs và expected counts; metrics/tolerance chờ H03 | [H04 draft](reproduction/h04_draft.md) |
| Report — mô tả chung | M1-08, F06 | Bản tiếng Anh về data/environment | [Data/environment](report/data_environment_en.md) |
| Report — số liệu hiện tại | M1-08, F06 | Counts, coverage, resource tradeoff và limitations của v5 | [V5 appendix](report/cohort_v5_en.md) |
| Lịch sử v3 | Tham chiếu | Giữ snapshot/phụ lục cũ, không dùng counts v3 cho v5 | [Inventory v3](inventory/current_v3.md), [V3 appendix](report/cohort_v3_en.md) |

Đọc theo thứ tự inventory → reproduction → report. Snapshot data/runtime
phía M1 đã ghi nhận; freeze toàn experiment còn cần identities của comparison.
H04 còn thiếu H03/metric tolerance. Independent rerun/F05 chưa thực hiện cho v5.

## Phần cập nhật tiếp theo khi M2 giao H03

- Thêm preparation/comparison manifests, metrics, predictions/mappings và logs.
- Bổ sung expected metrics/tolerance cùng timing scope do M2 cung cấp.
- Giao source/data/commands đầy đủ cho M3 chạy với namespace mới.
- Ghép phần report chung với phụ lục v5 và đúng model run; giữ v3 làm lịch sử.

Evidence hiện tại: [expanded H02](../evidence/h02-expanded-cohort-20261118.json).
Kết quả/policy: [v4/v5 execution record](../ingestion/h02_v4_results.md).
Các receipts và ZIP đã gửi giữ nguyên; commit tài liệu không đổi identity run cũ.
