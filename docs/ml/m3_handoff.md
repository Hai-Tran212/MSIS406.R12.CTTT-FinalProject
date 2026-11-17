# M2 → M3 — fixture bundle để consumer review

Ngày đóng gói/kiểm chứng: **2026-11-12**, Asia/Bangkok. Producer/adapter owner:
M2; consumer: M3. Trạng thái: **sender verified; M3 receipt/acceptance pending**.
Đây là synthetic fixture, chưa phải real-data, Firestore hoặc cloud acceptance.

## File bàn giao

Archive local: `artifacts/handoffs/m2-m3-fixture-20261112/m2-m3-fixture.zip`.
Kích thước **163.271 bytes**, **51 files**. SHA-256:

```text
7eb3fbc246eab3864e0f0ba885588a926c2b4fcfa0627a92415db8af96f029ed
```

Code consumer đã commit tại
`4fe39957d2cd48f26429ef2a57cdc91f4940f44d`. Source snapshot thực tế cũng nằm
trong archive, nên người nhận có thể chạy ở thư mục riêng bằng runtime chung.
Producer run giữ base SHA `8bc006ba8f022ada250081ec794ce44d6f64f033` như receipt
gốc; không sửa thành SHA commit sau đó. Exact producer source ZIP có checksum
`f12b7170e5c4eb54b432c9c38d4ef30d6b1ddabd360b240eba2a6a83b31fc7ec`.

| Thành phần | Trong archive |
|---|---|
| Cả top-K và popularity manifest | Một `manifest.json` gốc của stage `serving_export`, giữ nguyên bytes và hai `outputs` |
| Personalized recommendations | Thư mục `top_k_serving/` chứa Parquet: 3 raw users |
| Global fallback | Thư mục `popularity_fallback/`: 1 row, cùng model version |
| Consumer code/config | `src/` và 3 files dưới `configs/`: integration wrapper, serving config, evaluation protocol |
| Inventory và instructions | `handoff.json`, `verify_handoff.py`, `README.txt` |
| Producer evidence | `provenance/producer-source.zip`, `provenance/producer-readback.json` |

Không kèm raw datasets, training tables, model factors, credentials hoặc toàn bộ
upstream artifacts. Các upstream references vẫn nằm trong manifest để audit;
consumer không cần mở chúng. Archive/output/source snapshots tiếp tục được Git
ignore, không được chuyển qua `git pull`.

## Hai outputs cùng một receipt

Lấy đường dẫn manifest từ `handoff.json.export_manifest.archive_path`.
SHA-256 của manifest producer không đổi sau đóng gói/giải nén:

```text
9091ad0d7064ae5f594ea2122d43ded7a9ef083048fd50fa5fd449797bdfa428
```

Receipt có `outputs.top_k_serving` và `outputs.popularity_fallback`. Đây là hai
outputs M3 yêu cầu, không phải hai lần train hoặc hai completed receipts mới.
Requested K=**10**, candidate count/effective K=**3**, served users=**3**;
không nhầm requested K với số sản phẩm thực tế của fixture nhỏ.

Model version:

```text
dev-e35928f49c0b3e5b4d14ca36e9b710d1c79c4471833725358dbbda6853bc6cd4
```

## Cách nhận và kiểm tra

1. Nhận riêng ZIP qua kênh team cho phép và đối chiếu SHA-256 ở trên.
2. Giải nén vào **thư mục mới, trống**; không ghi đè checkout đang làm việc.
3. Mở PowerShell tại thư mục đã giải nén. Dùng image runtime chung đã setup;
   chạy hai lệnh trong `README.txt`: inventory check, rồi consumer rehearsal.
4. Kiểm tra `receiver-readback.json`: PASS; served/known read-backs=3;
   unknown fallback=true; requested K=10, effective K=3; version và input
   manifest checksum đúng receipt. Giữ report và command đã dùng.
5. M3 gửi nhận xét/acknowledgement và report. Chỉ cập nhật consumer acceptance
   sau review thực tế; báo cáo tự chạy vẫn ghi `consumer_acceptance=pending`.

Docker chỉ mount thư mục nhận tại `/workspace`, giữ nguyên container URIs trong
receipt. `PYTHONPATH` dùng source snapshot trong bundle. Consumer dùng
`MemoryStore` tạm thời, không phải Firestore Emulator/server và không thay release.
Nếu chạy lại, dùng report filename mới. Hướng dẫn code và failure behavior ở
[consumer integration](serving_consumer.md).

## Evidence bên gửi

- Consumer suite trước commit: quality, Spark smoke và **294 tests pass**,
  gồm 15 integration cases; có 2 PySpark deprecation warnings cũ.
- Đã kiểm tra source/config của consumer trùng checksums trong producer report
  trước khi commit; manifest producer giữ nguyên bytes.
- Đã tạo ZIP, giải nén vào receiver độc lập và chạy container **chỉ mount
  receiver**. Completed comparison/training parent không có trong receiver.
- Inventory: **50 payload files** khớp hash/bytes; file thứ 51 là `handoff.json`
  chứa inventory. SHA-256 ZIP ở trên bao phủ cả file metadata này.
- Receiver consumer: **PASS**; đúng 3 known-user read-backs và unknown fallback,
  cùng version; K=10/effective K=3. `active_release_changed=false`,
  `final_test_data_read=false`.

Local logs/receipts dưới `artifacts/handoffs/m2-m3-fixture-20261112/`:
`bundle.json`, `receiver-inventory.log`, `receiver-consumer.log` và
`receiver/receiver-readback.json`. Đây là rehearsal bên gửi, không thay thế lần
M3 tự nhận/chạy hoặc human acceptance. ZIP chưa được upload/gửi cho M3.

Sau fixture acceptance, baseline thật cần M1 bàn giao completed Silver artifact
và development scope phù hợp ML; cloud/Firestore và release vẫn cần checks riêng.
