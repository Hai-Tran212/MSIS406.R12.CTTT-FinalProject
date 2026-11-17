# Repo và review dùng chung

## Cấu hình trên GitHub — M1 làm, M3 xác minh

Status: **chưa cấu hình remote**. Khung repo local không tự bật branch protection hoặc gán reviewer.

- [ ] Chốt URL repo và username/role M1/M2/M3 trong `milestones.yaml`.
- [ ] Mời cả ba, mỗi người tự clone và gửi một PR setup record.
- [ ] Chọn `main` làm default branch; bảo vệ khỏi direct push/force push/delete theo khả năng của gói GitHub đang dùng.
- [ ] Yêu cầu ít nhất một approval, resolve conversations và required checks đã thực sự chạy thành công.
- [ ] Thay username mẫu trong `.github/CODEOWNERS.example`, review ownership rồi đổi thành `.github/CODEOWNERS`.
- [ ] Bật secret scanning theo khả năng repo/gói; kiểm tra `.env`, credential và dataset được ignore.
- [ ] Khi module được triển khai, bổ sung formatting/lint/fixture tests cho module và downstream contract tests khi shared schema/config đổi.

CI `Repository basics / scaffold` chạy `verify.ps1 -Scope repo` và regression checks cho host tooling. Markdown local bị ignore không ảnh hưởng kết quả; tài liệu shared mới chưa stage vẫn được kiểm tra. Job không cài Python/Spark và không xác nhận runtime hoặc cloud ready.

CI `Shared runtime / local-spark` gọi `verify.ps1 -Scope all -Build`: build container, quality, Spark smoke và toàn bộ Python tests hiện có. Paths bao phủ mọi `src/**`, `tests/**`, `scripts/**`, `configs/**`, contracts, requirements và harness, bao gồm các module M2/M3 khi được thêm. Matrix Windows pip/uv tiếp tục kiểm tra ingestion/contract thuần Python. Việc cập nhật workflow không tự chứng minh job remote đã pass. Cloud smoke chỉ chạy có chủ đích/schedule, không trên mọi PR.

Khi cấu hình branch protection, chỉ đặt required check cho workflow luôn chạy trên các PR cần merge, như `Repository basics / scaffold`. `Shared runtime` hiện dùng path filter nên không đặt required cho mọi PR: PR chỉ sửa docs có thể không chạy workflow này và bị chờ check. Đây là hành vi [GitHub mô tả cho skipped workflows](https://docs.github.com/en/actions/how-tos/manage-workflow-runs/skip-workflow-runs). Các check nghiệp vụ bắt buộc sẽ được cấu hình khi module được triển khai.

## Quy trình review

| Thay đổi | Người review |
|---|---|
| Module nội bộ hoặc docs | Một thành viên khác và checks phù hợp |
| Contract tương thích ngược | Consumer bị ảnh hưởng và contract tests |
| Breaking contract, sensitive IAM, destructive data operation hoặc demo/submission release switch | Cả hai thành viên còn lại, version/rollback evidence |

Không bắt M1 review mọi PR. Dùng nhánh `m<number>/<issue>-<short-name>`, stage từng file cụ thể, đọc `git diff --cached`, cập nhật từ `origin/main` và chạy checks phù hợp trước push. Mọi sửa lỗi stage vẫn do owner chịu trách nhiệm.
