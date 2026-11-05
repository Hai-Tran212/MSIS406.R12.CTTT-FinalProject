# Dependency chung và theo role

[`requirements.txt`](../requirements.txt) ở root là entry point để cài:

```powershell
.\.venv\Scripts\python.exe -m pip install --require-hashes -r requirements.txt
```

Hoặc dùng uv với cùng lock và kiểm tra hash:

```powershell
uv pip install --python .venv/Scripts/python.exe --require-hashes -r requirements.txt
uv run python -m pytest -q tests/ingestion
```

`common.in` khai báo package chung; `common.txt` khóa dependency trực tiếp,
gián tiếp và hashes cho Python 3.11 trên Linux/Windows. Root requirements chỉ
include lock, không duy trì một bộ versions riêng. Khi cài bằng pip hoặc
uv, truyền `--require-hashes` trên command line để cả hai công cụ kiểm tra
đầy đủ hashes. Không đặt tùy chọn này trong requirements file vì uv 0.8.17
bỏ qua tùy chọn đó ở trong file. Lệnh cài đầy đủ được ghi trong hướng dẫn.
`colorama==0.4.6` có marker Windows vì pytest cần package này trên Windows;
Linux bỏ qua. Docker cài cùng entry point từ `/opt/requirements.txt`.

Phase 2 bổ sung `google-cloud-storage==3.4.1` và dependency gián tiếp có hash
trong cùng lock để immutable upload và stream GCS. Unit tests GCS dùng mock;
không cần credentials, không tạo cloud resource.

Môi trường `.venv` dùng cho editor và các kiểm tra Python local; runtime
Spark chuẩn vẫn là container đã khóa. Xem [hướng dẫn sửa unresolved imports](../docs/person1/setup/dependencies.md).

`pyproject.toml` khai báo `tool.uv.managed=false`: project dùng quy trình
`uv pip install` + `uv run`, giữ requirements làm nguồn dependency duy nhất.
Không dùng `uv sync` cho layout này. `uv run` không tự cài các dependencies
chưa cài; chạy bước install trước. [Runbook](../docs/person1/ingestion/runbook.md)
có lệnh profiler đầy đủ cho pip, uv và Docker.

Khi triển khai môi trường W1:

- Runtime/container chung đã có theo `docs/environment.lock.md`; mọi thành viên dùng cùng lock.
- M2 thêm phần ML; M3 thêm phần analytics/serving; mỗi role ghi cách cài riêng trong hướng dẫn của mình.
- Lock chuyên môn phải dùng constraints từ lock chung, không thay Python/PySpark/Java hoặc nâng package dùng chung một cách độc lập.
- Dependency cập nhật phải được kiểm tra trên module và contract bị ảnh hưởng. Không commit `.venv` hoặc toàn bộ môi trường cá nhân.

M1 quản lý lock chung. Maintainer dùng uv 0.8.17 để tái tạo khi có thay đổi đã được review:

```text
uv pip compile requirements/common.in --python-version 3.11 --universal --constraint requirements/common.txt --generate-hashes --no-emit-index-url --output-file requirements/common.txt
```

Lệnh trên giữ các version đã khóa khi bổ sung dependency khác nền tảng.
Khi cần nâng version có chủ đích, cập nhật pins/constraints tương ứng trong
thay đổi riêng và chạy các checks bị ảnh hưởng. Uv là công cụ maintainer;
Docker setup và `pip install -r requirements.txt` không cần uv. Commit cả
`.in`, `.txt` và root entry point; không nâng package riêng trong container.
