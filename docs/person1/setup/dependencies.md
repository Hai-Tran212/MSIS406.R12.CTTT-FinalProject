# Dependencies và interpreter cho editor

Kiểm tra ngày 2026-11-02 (Asia/Saigon). Ba lỗi được đối chiếu:

| Import lỗi | Nguyên nhân và cách sửa |
|---|---|
| `yaml` | Tên package pip là **PyYAML**; Python host đã kiểm tra chưa có package. Đã cài PyYAML 6.0.2 vào `.venv`. |
| `pytest` | Chưa cài trong interpreter host; đã cài pytest 8.3.4 và dependency Windows `colorama==0.4.6`. |
| `ingestion.profile_input` | Module nội bộ nằm dưới `src/`. `.vscode/settings.json` đã thêm `./src` vào `python.analysis.extraPaths`; pytest đã có `pythonpath=["src"]`. |

Docker ban đầu đã có đủ packages và `pip check` đạt. Python 3.11 host chưa
có các packages dự án; editor cần chọn interpreter riêng của project.

## Cài bằng pip hoặc uv

Mở PowerShell tại thư mục `bigdata_project`, dùng Python 3.11. Chọn một
trong hai cách dưới đây. Chỉ chạy lệnh tạo `.venv` khi thư mục chưa tồn tại.
Không cần activate vì các lệnh đã chỉ rõ interpreter.

