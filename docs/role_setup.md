# Setup riêng theo role — thực hiện sau

Tài liệu này phân công phần môi trường sẽ chuẩn bị khi bắt đầu triển khai. Các mục dưới đây chưa phải yêu cầu cài đặt ngay.

| Role | Phụ trách theo plan | Setup khi cần |
|---|---|---|
| M1 — Platform / Data | Ingestion, Bronze/Silver, GCS, Dataproc | Duy trì runtime chung đã có; bổ sung cloud job packaging và vận hành data |
| M2 — ML | Popularity, ALS, đánh giá và top-K | Tái lập runtime chung; thêm dependency/config riêng cho module ML khi cần |
| M3 — Analytics / Serving | Analytics, BigQuery, Firestore, chi phí và báo cáo | Dùng runtime chung; thêm SQL/cloud clients và dependency riêng khi cần |

Theo foundation guide, Docker/Compose và runtime Python/Java/Spark chung là mặc định của plan. Baseline local đã có trong structure hiện tại; M1 quản lý, M2 tái lập từ clone sạch, cả ba chạy sanity/fixture phù hợp và ghi nhận kết quả theo các gate W1. Không tự chọn ba bộ runtime độc lập. Xem [structure explanation](project_structure.md) để phân biệt phần đã có và phần sẽ triển khai.

Mỗi người tự cấu hình editor, tài khoản, credential và phần công cụ chuyên môn mình phụ trách. Quyền cloud cấp theo role; không dùng chung credential. Xem [checklist đồng bộ](team_sync.md) và [version lock](environment.lock.md).

Khi bổ sung setup theo role, ghi rõ:

1. Công cụ/dependencies thật sự cần cho module.
2. Phiên bản và các bước cài đã kiểm tra.
3. Cách tạo môi trường riêng, cách chạy và kiểm tra kết quả.
4. Cấu hình cần điền và quyền cloud cần xin nếu có.
5. Schema/định dạng dữ liệu bàn giao và yêu cầu tương thích với role khác.

Dockerfile/Compose, dependency lock và hướng dẫn setup chung hiện đã có: [setup cả team](team_setup.md). M2/M3 bổ sung dependency chuyên môn dưới ràng buộc runtime chung. Các hướng dẫn chi tiết và CI module được bổ sung ở PR của người phụ trách.
