# Báo cáo hiệu chỉnh CES: nhập thông số hộp giảm tốc đã thiết kế

**Phạm vi:** phục vụ tính toán vận hành băng tải ngang trong báo cáo CAD; không đặt mục tiêu thiết kế lại hộp giảm tốc hoặc thực hiện kiểm nghiệm bền chi tiết trong phạm vi báo cáo này.

## 1. Vấn đề trước hiệu chỉnh

CES trước đây chỉ có chế độ tính hộp giảm tốc từ các cặp bánh răng trụ/răng nghiêng (spur/helical). Mô hình đó không đại diện đúng cho hộp giảm tốc hai cấp trục vít – bánh răng trụ đang dùng trong báo cáo CAD.

Nếu nhập cấp trục vít thành một cặp bánh răng trụ tương đương, tỷ số truyền có thể được mô phỏng về mặt số học nhưng hình học, hiệu suất và các đại lượng đặc trưng của bộ truyền trục vít sẽ không được mô tả đúng.

## 2. Nội dung đã hiệu chỉnh

Đã bổ sung hai chế độ tính hộp giảm tốc:

| Chế độ | Chức năng | Khi sử dụng |
|---|---|---|
| design | Giữ nguyên mô hình tính 1–2 cấp bánh răng trụ/răng nghiêng hiện có | Khi muốn CES tính sơ bộ các cấp bánh răng được hỗ trợ |
| existing | Nhập thông số vận hành của hộp giảm tốc đã được thiết kế ở bên ngoài CES | Khi hộp số thực tế là trục vít – bánh răng trụ hoặc loại khác chưa được mô hình hóa |

Trong chế độ existing, CES không giả lập cấp trục vít thành bánh răng trụ và không chạy tính hình học/kiểm tra răng cho hộp số đó.

### Các trường đầu vào mới

- calculation_mode = "existing": chọn chế độ dùng hộp số có sẵn.
- input_speed_rpm: tốc độ trục vào hộp số; phải khớp tốc độ động cơ trong sai số 1%.
- existing_output_speed_rpm: tốc độ trục ra hộp số đã thiết kế.
- existing_efficiency: hiệu suất tổng của hộp số, nhập trong khoảng (0, 1].

Mô hình lấy mô-men đầu vào từ công suất yêu cầu của băng tải và tốc độ động cơ, sau đó tính công suất/mô-men đầu ra tương ứng theo hiệu suất tổng đã nhập.

## 3. Chuỗi tính toán trong chế độ mới

1. CES tính năng suất, khối lượng vật liệu trên băng và các thông số hình học băng tải.
2. CES tính lực cản chuyển động và lực kéo yêu cầu.
3. Từ lực kéo và vận tốc băng, CES xác định công suất cơ học cần tại tang dẫn động: P_belt = F_running × v_belt.
4. Công suất yêu cầu ở trục động cơ được xác định từ hiệu suất hộp giảm tốc và khớp nối: P_motor = P_belt / (eta_gearbox × eta_coupling).
5. Tỷ số truyền thực tế của hộp giảm tốc được suy ra từ tốc độ: i_actual = n_input / n_output.
6. Công suất đầu ra: P_output = P_input × eta_gearbox.
7. Mô-men đầu ra: T_output = 9550 × P_output_kW / n_output_rpm.
8. CES đưa tốc độ, mô-men và công suất đầu ra vào chuỗi tính toán truyền động và đối chiếu với yêu cầu của tang dẫn động.

CES cũng so sánh tỷ số truyền thực tế với tỷ số truyền mục tiêu do vận tốc băng và đường kính tang xác định. Nếu sai lệch vượt 2%, kết quả có cảnh báo.

## 4. Ví dụ cấu hình

