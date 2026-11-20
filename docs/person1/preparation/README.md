# M1 — inventory, reproduction và report

Cập nhật 20/11/2026: M2 đã hoàn thành producer ba phương pháp; M1 đã nhận và
read-back outputs/analysis của History + Popularity PASS. ACK baseline M2 có
nội dung accepted, nhận từ attachment mang tên draft; scope/delivery được
ghi rõ trong follow-up mới. M3 baseline rerun đã PASS; replay/ACK phương pháp
thêm còn pending. Folder phục vụ M1-05/M1-06/M1-07/M1-08.

| Category | Task trong new plan | Nội dung | File |
|---|---|---|---|
| Inventory — hiện tại | M1-05, T07 | Source/config/data/runtime và ZIP đã giao của v5 | [Snapshot v5](inventory/current_v5.md) |
| Reproduction | M1-06/07, T07/T10 | Exact source/data, direct CLIs, counts/metrics/tolerance và M3 rerun references | [H04](reproduction/h04_draft.md) |
| H04 mở rộng — hiện tại | M1-06/07, T07/T10 | Source 959b812, hai overlays, ba CLIs và expected results cho M3 | [History H04](reproduction/h04_history_popularity_20261120.md) |
| Acknowledgement | M1-02/03/07, T07/T10 | M1 xác nhận input/cohort development v5 và review receipts H04 | [M1 acceptance](reproduction/h04_m1_acknowledgement_20261119.md) |
| Report — nội dung M1 sẵn ghép | M1-08, F06/H05 | Bản tiếng Anh hoàn chỉnh về data/environment, architecture và 5V | [Data/environment](report/data_environment_en.md) |
| Report — phụ lục và hướng dẫn M3 | M1-08, F06/H05 | Counts, eligibility, runtime, provenance và các điểm cần chỉnh trong draft M3 | [V5 appendix](report/cohort_v5_en.md) |
| Lịch sử v3 | Tham chiếu | Giữ snapshot/phụ lục cũ, không dùng counts v3 cho v5 | [Inventory v3](inventory/current_v3.md), [V3 appendix](report/cohort_v3_en.md) |

Đọc theo thứ tự inventory → reproduction → report. M1 đã read-back H03
model/predictions/metrics. M3 giao receipts của run
`m3-h03-v5-rerun-20261119-02`, attempt `01`, comparison PASS và differences
rỗng. Không sửa acceptance flags trong receipts đã hoàn thành.

## Phần còn lại

- M3 ghi nhận ACK baseline M2 đã cung cấp; M1 không tự xác nhận delivery của
  ACK đó thay người dùng. M1 data ACK đã được M3 ghi trong Git.
- M3 replay riêng History + Popularity từ source 959b812 và trả
  commands/manifest/read-back/comparator/logs/ACK. Không rerun ALS/preparation.
- Nội dung report data/environment của M1 đã sẵn để ghép, đối chiếu draft M3
  và evidence v5 ngày 19/11/2026. M3 tiếp tục ghép/duyệt report chung; phần kết
  quả ba phương pháp của M2 đã có để ghép draft. Bổ sung M3 replay evidence
  khi thực hiện xong; không coi baseline H04 hoặc M2 same-run control là F05 mới.

Evidence hiện tại: [expanded H02](../evidence/h02-expanded-cohort-20261118.json).
[H03 baseline](../../ml/h03_v5_baseline_20261119.md) và
[M1 H04 review](../evidence/h04-v5-review-20261119.json) bổ sung comparison/rerun.
[Follow-up 20/11](../evidence/h03-h04-history-review-20261120.json) ghi producer
mới, M1 receive/read-back và ACK baseline; không sửa snapshot 19/11.
Kết quả/policy: [v4/v5 execution record](../ingestion/h02_v4_results.md).
Các receipts và ZIP đã gửi giữ nguyên; commit tài liệu không đổi identity run cũ.
