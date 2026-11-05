# Phase 2 — kết quả local

Ngày 04/11/2026 (Asia/Saigon). **Đạt phạm vi local** theo yêu cầu người dùng;
cloud smoke/GCS upload thật và cleanup Dataproc được hoãn. Contract `1.0.0`
vẫn chờ M2/M3 review; chưa xác nhận end-to-end với consumers.

| Đã thực hiện | Kết quả |
|---|---|
| Immutable uploader | New upload, same-checksum skip, collision, missing/empty và race được test bằng mock; precondition chống overwrite |
| Spark Bronze → Silver | CSV-aware exact header/width, quarantine có source/diagnostics/tokens/typed snapshot, validation, valid-only dedup, UTC partition và deterministic sessions |
| Synthetic fixture trên Parquet | **40 raw = 18 Silver + 2 duplicates + 20 quarantine**, đối chiếu toàn bộ values với expected Phase 1 |
| Mẫu thật October–November | **20.000 raw = 19.996 Silver + 4 duplicates + 0 quarantine**, schema/counts/checksums/read-back đạt |
| ML stable user hash | **1.828 events / 509 users**; giữ mọi in-window event của selected users trong Silver snapshot 19.996 events |
| Package/config rehearsal local | Một source zip; driver chạy ngoài checkout với `PYTHONPATH` rỗng; worker import nội bộ, distributed config qua `--files`, 10-row Parquet round trip đạt |
| Kiểm tra | Docker: **76 tests passed**; Windows `.venv`: **67 tests passed**; Black, Flake8 và pip check đạt |

Pipeline dùng `persist` cho classified/Silver tái sử dụng rồi `unpersist`;
không đưa toàn dữ liệu lên driver. Parser CSV streaming có một input task/file
để giữ multiline records. Chưa đo shuffle/spill hoặc thêm sharding; pilot
~1M và full-source thuộc phase sau.

## Output trên máy

Tất cả đường dẫn dưới đây tính từ gốc `bigdata_project/`:

| Output | Nơi lưu |
|---|---|
| ETL raw CSV sample + selection manifest | `data/samples/run_id=phase2-real/stage=etl_sample/attempt_id=01/` — `source-00.csv`, `source-01.csv`, `manifest.json` |
| Silver thật, quarantine và manifest | `artifacts/run_id=phase2-real/stage=bronze_to_silver/attempt_id=01/` — `silver/event_date=.../`, `quarantine/`, `manifest.json` |
| ML history sample + manifest | `data/samples/run_id=phase2-real/stage=ml_sample/attempt_id=01/` — `events/event_date=.../`, `manifest.json` |
| Synthetic Silver/quarantine + manifest | `artifacts/run_id=phase2-fixture/stage=bronze_to_silver/attempt_id=01/` |
| Source zip, config, lock và package manifest | `artifacts/phase2-package/` — `project.zip`, ba YAML, `common.txt`, `cloud_smoke.py`, `package_manifest.json` |
| Local package smoke | `artifacts/run_id=phase2-package/stage=cloud_smoke/attempt_id=01/` — `events/`, `job_result.json` |
| Báo cáo pytest chi tiết | `artifacts/phase2-tests.xml` |
| Evidence gọn có thể version | [phase2-validation.json](../evidence/phase2-validation.json) |
| Lệnh tái lập/đọc sample | [Runbook Phase 2](runbook.md#phase-2--bronze-silver-và-samples-local) |

Dataset, Parquet, zip và artifacts thật được Git ignore. JSON evidence chỉ
giữ số liệu/schema/checksums/đường dẫn, không dump user records. `.personal/`
vẫn là local plan; đã cập nhật trạng thái local và phần cloud còn lại.

## Phạm vi dữ liệu và truy vết

ETL lấy 10.000 logical records đầu mỗi file, khoảng 2,68 MB output; chỉ quan
sát **2019-10-01 và 2019-11-01**, không đại diện đủ 61 ngày. Có
19.590 view, 220 purchase và 190 cart trước dedup. Không có lỗi trong mẫu
không chứng minh toàn bộ source sạch. Sample prefix không giữ đầy đủ user
history từ source gốc; ML chỉ cam kết giữ history trong snapshot được ghi
trong manifest. Chưa gọi sample này là pilot ~1M hoặc full-source run.

Hai raw sources giữ nguyên; bước trích prefix chỉ kiểm tra size/mtime,
không hash toàn 14,7 GB. Hai sample files và mọi Parquet data file được SHA-256
toàn bytes; Silver manifest nối tới ETL selection manifest và package checksum.
Chưa có Bronze GCS URI/generation/manifest upload thật.

Git HEAD lúc chạy: `3187ee815cd02923ee1eed0a44dc169fc3d25dc9`. Thay đổi Phase 2
chưa commit nên không được SHA này đại diện; checksum `project.zip` trong
manifest xác định source code đã chạy. Runtime thực tế: Python **3.11.14**,
Java **11.0.29**, Spark **3.5.3**. Dependency thêm duy nhất ở mức trực tiếp là
`google-cloud-storage==3.4.1`, cùng dependency gián tiếp có version/hash;
các version cũ giữ nguyên.

Phát hiện khi kiểm tra: Git checkout Windows đổi multiline CSV fixture từ
LF sang CRLF, làm field value/hash lệch expected. Đã khóa LF cho CSV fixtures
trong `.gitattributes` và đưa working copies về bytes LF đã chốt; expected
giữ nguyên. Tests xác minh session 29/30/31 phút, ties/shuffle, mixed source
sessions, invalid duplicates, null boundaries, NaN/infinities và UTC midnight.

## Phần còn lại

- GCS/Dataproc thật: project/region/bucket/IAM/budget, dependency installation
  trên nodes, tiny GCS job và cleanup/absence proof. Không tạo cloud resource.
- M2/M3 review contract, đọc sample và chạy consumer validators.
- Runner/retry orchestration, ~1M pilot, full-source hai tháng và clean clone
  reproduction theo các phase sau; chưa ghi nhận đã thực hiện.

AI hỗ trợ triển khai code/tests/runbook Phase 2. Các số liệu phía trên lấy
từ lần chạy local thật; synthetic fixture tiếp tục được giữ riêng với dữ liệu thật.
