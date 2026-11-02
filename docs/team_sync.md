# Những phần cả team phải đồng bộ

Nguồn đối chiếu: `00_TEAM_FOUNDATION_AND_PLAN_GUIDE.md` mục 2–8, `TEAM_COOPERATION_PLAN.md` mục 4–5 và 8–9, `End_to_End_Project_Plan.md` mục 9 trong bộ plan gốc. Tài liệu này triển khai checklist cho repo, không thay đổi scope/deadline của plan.

**Runtime local và Cloud CLI đã setup/kiểm tra trên máy hiện tại.** Xem [hướng dẫn team](team_setup.md) và [kết quả thực tế](person1/setup/local_setup_result.md). M2/M3 vẫn cần tái lập/review; cloud resources, IAM và Dataproc thật chưa xác minh.

Phần setup đang dùng gồm một image từ `docker/Dockerfile`, bốn cách chạy trong `compose.yaml`, một dependency lock chung và các script trong `scripts/`. `setup.md` chỉ điều hướng; mọi bước cài/check version nằm trong [team setup](team_setup.md). Contract/fixture/cloud templates chuẩn bị cho các gate tiếp theo, chưa được thực thi bởi script setup. Xem [structure hiện tại](project_structure.md).

| Nội dung | Ai chuẩn bị / ai xác minh | Nơi ghi chung | Gate theo plan |
|---|---|---|---|
| Repo, nhánh `main`, review, CODEOWNERS và CI | M1 cấu hình, M3 kiểm tra; cả ba thử PR | [Repository setup](repository_setup.md) | W1 Tue |
| Ngày bắt đầu, deadline thực, availability và budget | M1 + M3 điều phối; cả ba xác nhận | [Milestones](milestones.yaml) | W1 Mon |
| Python/Java/Spark, image Dataproc và dependency lock | M1 chuẩn bị, M2 kiểm tra compatibility; M3 review load route | [Environment lock](environment.lock.md) | W1 Tue |
| Container chung và setup trên máy riêng | M1 cung cấp, M2 tái lập sạch; cả ba chạy sanity/fixture phù hợp | `setup_verification/member_<n>.md` | W1 Wed |
| Project/region/bucket/dataset/database, tên biến và config | M1 + M3 chốt; cả ba dùng cùng giá trị đã duyệt | [Project config](../configs/project.yaml) | W1 Mon–Wed |
| Tài khoản riêng, IAM theo role, budget alert và Billing export | M1 + M3; mỗi người kiểm tra đúng quyền của mình | [Access matrix](access_matrix.md) | W1 Wed |
| CLI, manifest, schema/ngữ nghĩa, fixture/expected result/validator | Producer + consumer của từng ranh giới | [Contracts](../contracts/README.md) | Tối thiểu W1 Tue; hoàn thiện W1 Thu |
| Cloud smoke, package/config distribution và real Silver sample | M1 vận hành, M2 backup; M3 xác minh | Manifest/evidence và hồ sơ setup | W1 Fri |

## Trình tự sử dụng

1. Cả ba chốt tên thành viên/reviewer, lịch và khả năng tham gia; điền các giá trị còn thiếu trong config và milestones.
2. M1 quản lý baseline runtime/image/dependency đã có; M2 tái lập qua `scripts/setup_team.ps1` từ clone sạch và M3 review phần cloud/load route. Cả ba ghi kết quả vào hồ sơ máy riêng; không tạo ba runtime khác nhau.
3. Producer/consumer chốt contract v1 tối thiểu và fixture ngay W1 Tue. M2/M3 không phải đợi dữ liệu thật từ M1 để phát triển.
4. Mỗi người kiểm tra local theo role, ghi evidence và gửi PR xác nhận. Thiếu quyền cloud chỉ chặn bước cloud, không chặn công việc local đã đủ điều kiện.
5. M1/M3 hoàn tất quyền và chi phí; M1 chạy cloud smoke/real Silver sample theo gate W1 Fri. Chỉ đánh dấu foundation ready khi đủ evidence của plan.

Không tự nâng phiên bản sau freeze. Thay đổi cần issue, đánh giá ảnh hưởng, kiểm tra lại và [decision log](decision_log.md). Thay đổi contract tương thích cần consumer bị ảnh hưởng review; breaking change cần version mới và cả hai thành viên còn lại review theo cooperation plan.

## Các thông tin đang chờ team điền

- [ ] URL repo và GitHub username M1/M2/M3.
- [ ] Ngày bắt đầu, lịch chính thức, availability từng tuần và budget.
- [ ] Team tái lập/review baseline runtime đã có; xác minh Dataproc image và chốt BigQuery load route.
- [ ] Giá trị cloud chung, IAM và evidence budget/Billing export.
- [ ] Contract v1 được chấp nhận, fixture/validator của từng owner và ba setup records.

Checklist này không tự cài công cụ, cấp quyền hay khẳng định các mục trên đã hoàn thành.
