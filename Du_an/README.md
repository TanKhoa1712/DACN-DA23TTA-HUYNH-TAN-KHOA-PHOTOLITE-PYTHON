# PhotoLite — phiên bản giao diện cải tiến

Ứng dụng chỉnh sửa ảnh trực tuyến sử dụng Flask + Pillow, với giao diện tối hiện đại, màu nhấn tím, bố cục ba vùng và hỗ trợ màn hình nhỏ.

## Chạy trên Windows

1. Giải nén thư mục dự án.
2. Mở thư mục `PhotoLite-UI-moi` bằng VS Code.
3. Mở Terminal tại thư mục này.
4. Cài thư viện:

   ```powershell
   py -m pip install -r requirements.txt
   ```

5. Khởi động:

   ```powershell
   py app.py
   ```

6. Mở trình duyệt tại http://127.0.0.1:5000

Nếu lệnh `py` không hoạt động, thử `python -m pip install -r requirements.txt` và `python app.py`.

## Cấu trúc

- `app.py`: backend Flask và xử lý ảnh bằng Pillow.
- `static/index.html`: cấu trúc giao diện.
- `static/style.css`: giao diện responsive.
- `static/app.js`: tương tác frontend.

## Chức năng hiện có

- Mở ảnh PNG, JPG/JPEG, WEBP, BMP, GIF (tối đa 20 MB).
- Thay đổi kích thước, giữ tỉ lệ, cắt ảnh theo tỉ lệ, xoay và lật.
- Điều chỉnh sáng, tương phản, bão hòa, làm nét, làm mờ.
- Bộ lọc ảnh gốc, tự động cân màu, đen trắng, sepia, đảo màu.
- Hoàn tác/làm lại, đặt lại ảnh gốc, phóng to/thu nhỏ.
- So sánh ảnh gốc bằng cách nhấn giữ nút “So sánh”.
- Xuất PNG/JPG/WEBP; chọn chất lượng cho định dạng có hỗ trợ.

## Lưu ý

Đây là bản chạy thử trên máy cá nhân. Dữ liệu phiên ảnh được lưu tạm trong bộ nhớ backend; phiên có thể hết hạn sau một thời gian và ảnh sẽ cần được tải lại. Nếu triển khai công khai, cần bổ sung xác thực, giới hạn tài nguyên và cấu hình máy chủ an toàn.
