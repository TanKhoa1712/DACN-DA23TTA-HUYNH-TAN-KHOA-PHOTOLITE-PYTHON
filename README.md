# PhotoLite

Ứng dụng chỉnh sửa ảnh trên trình duyệt, được xây dựng bằng Python Flask và Pillow. PhotoLite cung cấp giao diện hiện đại cùng các công cụ biến đổi, điều chỉnh màu sắc, thêm bộ lọc và xuất ảnh trực tiếp.

<div align="center">
  <img src="Du_an/anh_chup/hinh_4_1_giao_dien_chinh.png" alt="Giao diện chính của PhotoLite" width="900">
</div>

## Tính năng

- Tải ảnh PNG, JPG/JPEG, WEBP, BMP hoặc GIF lên ứng dụng.
- Thay đổi kích thước ảnh và cắt ảnh theo tỉ lệ mong muốn.
- Xoay, lật và thực hiện thao tác hoàn tác/làm lại.
- Điều chỉnh độ sáng, tương phản, độ bão hòa, độ nét và độ mờ.
- Áp dụng bộ lọc ảnh gốc, tự động cân màu, đen trắng, sepia và đảo màu.
- So sánh ảnh đã chỉnh sửa với ảnh gốc.
- Phóng to, thu nhỏ và vừa khung hiển thị.
- Xuất ảnh ra PNG, JPG hoặc WEBP.

## Công nghệ sử dụng

- **Backend:** Flask
- **Xử lý ảnh:** Pillow
- **Frontend:** HTML, CSS, JavaScript
- **Kiểm thử:** Pytest

## Cấu trúc dự án

```text
CN-DA23TTA-HUYNH-TAN-KHOA-PHOTOLITE-PYTHON/
├── Du_an/
│   ├── app.py                  # Máy chủ Flask và API xử lý ảnh
│   ├── requirements.txt        # Thư viện Python
│   ├── static/
│   │   ├── index.html          # Giao diện trang web
│   │   ├── style.css           # Bố cục và kiểu giao diện
│   │   └── app.js              # Tương tác phía trình duyệt
│   ├── anh_chup/               # Hình ảnh minh họa ứng dụng
│   ├── kiem_thu.py             # Kiểm thử xử lý ảnh
│   └── kiem_thu_giao_dien.py   # Kiểm thử giao diện
├── DOC/                        # Đề cương, báo cáo, poster và slide
└── README.md
```

## Cài đặt và chạy

Yêu cầu Python 3.10 trở lên.

```powershell
cd Du_an
py -m pip install -r requirements.txt
py app.py
```

Sau đó mở trình duyệt tại địa chỉ:

```text
http://127.0.0.1:5000
```

Nếu máy không hỗ trợ lệnh `py`, có thể dùng:

```powershell
python -m pip install -r requirements.txt
python app.py
```

## Kiểm thử

Chạy kiểm thử từ thư mục gốc:

```powershell
py -m pytest Du_an/kiem_thu.py Du_an/kiem_thu_giao_dien.py -q
```

## Giao diện ứng dụng

<div align="center">
  <table>
    <tr>
      <td><img src="Du_an/anh_chup/hinh_4_2_bien_doi_cat.png" alt="Công cụ biến đổi và cắt ảnh" width="420"></td>
      <td><img src="Du_an/anh_chup/hinh_4_3_dieu_chinh_bo_loc.png" alt="Công cụ điều chỉnh và bộ lọc" width="420"></td>
    </tr>
    <tr>
      <td><img src="Du_an/anh_chup/hinh_4_4_so_sanh.png" alt="Chức năng so sánh ảnh" width="420"></td>
      <td><img src="Du_an/anh_chup/hinh_4_5_xuat_anh.png" alt="Chức năng xuất ảnh" width="420"></td>
    </tr>
  </table>
</div>

## Giới hạn

- Dung lượng ảnh tải lên tối đa 20 MB.
- Đường biên dài nhất của ảnh được giới hạn 4096 px để tiết kiệm tài nguyên.
- Dữ liệu phiên làm việc được lưu tạm trong bộ nhớ của máy chủ.
- Phiên làm việc hết hạn sau 1 giờ nếu không có hoạt động.

## Tác giả

**Huỳnh Tấn Khoa**  
Đồ án chuyên ngành — Đề tài PhotoLite
