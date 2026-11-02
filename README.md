# Big Data Project

Khung repo cho team 3 người thực hiện dự án E-Commerce Clickstream Analytics và Batch Recommendation.

Repo cung cấp runtime Python/Java/Spark chung, setup Google Cloud CLI, quy ước Git/config và hợp đồng bàn giao. Công cụ chuyên môn được thêm theo role, dưới ràng buộc phiên bản chung; M2 tái lập từ clone sạch và cả ba xác minh setup trên máy của mình.

Đọc [setup theo category và từng tech/tool](docs/team_setup.md) để kiểm tra version/cài phần còn thiếu; xem [giải thích structure hiện tại](docs/project_structure.md) để hiểu vị trí file và lý do tổ chức repo.

Phạm vi hiện tại là **môi trường chung theo M01–M03**: một runtime image, cấu hình local, checks tối thiểu và hướng dẫn phối hợp. Service `dev` mở shell đến khi bạn thoát; `spark-test`, `test`, `quality` chạy checks rồi kết thúc, cùng dùng một image. Contract/manifest và cấu hình cloud hiện là mẫu cho các bước tiếp theo của plan; pipeline nghiệp vụ chưa triển khai.

## Bắt đầu

1. Chuẩn bị **Git** và **Docker/Compose**, mở Docker Desktop ở chế độ Linux containers.
2. Khi repo của team đã được tạo, clone về máy và mở thư mục dự án.
3. Tạo nhánh riêng: `m1/setup`, `m2/setup` hoặc `m3/setup`.
4. Làm theo [hướng dẫn setup cả team](docs/team_setup.md); Windows có script tự động ở bên dưới.
5. Ghi nhận setup của mình trong `docs/setup_verification/member_<n>.md` khi thực hiện.

Có **6 thành phần nền tảng**: Git, Docker/Compose, Google Cloud CLI/bq, Python, Java và Spark/PySpark. Ba thành phần đầu chạy trên máy; ba runtime sau cùng nằm trong container chung. Pytest/Black/Flake8 được cài trong container. Bảng phiên bản ở [environment lock](docs/environment.lock.md).

Setup trên Windows x64, tại thư mục chứa `compose.yaml`:

```powershell
powershell -NoProfile -ExecutionPolicy RemoteSigned -File scripts/setup_team.ps1
```

Vào shell phát triển sau setup: `docker compose run --rm dev`. [Kết quả setup local](docs/local_setup_result.md) chỉ xác nhận máy đã kiểm tra, không thay thế xác nhận của các thành viên khác hoặc cloud smoke.

## Cấu trúc

```text
bigdata_project/
├── README.md
├── .env.example              Mẫu .env, setup tạo bản local nếu thiếu
├── .gitignore                Bỏ qua secrets, dữ liệu và output
├── .editorconfig             Quy ước định dạng file
├── .gitattributes            Quy ước xuống dòng giữa các hệ điều hành
├── configs/project.yaml      Cấu hình chung và giá trị đang chờ chốt
├── configs/toolchain.lock.json Phiên bản runtime/CLI và hash archive
├── compose.yaml              Dev shell, Spark smoke, tests và quality
├── docker/Dockerfile         Image runtime chung, base image khóa digest
├── contracts/                Quy ước CLI, manifest và bàn giao dữ liệu
├── requirements/             Lock dependency chung và quy ước theo role
├── src/common/               Helper Spark local dùng chung đã có
├── scripts/                  Setup Windows, activation tools và kiểm tra
├── tests/environment/        3 tests cho môi trường chung đã có
├── tests/fixtures/           Hướng dẫn fixture nghiệp vụ, chưa có bộ fixture
├── .github/                  2 CI workflows, PR template, CODEOWNERS example
├── data/raw/                 Dataset gốc local, không commit
├── data/samples/             Mẫu dữ liệu local, không commit
├── artifacts/                Output local, không commit
└── docs/                     Setup, structure, version lock và evidence
```

Tree chi tiết và lý do tổ chức nằm trong [structure explanation](docs/project_structure.md). `docs/setup.md` chỉ điều hướng; các bước cài và check version tập trung tại `docs/team_setup.md`. `.env`/`.tools` là nội dung local; `.gitkeep` chỉ còn ở `data/raw/`, `data/samples/`, `artifacts/` để giữ thư mục rỗng.

## Quy ước chung

- Nhánh theo vai trò và công việc: `m1/...`, `m2/...`, `m3/...`.
- Gửi Pull Request và nhờ một thành viên review trước khi merge vào `main`.
- Chỉ thêm dependency cần cho module mình phụ trách, kèm hướng dẫn cài và phiên bản đã kiểm tra.
- Chốt contract tối thiểu, fixture/expected result/validator và CLI từ W1 Tue; phát triển trên fixture, không đợi tới lúc tích hợp mới thống nhất.
- Giá trị cá nhân dùng `.env` nếu module cần; cấu hình dùng chung đặt trong `configs/`.
- Không commit mật khẩu, API key, credential, dataset thật hoặc output sinh ra.

Trên Windows, chạy kiểm tra cấu trúc/tài liệu, không cần Python/Spark. `RemoteSigned` dưới đây chỉ áp dụng cho process kiểm tra, không đổi execution policy của máy:

```powershell
powershell -NoProfile -ExecutionPolicy RemoteSigned -File scripts/check_repository.ps1
```

Máy không có PowerShell có thể dùng kết quả CI cho repository check. CI shared runtime kiểm tra local Spark; CI nghiệp vụ và cloud smoke sẽ bổ sung khi role triển khai module. Xem thêm [checklist đồng bộ](docs/team_sync.md) và [setup theo role](docs/role_setup.md).

## Dataset theo plan

Kaggle **eCommerce Behavior Data from Multi-Category Store**, phạm vi tháng 10–11/2019. Bộ khung này chưa chứa dataset. M1 sẽ xác nhận nguồn và cách chia sẻ dữ liệu khi triển khai phần data.
