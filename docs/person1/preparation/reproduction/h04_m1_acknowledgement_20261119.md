# M1 acknowledgement — H02 v5 / M3 H04

Ngày 19/11/2026. Xác nhận trong phạm vi data/cohort của M1 theo yêu cầu người dùng.

```text
owner: M1
status: accepted
scope: H02_v5_data_cohort_and_Silver_input
reviewed_run: m3-h03-v5-rerun-20261119-02
reviewed_attempt: 01
reviewed_source_sha: 9ed413c5f6fa2120b9a5f8fa0b9d6d2b790a746e
notes: H02 v5 Silver is the intended development comparison input; received H04 receipts match its identity and expected data counts.
```

Người dùng xác nhận đã gửi `M1_TO_M3_H04_20261119.md` cho M3 ngày 19/11/2026.
Đây là xác nhận đã gửi từ phía người dùng; chưa ghi nhận phản hồi của M3 đối
với message này hoặc xác nhận phần ML thay M2. Bản message ngoài repo được
giữ riêng; nội dung xác nhận data chính thức của M1 được lưu tại tài liệu này.

M1 xác nhận **H02 v5 là cohort chính thức cho development comparison** trong
phạm vi dữ liệu: 60.983 raw events = 60.925 Silver + 58 duplicates + 0 quarantine.
Silver manifest SHA-256:
`db824408546b3c4b8d9cf2bc45b7ef17c0eaa524292c0876e32e4e39f91ad4a1`.

Train/holdout có 38.140/22.785 events, 2.697 train users, 21.331 interactions,
11.188 candidates, 78 evaluation users, 100 eligible labels, 872.664 scoring pairs.
M1 đã kiểm H03 payload/model/metrics trực tiếp; với lượt rerun của M3, M1 đối
chiếu 6 lệnh và 6 receipts, input/source/manifest identities cùng
counts/metrics khớp H03. Comparator ghi PASS, differences rỗng. Gói M3 chỉ có
receipts; M1 không claim đã đọc lại model/Parquet của chính lượt M3 hoặc fit lại.

Development window `[2019-10-01,2019-11-15)` UTC. Giữ policy v4/v5 và toàn bộ
retained-user history. Khoảng 100 users là planning target; 78 users không
chứng minh statistical adequacy/representativeness. Holdout aggregates đã
ảnh hưởng sizing và được xem khi EDA; không gọi đây là untouched final test.

M2 còn xác nhận phần ML/tolerance/ranking theo handoff M3; M1 không xác nhận
thay M2 hoặc tự sửa protocol/config/immutable receipt acceptance flags.
Phương pháp bổ sung sau baseline cần outputs và rerun riêng.

Lỗi tài liệu không chặn xác nhận data: SHA-256 trong Markdown acknowledgement
M3 thiếu ký tự `c`; dùng checksum đúng 64 ký tự trong sidecar H03:
`f69c6fa3cb5c3feadc10bc884ac1e70d8cfb7d2e66ccf5f528aff1a635e48745`.
Nhờ M3 sửa Markdown và ghi acknowledgement này, giữ nguyên receipts đã hoàn thành.

[H04 commands và expected results](h04_draft.md) ·
[Review evidence](../../evidence/h04-v5-review-20261119.json).
