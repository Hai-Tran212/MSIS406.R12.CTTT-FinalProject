M3 ơi, mình gửi EDA và preparation thực tế của H02 v3 để review subset và evaluation population trước comparison chính thức.

M2 đã kiểm tra độc lập input và đọc lại năm bảng preparation PASS. Dữ liệu có 8.412 events, 567 users, 45 ngày; category unknown chiếm 37,16%. Có 25 raw label users nhưng chỉ còn 11 evaluation users / 15 eligible pairs, với 14 label users bị loại theo protocol.

Mình đề xuất chưa chốt v3 làm cohort cho kết quả comparison chính. Nhờ M3 review coverage, activity/category skew, cold exclusions và cùng M1/M2 thống nhất tiêu chí cohort lớn hơn. Mục tiêu 100–200 eligible users mới là đề xuất, chưa phải bảo đảm đủ về thống kê.

M2 dự kiến generation cho toàn bộ frozen evaluation users, giữ toàn bộ training data và catalog; hiện chưa implement. Nhờ M3 review fairness giữa hai phương pháp và phạm vi coverage@10, tránh so lẫn coverage từ các generation scopes khác nhau.

Gói có report, biểu đồ, aggregates, preparation tables và receipts. Có thể dùng cho data/methods/limitations; chưa có model metrics, H03 hoặc F05. Nhờ xác nhận nhận được và phản hồi các điểm cần làm rõ trước experiment freeze.