Đoạn cấu hình minh họa dưới đây chỉ là ví dụ về cách nhập dữ liệu, **không phải thông số hộp số đã xác nhận của đồ án**:

    {
      "drive": {
        "motor": {
          "speed_rpm": 1450
        },
        "gearbox": {
          "calculation_mode": "existing",
          "input_speed_rpm": 1450,
          "existing_output_speed_rpm": 48.33,
          "existing_efficiency": 0.90
        }
      }
    }

Khi sử dụng dữ liệu thực, thay tốc độ đầu vào, tốc độ đầu ra và hiệu suất bằng các giá trị trong bảng tính/bản vẽ thiết kế hộp giảm tốc của đồ án. Không sử dụng các giá trị ví dụ trên để kết luận thiết kế.

## 5. Những phần CES tiếp tục đảm nhiệm

Sau khi nhận dữ liệu hộp giảm tốc, CES tiếp tục tính toán hoặc cung cấp kết quả cho:

- Năng suất và khả năng vận chuyển của băng.
- Lực cản và lực kéo băng tải.
- Công suất yêu cầu và công suất động cơ sơ bộ.
- Tốc độ tang dẫn động và tỷ số truyền yêu cầu.
- Công suất, mô-men và tốc độ tại các nút truyền động.
- Cân bằng mô-men giữa đầu ra hộp giảm tốc và tang dẫn động.
- Thông số phục vụ lựa chọn sơ bộ tang, con lăn và các bộ phận liên quan.

## 6. Giới hạn và cách trình bày trong báo cáo CAD

- CES không tính hình học bộ truyền trục vít trong chế độ existing; các thông số hộp số phải lấy từ phần thiết kế hộp giảm tốc đã thực hiện.
- Hiệu suất tổng phải được xác định từ tài liệu thiết kế, tài liệu nhà sản xuất hoặc giả thiết có nêu rõ nguồn.
- Chế độ này không xác nhận khả năng chịu tải, nhiệt, bôi trơn hay tuổi thọ của hộp giảm tốc.
- Các mô-đun kiểm tra trục, ổ lăn, bánh răng và khung vốn có trong CES vẫn thuộc phạm vi công cụ. Nếu báo cáo CAD hiện tại không yêu cầu kiểm nghiệm bền, không đưa các kết quả kiểm nghiệm đó thành kết luận thiết kế; chỉ sử dụng các thông số vận hành cần thiết.
- Kết quả CES là kết quả tính toán kỹ thuật sơ bộ, cần đối chiếu với dữ liệu thiết kế hộp số và thông số cấu tạo thực tế trước khi chốt bản vẽ.

## 7. Kiểm thử và trạng thái xác nhận

Đã bổ sung bộ kiểm thử riêng cho chế độ hộp số có sẵn, gồm:

- Tính tỷ số truyền từ tốc độ vào/ra.
- Tính công suất và mô-men đầu ra theo hiệu suất tổng.
- Từ chối hiệu suất ngoài miền vật lý.
- Bắt buộc có tốc độ đầu ra trong chế độ existing.
- Kiểm tra sự nhất quán giữa tốc độ động cơ và tốc độ trục vào hộp số.

**Lưu ý trạng thái:** thay đổi đã được ghi lên nhánh tính năng riêng. Chưa chạy được bộ test trong môi trường Python của dự án từ phiên làm việc này; do đó không tuyên bố các test đã pass. Cần chạy kiểm thử toàn bộ dự án và kiểm tra GUI/CLI trước khi hợp nhất vào nhánh chính.

## 8. Kết luận

Sau hiệu chỉnh, CES có đường xử lý phù hợp hơn cho bài toán của đồ án: hộp giảm tốc hai cấp trục vít – bánh răng trụ được xem là một cụm truyền động đã thiết kế, còn CES sử dụng các thông số đầu vào/đầu ra và hiệu suất tổng để tính toán hệ thống băng tải.

Cách tiếp cận này tránh dùng sai mô hình bánh răng trụ cho cấp trục vít, đồng thời giữ lại phần lớn các mô-đun tính toán băng tải hiện có.
