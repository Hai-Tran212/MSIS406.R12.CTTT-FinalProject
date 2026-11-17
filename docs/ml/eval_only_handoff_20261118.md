# M2 → M1/M3: eval-only generation delivery, 18/11/2026

Branch bàn giao: **`m2/m02-evaluation-contract`**. Dùng commit delivery sau
kiểm tra; source thay đổi qua Git, không cần gửi lại ZIP chứa toàn bộ source.
Main/M3 đã được tích hợp trong merge `c3fa928`; các artifacts H02 v3/ZIP cũ
giữ nguyên source identity và checksum lịch sử.

## Gửi M1

M1 ơi, M2 đã bổ sung mode comparison-only qua `configs/als_eval_only.yaml`.
Train và model validation vẫn giữ toàn bộ train users/items/interactions;
cả ALS và popularity generate cho toàn bộ frozen evaluation users. Default
`configs/als.yaml` giữ all-train generation để tương thích workflow cũ.

Commands và contract ở [eval-only generation](eval_only_generation.md).
Preflight chọn `--als-config configs/als_eval_only.yaml`, giữ cap 100.000 train
interactions và 1.000.000 `evaluation_users × candidate_items` pairs. Đọc
`ready_for_current_als`, `generation_scope`, `generation_users` và `scoring_pairs`;
flag serving/full local pipeline không phải gate của direct comparison này.
Code không tự chọn một subset evaluation users hoặc cắt catalog cho vừa cap.

Trước scan v4, nhờ M1 cùng M2/M3 thống nhất hash policy/window/version, target
population/coverage, event bound, ngân sách và cách xử lý khi vượt budget.
Target khoảng 100 eligible users là đề xuất planning, không phải ngưỡng thống
kê đã được phê duyệt. Cohort lớn hơn có thể làm catalog tăng và vẫn vượt cap.

Khi đã có policy, tạo cohort/Silver mới giữ complete history, namespace/attempt
mới và giao data/config/manifests/checksums/profile/đường dẫn dùng được. Không
đổi v1/v2/v3 hoặc raw files. M2 sẽ kiểm lại EDA/readiness/preparation trên input
mới rồi chạy comparison chính thức sau review; code readiness không tự đóng
nghiệm thu quality hoặc H03/F05.

## Gửi M3

M3 ơi, mode mới dùng cùng scorer, parameters, labels, K và toàn bộ catalog.
Receipt comparison có `generation_scope=evaluation_users`; `train_users` vẫn
là toàn bộ train population, còn `requested_users`, prediction rows và metric
`generated_users` là evaluation generation population. Per-user metric tables
giữ toàn bộ frozen evaluation users.

Coverage hiện đã tính trên evaluation users trong evaluator M2; mode mới giữ
nguyên định nghĩa này. Với cùng fitted model/input, MAP/Recall/coverage phải
giữ nguyên; chỉ workload và generation diagnostics thay đổi.

Nhờ M3 điều chỉnh reviewer/report cho input mới khi nhận H03: một số limitation
hiện hard-code "11 users / 15 pairs" và "eval-only chưa implement" chỉ đúng cho
snapshot v3 cũ. Giữ `official_comparison=false`/acceptance pending cho đến khi
có review tương ứng; không dùng file gốc cũ để giả danh một run mới.

Follow-up đã nêu từ audit: scope comparator không nên bắt hai model có cùng
missing count khi frozen denominator giống nhau; missing counts phải báo theo
từng model và góp zero đúng protocol. Với run hoàn chỉnh hiện tại cả hai bằng
zero, vấn đề đó chưa ảnh hưởng số v3. Nhờ gửi exact review source để đối chiếu
hash, cùng original comparison manifest, metrics JSON, bốn prediction/per-user
Parquet tables và logs của run provisional. Hai ZIP input cũ không thay cho
những comparison outputs mới này.

H03/H04 chính thức và independent rerun vẫn chờ cohort mới được thống nhất.
M1/M2 cung cấp source/config/input/commands/expected counts/tolerance; M3 thực
hiện rerun độc lập và ghi acknowledgement riêng.

## Trạng thái bằng chứng

Các kiểm tra code dùng fixtures nhỏ để kiểm correctness, không dùng làm kết quả
model chính của project. Preflight trên H02 v3 chỉ kiểm input/workload, không
fit model thật, không tăng evaluation population và không đọc real final test.
Full suite **365 passed**, focused **38 passed**, host tooling **25 assertions**,
quality và Spark smoke đều PASS. Preflight H02 v3 giữ 410 train users/2.380
items, generation đủ 11 eval users: **26.180 pairs**, technical ready=true;
không đóng nghiệm thu chất lượng trên 11 users. [Evidence](evidence/eval_only_validation_20261118.json)
kèm source/config hashes và timings, [commands](eval_only_generation.md) để M1 dùng.
Các file local/plan riêng, gói nhận và dataset không thuộc commit source này.
