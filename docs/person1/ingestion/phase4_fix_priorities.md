# Phase 4 local — các phần cần sửa và thứ tự ưu tiên

Ngày rà soát: **16/11/2026**. Scope: pipeline sample local bằng module thật.
Chưa cần cloud, upload toàn CSV hoặc đủ 1M events để mở khóa baseline nhỏ.
Tài liệu này là checklist khắc phục, không xác nhận các việc dưới đây đã chạy.

## 1. Căn cứ và trạng thái hiện tại

Nguồn: phản hồi `M2 to M1.md`, [readiness JSON nguyên bản của M2](../evidence/m2-readiness-phase2-real-01.json), cùng code trên
`origin/main=53c84dc`, nhánh M2 `6edb4b6`, nhánh M3 analytics `8c46f14` và
checkpoint M1 `37a08ae`. Đây là versions lúc rà soát, cần ghi SHA mới khi tích hợp.

Readiness kiểm tra snapshot `phase2-real/01`, manifest SHA-256
`066db106a0d3045a588ffa7959f8743b14d250587064a43997e56d8679b7dd9a`.
Đó là **inspection report**, không phải training receipt:

| Chỉ số / gate | Kết quả |
|---|---:|
| Raw / Silver / duplicates / quarantine | 20.000 / 19.996 / 4 / 0 |
| Coverage | Chỉ 01/10 và 01/11/2019 |
| Train users / items / interactions | 2.867 / 4.148 / 7.026 |
| Holdout purchase users / cold users | 79 / 79 |
| Eligible evaluation users | **0 — không đạt** |
| Scoring pairs | **11.892.316**, vượt cap 1.000.000 |
| Train-interaction cap | 7.026 <= 100.000 — đạt |
| Serving scope hiện tại | All-train users vượt cap **20** |
| Model trained / final-test data read | false / false |

Sample/handoff M1 ngày 13/11 cũng được dựng từ prefix hai ngày. Các checks
schema/checksum, repeatability và orchestration đã đạt vẫn có giá trị; chúng
không chứng minh input đã đủ điều kiện train/evaluate. Không chỉ merge code
M2 rồi coi blocker dữ liệu đã được giải quyết.

## 2. Thứ tự ưu tiên

| Thứ tự | Mức | Phần cần sửa / hoàn thiện | Owner | Điều kiện đạt |
|---|---|---|---|---|
| 1 | P0 | Chốt đúng development protocol, readiness executable/config và resource guards thực dùng | M2 cung cấp; M1 đối chiếu | M1 có thể chạy lại readiness trên exact Silver manifest; source/config identities rõ ràng |
| 2 | P0 | Bổ sung cách tạo development cohort từ nguồn local, thay cách lấy prefix cho input ML | M1 | Chọn users bằng stable hash, giữ mọi event của selected users trong declared development window; có selection manifest và coverage |
| 3 | P0 | Kiểm tra eligibility và workload trước fit; giảm workload cohort hoặc dùng scorer đã được M2 sửa | M2 + M1 | `evaluation_users > 0`, train/scoring guards đúng implementation đều đạt; không chỉ nâng limits |
| 4 | P0 | Tách evaluation/generation/served populations và chốt contract export/serving | M2 + M3 | Không ép toàn bộ train users vào cap 20; K, effective K, model version và fallback nhất quán |
| 5 | P1 | Hoàn thiện analytics CLI/manifest/validator và immutable retry | M3 | Runner gọi được stage thật; analytics attempt độc lập Silver; failed/old attempt không bị overwrite |
| 6 | P1 | Cung cấp serving local/emulator entry point, client/config và validator | M3 | Đọc export ML thật; load/read-back/unknown fallback/partial failure và load-only retry đạt |
| 7 | P1 | Tích hợp versions/config thật, thay marker consumers và chạy pipeline sample | M1 + stage owners | Các stage bắt buộc cùng đạt; summary trỏ exact accepted manifests; owner counts tách riêng |
| 8 | P2 | Tái lập, đóng gói và hoàn thiện evidence/runbook | M1 cùng owners kiểm tra outputs | Reproduce từ code/config/input đã chốt; artifacts/checksums và limitations rõ; không gọi marker run là end-to-end |

Đây là thứ tự trên đường tích hợp. Trong lúc M1 chuẩn bị cohort, M2 tiếp tục
scorer/population split và M3 hoàn thiện analytics/serving trên fixtures; không
chờ tuần tự để bắt đầu các phần độc lập.

## 3. Cách sửa input thuộc M1

1. Dùng development window hiện M2 khai báo: **[2019-10-01, 2019-11-15) UTC**;
   train **[2019-10-01, 2019-11-01)**, holdout **[2019-11-01, 2019-11-15)**.
   Chốt exact protocol/config bytes với M2 trước run; không mở final-test data.
2. Lọc development window, chọn user theo hash/buckets cố định, giữ toàn bộ
   events trong window của selected users. Không chọn user theo purchase labels
   tương lai, không lấy prefix rồi gọi là complete history, không cắt rows để ép
   một số event tròn. Tăng/giảm tỷ lệ theo workload cần version và policy rõ.
3. Muốn cam kết complete history từ nguồn phải đọc qua phần nguồn local liên
   quan đến window đó; sample output nhỏ không đồng nghĩa chỉ đọc vài dòng đầu.
   Đây là công việc cần làm, chưa thực hiện trong checklist này. Không cần đưa
   nguồn đầy đủ lên cloud hoặc chạy full-source ML.
4. Giữ raw source, dùng lại CSV parser/Silver rules hiện có; ghi source scope,
   selection policy/seed/hash/buckets, versions và checksum scope đúng thực tế.
5. Xuất Silver Parquet + completed manifest mới, reconciliation, coverage và
   source/config/code identities; chạy readiness trước khi yêu cầu fit.

`build_samples.py` hiện có prefix ETL và user sampling trên **Silver snapshot
đã có**. Chọn users trên snapshot hai ngày không khôi phục được history thiếu.
Sampling cho cohort mới cần đường đọc development nguồn đầy đủ tương ứng.

## 4. Gates trước khi gọi pipeline đã hoàn thành

- Data/schema/reconciliation và provenance của cohort mới đạt.
- M2 readiness xác nhận eligibility và workload của đúng cohort; sau đó fit/
  evaluate/export trên development data bằng cùng protocol đã chốt.
- Serving dùng declared served subset; evaluation population không bị thu nhỏ
  để vừa serving cap. Không thay K/weights/candidates/windows để che lỗi input.
- Analytics và ML đọc cùng accepted Silver độc lập; serving đọc accepted ML.
- ML retry giữ analytics hợp lệ; serving retry giữ ML hợp lệ; attempt mới không
  ghi đè outputs cũ. Owner validators phải pass trước accepted manifests.
- Read-back/fallback/partial-failure local có output và counts thật; không thay
  bằng kết quả MemoryStore/marker unit tests để xác nhận integration.

Input kỹ thuật cần từ các owners được tách riêng để bàn giao:
[M2 → M1](inputs_from_m2.md) và [M3 → M1](inputs_from_m3.md).
Các artifact model/export chỉ sinh sau khi input hợp lệ; không bắt M2 cung cấp
model đã train như điều kiện để M1 bắt đầu tạo cohort.