**pip — với Python launcher/Python 3.11 đã cài:**

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\python.exe -m pip install --require-hashes -r requirements.txt
.\.venv\Scripts\python.exe -m pip check
.\.venv\Scripts\python.exe -m pytest -q tests/ingestion
```

Nếu không dùng `py` launcher, dùng executable Python 3.11 của máy để chạy
`-m venv .venv`. `.venv` đã được Git ignore; không cài vào Python global.

**uv — không cần pip trong môi trường:**

```powershell
uv venv .venv --python 3.11
uv pip install --python .venv/Scripts/python.exe --require-hashes -r requirements.txt
uv pip check --python .venv/Scripts/python.exe
uv run python -m pytest -q tests/ingestion
```

`uv run` tìm `.venv` của repo. Nếu đang activate môi trường khác, chỉ rõ
`uv run --python .venv/Scripts/python.exe python ...` để dùng đúng môi trường.
Không chạy lại `uv venv` trên `.venv` đang dùng chỉ để đổi công cụ cài.

Với Linux, dùng `python3.11 -m venv .venv` cho pip hoặc cùng lệnh `uv venv`;
thay `.venv/Scripts/python.exe` bằng `.venv/bin/python` trong các lệnh
install/check. Đường chạy Spark vẫn qua Docker cho cả hai nhóm người dùng.

[`requirements.txt`](../../../requirements.txt) include [common lock](../../../requirements/common.txt).
Các lệnh cài truyền `--require-hashes` trực tiếp vì uv 0.8.17 không hỗ trợ
tùy chọn đó bên trong requirements file. Mọi pins vẫn nằm
trong một lock; [common.in](../../../requirements/common.in) khai báo inputs.
Lock đã resolve đa nền tảng, giữ nguyên các version cũ và bổ sung đúng
`colorama` có Windows marker. Xem [quy ước cập nhật lock](../../../requirements/README.md).

`pyproject.toml` có metadata Python 3.11 và
[`tool.uv.managed=false`](https://docs.astral.sh/uv/reference/settings/#managed).
Layout này dùng `uv pip install` + `uv run`; không tạo `uv.lock` thứ hai
hoặc dùng `uv sync`. Bước install là bắt buộc trước bước run.

Lệnh chạy profiler trên source hoặc fixture nằm ở
[ingestion runbook](../ingestion/runbook.md).
Pip/uv/Docker đều ghi source profile vào cùng
`docs/person1/evidence/phase0-profile.json`; tên output và run ID độc lập
với công cụ cài/chạy. Team chọn cách chạy phù hợp với môi trường của mình.

## Chọn interpreter trong VS Code/Pylance

1. Mở `bigdata_project` làm workspace folder.
2. Chạy **Python: Select Interpreter**, chọn `.venv\Scripts\python.exe`
   trong project. Nếu chưa thấy, chọn **Enter interpreter path**.
3. Chạy **Developer: Reload Window** nếu diagnostics cũ vẫn hiển thị.

[Settings của repo](../../../.vscode/settings.json) trỏ mặc định tới `.venv`
và khai báo `src/`. VS Code chỉ dùng `defaultInterpreterPath` khi workspace
chưa có interpreter được chọn; setting này không ghi đè lựa chọn đã lưu.
Vì vậy workspace đã mở từ trước có thể cần bước chọn interpreter một lần.

Máy kiểm tra cũng có settings local ở workspace cha `BigData/.vscode/`
để trường hợp mở cả thư mục cha dùng đúng `bigdata_project/.venv` và
`bigdata_project/src`. Clone riêng repo chỉ cần settings trong repo.

Không cài một package pip tên `ingestion`: đây là module của dự án.
`extraPaths` phục vụ phân tích import của editor; pytest dùng cấu hình
`pythonpath` riêng, còn container dùng `PYTHONPATH=/workspace/src`.

## Runtime và kết quả xác minh

| Môi trường | Python | Phạm vi |
|---|---|---|
| `.venv` Windows | 3.11.13 đang có trên máy | Editor/imports, profiling và tests ingestion thuần Python |
| Docker chuẩn | 3.11.14 | Python/Java/Spark stages và environment tests |

Java 11.0.29 / PySpark 3.5.3 giữ baseline. Không chạy Spark stages bằng
Java/Python host khác baseline. Dependency/package clients cloud bổ sung
khi code tương ứng được triển khai; hiện không có import cloud client
trong source cần cài thêm.

Đã xác minh `.venv`: `pip check` không có broken requirements; import
`yaml`, `pytest`, `numpy`, `pyspark`, `dotenv`, `colorama` đạt. Import nội bộ
đạt khi dùng đúng `src/` từ settings. **43 tests ingestion passed trên
Windows**. Đây là kiểm tra Python và đường dẫn module; không phải kiểm tra
trực tiếp trạng thái diagnostics đang mở trong giao diện editor.

Docker build qua root `requirements.txt` đã đạt, bao gồm pip hash checks
và `pip check`; Linux bỏ qua `colorama` theo marker. Quality Black/Flake8
đạt. **46 tests environment + ingestion passed trong container**;
Spark smoke/worker/Parquet round trip đạt (10 rows, worker sum 55).
Image của lần kiểm tra dependency ban đầu:
`sha256:84894123011356783ba60e521113f8f811e0536840560a937ef0d4e297987ea2`.

## Xác minh cả pip và uv

Đã chạy thực tế trên Windows / Python 3.11.13, uv 0.8.17:

| Kiểm tra | pip | uv |
|---|---|---|
| Cài từ requirements chung với `--require-hashes` | Đạt | Đạt trong môi trường riêng |
| Kiểm tra dependency conflicts | `pip check` đạt | `uv pip check` đạt |
| Tests ingestion | 43 passed | 43 passed |
| Profiler trên 10.000 records đầu mỗi source file | completed, health=warn | completed, health=warn |

19 package versions trong lock khớp giữa hai môi trường. Đã đối chiếu
`files`, `coverage`, `validation`, `health_status` và `config_sha256` của
hai output: khớp hoàn toàn, gồm checksum nội dung mẫu. Môi trường uv riêng
không có pip bên trong nhưng vẫn cài/chạy/test được. `uv run python` dùng
`.venv` hiện tại đã được thử; không sinh `uv.lock`.

Hai report tạm chỉ được tạo để so sánh trong lần kiểm chứng tương thích;
không phải hai loại output của project. Sau khi đối chiếu thành công, chỉ
giữ source profile chung trong `docs/person1/evidence/phase0-profile.json`.
Lần kiểm chứng chỉ đọc prefix mẫu, không bật `--full` hoặc `--checksum`.
Spark stages tiếp tục dùng runtime Docker chung.

Workflow shared runtime đã thêm matrix `pip`/`uv` trên Windows để cài lock,
check dependencies và chạy tests ingestion cho PRs. Lần này các lệnh đã
chạy local; job GitHub Actions mới chưa được chạy trên GitHub.
