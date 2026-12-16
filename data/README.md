# Dữ liệu và catalog

Thư mục này là điểm mở rộng cho dữ liệu catalog nhà sản xuất (vật liệu, động cơ,
bearing, hộp giảm tốc). CES 1.0 **chưa có** file catalog thật của bất kỳ nhà
sản xuất nào. Các catalog generic đang được đặt trong mã nguồn:

- Vật liệu: `src/conveyor_engineering/core/materials.py`
- Động cơ: `src/conveyor_engineering/drivetrain/motor.py`
- Bearing: `src/conveyor_engineering/mechanical/bearing.py`
- Hộp giảm tốc: `src/conveyor_engineering/drivetrain/gearbox.py`
- Mặt cắt khung: `src/conveyor_engineering/mechanical/frame.py`

Đây là giá trị đại diện cho sàng lọc ban đầu, không phải dữ liệu kỹ thuật đã
được duyệt. Khi có dữ liệu CSV/JSON từ nhà sản xuất, hãy thêm file vào các thư
mục con và nạp nó vào adapter/catalog tương ứng; không thay thế dữ liệu thật bằng
giá trị giả.

Các thư mục con giữ cấu trúc dự kiến:

- `materials/` — vật liệu và tính chất cơ lý.
- `motors/` — catalog động cơ (công suất, tốc độ, mô-men khởi động, hiêu suất).
- `bearings/` — catalog bearing (dòng, C/P, giới hạn tốc độ, độ kín).
- `gearboxes/` — catalog hộp giảm tốc (tỷ số, tầng, mô-men, hiệu suất).