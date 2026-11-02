# Dependency chung và theo role

`common.in` khai báo package chung; `common.txt` khóa cả dependency gián tiếp và hash cho Linux x86_64/Python 3.11. Docker cài file lock này, không cài vào Python Windows.

Khi triển khai môi trường W1:

- Runtime/container chung đã có theo `docs/environment.lock.md`; mọi thành viên dùng cùng lock.
- M2 thêm phần ML; M3 thêm phần analytics/serving; mỗi role ghi cách cài riêng trong hướng dẫn của mình.
- Lock chuyên môn phải dùng constraints từ lock chung, không thay Python/PySpark/Java hoặc nâng package dùng chung một cách độc lập.
- Dependency cập nhật phải được kiểm tra trên module và contract bị ảnh hưởng. Không commit `.venv` hoặc toàn bộ môi trường cá nhân.

M1 quản lý lock chung. Maintainer dùng uv 0.8.17 để tái tạo khi có thay đổi đã được review:

```text
uv pip compile requirements/common.in --python-version 3.11 --python-platform x86_64-manylinux_2_28 --generate-hashes --no-emit-index-url --output-file requirements/common.txt
```

Uv chỉ là công cụ maintainer; các thành viên không cần tải uv để chạy setup. Commit cả file `.in` và `.txt`, build lại và chạy checks. Không nâng package độc lập bên trong container rồi coi đó là môi trường chuẩn.
