"""Kiểm thử tự động phần máy chủ của PhotoLite (Flask + Pillow).

Cách chạy (đặt cạnh app.py):
    py kiem_thu.py                  # chạy các ca kiểm thử chức năng
    py kiem_thu.py --bench          # thêm đo thời gian phản hồi qua HTTP cục bộ
    py kiem_thu.py --json kq.json   # ghi kết quả ra tệp JSON

Các ca TCxx tương ứng Bảng 4.4 của báo cáo. Các ca có thao tác trên giao diện
(kéo chọn vùng cắt, thu phóng, nút So sánh, dải ảnh) nằm ở kiem_thu_giao_dien.py.
"""
import argparse, base64, http.client, io, json, platform, statistics, sys, threading, time
import PIL
import flask
from PIL import Image, ImageDraw

import app as photolite

client = photolite.app.test_client()
RESULTS = []          # [(mã ca, mô tả, [(đạt?, nội dung)])]
CURRENT = None


# ----------------------------------------------------------------- tiện ích
def anh_mau(w, h, mode="RGB"):
    """Ảnh gần giống ảnh chụp: nền chuyển sắc + nhiễu + vài hình để PNG/JPG nén thực tế."""
    r = Image.linear_gradient("L").resize((w, h))
    g = Image.radial_gradient("L").resize((w, h))
    b = Image.linear_gradient("L").rotate(90).resize((w, h))
    base = Image.merge("RGB", (r, g, b))
    noise = Image.effect_noise((w, h), 48).convert("RGB")
    img = Image.blend(base, noise, 0.22)
    d = ImageDraw.Draw(img)
    for i in range(8):
        x, y = (i * 137) % w, (i * 211) % h
        d.ellipse((x, y, x + w // 6, y + h // 5), outline=(255 - i * 20, 40 + i * 25, 90))
    return img.convert(mode)


def luu(img, fmt, **kw):
    buf = io.BytesIO()
    img.save(buf, fmt, **kw)
    return buf.getvalue()


def tai_len(data, ten="anh.png"):
    return client.post("/api/upload", data={"file": (io.BytesIO(data), ten)}, content_type="multipart/form-data")


def goi(path, sid, **body):
    return client.post("/api/" + path, json={"id": sid, **body})


def xuat(sid, fmt="png", q=90):
    r = goi("export", sid, format=fmt, quality=q)
    return r, (Image.open(io.BytesIO(r.data)) if r.status_code == 200 else None)


def anh_xem_truoc(js):
    return Image.open(io.BytesIO(base64.b64decode(js["preview"].split(",", 1)[1])))


def tai_png(img):
    r = tai_len(luu(img, "PNG"))
    return r.get_json()["id"], r


def ca(ma, mo_ta):
    def wrap(fn):
        def run():
            global CURRENT
            CURRENT = []
            RESULTS.append((ma, mo_ta, CURRENT))
            try:
                fn()
            except Exception as e:  # lỗi bất ngờ cũng được ghi là không đạt
                CURRENT.append((False, f"Ngoại lệ: {e!r}"))
        run.ma = ma
        return run
    return wrap


def ok(dieu_kien, noi_dung):
    CURRENT.append((bool(dieu_kien), noi_dung))


# ------------------------------------------------------------------ các ca
@ca("TC01", "Tải ảnh JPEG hợp lệ")
def tc01():
    r = tai_len(luu(anh_mau(800, 600), "JPEG"), "a1.jpg")
    js = r.get_json()
    ok(r.status_code == 200 and js.get("id"), "trả về mã phiên")
    ok(js["width"] == 800 and js["height"] == 600, "kích thước 800x600")
    ok(js["preview"].startswith("data:image/jpeg;base64,"), "bản xem trước JPEG dạng data URI")
    ok(js["can_undo"] is False and js["can_redo"] is False, "chưa có lịch sử")


@ca("TC02", "Tải ảnh PNG nền trong suốt")
def tc02():
    img = Image.new("RGBA", (120, 80), (255, 0, 0, 0))
    ImageDraw.Draw(img).rectangle((30, 20, 90, 60), fill=(0, 200, 0, 255))
    sid, r = tai_png(img)
    js = r.get_json()
    ok(r.status_code == 200, "tải thành công")
    ok(js["preview"].startswith("data:image/png;base64,"), "bản xem trước mã hóa PNG")
    ok(photolite.STORE[sid]["base"].mode == "RGBA", "giữ chế độ RGBA")
    ok(anh_xem_truoc(js).getpixel((0, 0))[3] == 0, "vùng trong suốt vẫn trong suốt")


@ca("TC03", "Tải ảnh WEBP, BMP, GIF (kể cả GIF nhiều khung)")
def tc03():
    base = anh_mau(160, 100)
    for fmt in ("WEBP", "BMP", "GIF"):
        r = tai_len(luu(base, fmt), "a." + fmt.lower())
        ok(r.status_code == 200 and r.get_json()["width"] == 160, f"{fmt} được nạp")
    f1, f2 = anh_mau(60, 40), anh_mau(60, 40).rotate(90)
    gif = io.BytesIO(); f1.save(gif, "GIF", save_all=True, append_images=[f2]); 
    r = tai_len(gif.getvalue(), "dong.gif")
    ok(r.status_code == 200 and r.get_json()["width"] == 60, "GIF nhiều khung được xử lý như ảnh tĩnh")


@ca("TC04", "Tệp lớn hơn 20 MB bị từ chối")
def tc04():
    data = luu(Image.new("RGB", (3000, 2400), (10, 120, 200)), "BMP")  # ảnh BMP hợp lệ ~21,6 MB
    n_truoc = len(photolite.STORE)
    r = tai_len(data, "lon.bmp")
    ok(len(data) > 20 * 1024 * 1024, f"tệp thử có {len(data) / 1024 / 1024:.1f} MB")
    ok(r.status_code == 413, "mã trạng thái 413")
    ok("20MB" in r.get_json()["error"], "thông báo lỗi nêu giới hạn 20MB")
    ok(len(photolite.STORE) == n_truoc, "không tạo phiên")


@ca("TC05", "Tệp không phải ảnh / định dạng không hỗ trợ")
def tc05():
    n_truoc = len(photolite.STORE)
    r1 = tai_len(b"day khong phai la anh", "ghi_chu.txt")
    r2 = tai_len(luu(anh_mau(50, 50), "TIFF"), "a.tif")
    r3 = client.post("/api/upload", data={}, content_type="multipart/form-data")
    ok(r1.status_code == 400 and r1.get_json().get("error"), "tệp văn bản bị từ chối kèm thông báo")
    ok(r2.status_code == 400 and "không được hỗ trợ" in r2.get_json()["error"], "định dạng TIFF bị từ chối")
    ok(r3.status_code == 400, "không gửi tệp thì báo lỗi")
    ok(len(photolite.STORE) == n_truoc, "không tạo phiên làm việc")


@ca("TC06", "Ảnh có cạnh dài hơn 4096 px được thu nhỏ khi nạp")
def tc06():
    r = tai_len(luu(anh_mau(5000, 3000), "JPEG", quality=70), "lon.jpg")
    js = r.get_json()
    ok(r.status_code == 200, "tải thành công")
    ok(max(js["width"], js["height"]) == 4096, f"cạnh dài còn {js['width']}x{js['height']}")
    ok(abs(js["width"] / js["height"] - 5000 / 3000) < 0.01, "giữ nguyên tỷ lệ khung hình")
    ok(max(anh_xem_truoc(js).size) <= 1400, "bản xem trước không vượt 1400 px")


@ca("TC07", "Đổi kích thước hợp lệ (phần máy chủ)")
def tc07():
    sid, _ = tai_png(anh_mau(400, 200))
    r = goi("op", sid, type="resize", width=100, height=50)
    js = r.get_json()
    ok(r.status_code == 200 and (js["width"], js["height"]) == (100, 50), "kích thước mới 100x50")
    ok(js["can_undo"] is True, "phép biến đổi được đưa vào lịch sử")
    ok(photolite.STORE[sid]["base"].size == (100, 50), "ảnh làm việc đã đổi kích thước")


@ca("TC08", "Đổi kích thước ngoài khoảng 1–4096 px")
def tc08():
    sid, _ = tai_png(anh_mau(200, 100))
    for w, h in ((0, 50), (4097, 50), (50, -3), (50, 99999)):
        r = goi("op", sid, type="resize", width=w, height=h)
        ok(r.status_code == 400, f"({w}, {h}) bị từ chối")
    r = goi("op", sid, type="resize", width="abc", height=10)
    ok(r.status_code == 400, "giá trị không phải số bị từ chối")
    ok(photolite.STORE[sid]["base"].size == (200, 100), "ảnh giữ nguyên sau các yêu cầu lỗi")
    ok(goi("op", sid, type="khong_co").status_code == 400, "thao tác không hợp lệ bị từ chối")


@ca("TC09", "Cắt ảnh theo tọa độ tỷ lệ (phần máy chủ)")
def tc09():
    sid, _ = tai_png(anh_mau(400, 200))
    js = goi("op", sid, type="crop", x=0.25, y=0.5, w=0.5, h=0.5).get_json()
    ok((js["width"], js["height"]) == (200, 100), "vùng cắt 50% x 50% còn 200x100")
    sid2, _ = tai_png(anh_mau(400, 200))
    js2 = goi("op", sid2, type="crop", x=0.9, y=0.9, w=0.5, h=0.5).get_json()
    ok(js2["width"] <= 40 and js2["height"] <= 20, "vùng cắt vượt biên được giới hạn trong ảnh")


@ca("TC10", "Xoay 90 độ và xoay góc tùy ý")
def tc10():
    sid, _ = tai_png(Image.new("RGB", (200, 100), (30, 90, 160)))
    js = goi("op", sid, type="rotate", angle=90).get_json()
    ok((js["width"], js["height"]) == (100, 200), "xoay 90° đổi 200x100 thành 100x200")
    sid, _ = tai_png(Image.new("RGB", (200, 100), (30, 90, 160)))
    js = goi("op", sid, type="rotate", angle=45).get_json()
    ok(js["width"] > 200 and js["height"] > 100, f"xoay 45° mở rộng khung thành {js['width']}x{js['height']}")
    _, png = xuat(sid, "png")
    ok(png.mode == "RGBA" and png.getpixel((0, 0))[3] == 0, "góc trống trong suốt")
    c = png.getpixel((png.width // 2, png.height // 2))
    ok(c[3] == 255 and abs(c[2] - 160) <= 2, "nội dung ở giữa được giữ nguyên")


@ca("TC11", "Lật ngang và lật dọc")
def tc11():
    img = Image.new("RGB", (100, 60), (220, 20, 20))
    ImageDraw.Draw(img).rectangle((50, 0, 99, 29), fill=(20, 20, 220))   # nửa phải-trên màu xanh
    sid, _ = tai_png(img)
    goi("op", sid, type="flip", dir="h")
    _, a = xuat(sid, "png")
    ok(a.getpixel((10, 10))[2] > 200 and a.getpixel((90, 10))[0] > 200, "lật ngang đổi chỗ trái/phải")
    goi("op", sid, type="flip", dir="v")
    _, b = xuat(sid, "png")
    ok(b.getpixel((10, 50))[2] > 200, "lật dọc đổi chỗ trên/dưới")


@ca("TC12", "Điều chỉnh sáng/tương phản/bão hòa/nét/mờ (phần máy chủ)")
def tc12():
    sid, _ = tai_png(Image.new("RGB", (60, 40), (200, 100, 50)))
    js = goi("adjust", sid, brightness=50, filter="none").get_json()
    _, png = xuat(sid, "png")
    p = png.getpixel((5, 5))
    ok(abs(p[0] - 255) <= 1 and abs(p[1] - 150) <= 1 and abs(p[2] - 75) <= 1, f"độ sáng +50 cho {p}, đúng 1,5 lần")
    js = goi("adjust", sid, brightness=999, contrast=-999, sharpness=500, blur=-5, filter="none").get_json()
    pr = js["params"]
    ok(pr["brightness"] == 100 and pr["contrast"] == -100, "giá trị sáng/tương phản bị giới hạn trong ±100")
    ok(pr["sharpness"] == 100 and pr["blur"] == 0, "giá trị làm nét/làm mờ bị giới hạn trong 0–100")
    sid2, _ = tai_png(anh_mau(300, 200))
    goi("adjust", sid2, saturation=-100, filter="none")
    _, g = xuat(sid2, "png")
    px = g.getpixel((150, 100))
    ok(max(px) - min(px) <= 2, "bão hòa -100 cho ảnh không còn màu")
    before = xuat(sid2, "png")[1]
    goi("adjust", sid2, blur=40, filter="none")
    after = xuat(sid2, "png")[1]
    ok(list(before.getdata())[:500] != list(after.getdata())[:500], "làm mờ làm thay đổi dữ liệu ảnh")
    ok(goi("adjust", sid2, brightness="abc").status_code == 400, "tham số không phải số bị từ chối")


@ca("TC13", "Bộ lọc ảnh gốc / tự động / xám / sepia / đảo màu")
def tc13():
    sid, _ = tai_png(Image.new("RGB", (40, 40), (200, 100, 50)))
    def px(f):
        goi("adjust", sid, filter=f)
        return xuat(sid, "png")[1].getpixel((5, 5))
    ok(px("none") == (200, 100, 50), "ảnh gốc không đổi màu")
    g = px("gray"); ok(g[0] == g[1] == g[2], f"ảnh xám cho {g}")
    iv = px("invert"); ok(iv == (55, 155, 205), f"đảo màu cho {iv}")
    s = px("sepia"); ok(s[0] > s[1] > s[2], f"sepia cho tông nâu {s}")
    ok(px("khong_ton_tai") == (200, 100, 50), "tên bộ lọc lạ được xem là ảnh gốc")
    grad = Image.linear_gradient("L").resize((100, 50)).point(lambda v: 80 + v // 3).convert("RGB")
    sid2, _ = tai_png(grad)
    goi("adjust", sid2, filter="auto")
    lo, hi = xuat(sid2, "png")[1].convert("L").getextrema()
    ok(lo < 80 and hi > 165, f"tự động cân bằng nới khoảng sáng từ [80, 165] thành [{lo}, {hi}]")
    rgba = Image.new("RGBA", (40, 40), (200, 100, 50, 128))
    sid3, _ = tai_png(rgba)
    goi("adjust", sid3, filter="gray")
    png = xuat(sid3, "png")[1]
    ok(png.mode == "RGBA" and png.getpixel((5, 5))[3] == 128, "kênh alpha được giữ sau khi lọc")


@ca("TC14", "Hoàn tác/làm lại giới hạn năm trạng thái")
def tc14():
    sid, _ = tai_png(anh_mau(200, 100))
    for w in range(101, 108):                       # 7 phép đổi kích thước liên tiếp
        goi("op", sid, type="resize", width=w, height=50)
    js = None
    for _ in range(7):
        js = goi("undo", sid).get_json()
    ok(js["width"] == 102 and js["can_undo"] is False, "hoàn tác 7 lần chỉ lùi được 5 bước (về 102 px)")
    for _ in range(5):
        js = goi("redo", sid).get_json()
    ok(js["width"] == 107 and js["can_redo"] is False, "làm lại đủ 5 bước đưa về trạng thái cuối (107 px)")
    sid2, _ = tai_png(anh_mau(80, 40))
    goi("op", sid2, type="flip", dir="h")
    ok(goi("undo", sid2).get_json()["can_redo"] is True, "sau hoàn tác có thể làm lại")


@ca("TC15", "Thao tác mới xóa danh sách làm lại")
def tc15():
    sid, _ = tai_png(anh_mau(200, 100))
    goi("op", sid, type="resize", width=100, height=50)
    goi("undo", sid)
    ok(photolite.STORE[sid]["future"], "sau hoàn tác có trạng thái để làm lại")
    js = goi("op", sid, type="flip", dir="v").get_json()
    ok(js["can_redo"] is False and not photolite.STORE[sid]["future"], "thao tác mới xóa danh sách làm lại")


@ca("TC16", "Hoàn tác không ảnh hưởng thông số màu và bộ lọc")
def tc16():
    sid, _ = tai_png(anh_mau(200, 100))
    goi("adjust", sid, brightness=40, filter="sepia")
    goi("op", sid, type="flip", dir="h")
    js = goi("undo", sid).get_json()
    ok(js["params"]["brightness"] == 40 and js["params"]["filter"] == "sepia", "thông số màu và bộ lọc được giữ nguyên")
    ok(js["can_undo"] is False, "phép lật đã được hoàn tác")


@ca("TC17", "Đặt lại về ảnh gốc")
def tc17():
    sid, _ = tai_png(anh_mau(300, 200))
    goi("op", sid, type="resize", width=50, height=40)
    goi("op", sid, type="rotate", angle=30)
    goi("adjust", sid, contrast=30, filter="invert")
    js = goi("reset", sid).get_json()
    ok((js["width"], js["height"]) == (300, 200), "kích thước trở về 300x200")
    ok(js["params"] == photolite.DEFAULT, "thông số màu và bộ lọc về mặc định")
    ok(js["can_undo"] is False and js["can_redo"] is False, "lịch sử bị xóa")


@ca("TC20", "Xuất PNG, JPG, WEBP")
def tc20():
    sid, _ = tai_png(anh_mau(300, 200))
    magic = {"png": lambda b: b[:8] == b"\x89PNG\r\n\x1a\n", "jpg": lambda b: b[:3] == b"\xff\xd8\xff",
             "webp": lambda b: b[:4] == b"RIFF" and b[8:12] == b"WEBP"}
    for fmt, kt in magic.items():
        r = goi("export", sid, format=fmt, quality=90)
        ok(r.status_code == 200 and kt(r.data), f"{fmt.upper()} đúng định dạng tệp")
        ok(f"_edited.{fmt}" in r.headers.get("Content-Disposition", ""), f"tên tệp tải về có đuôi .{fmt}")
        ok(Image.open(io.BytesIO(r.data)).size == (300, 200), f"{fmt.upper()} đúng kích thước")
    ok(goi("export", sid, format="gif").status_code == 400, "định dạng xuất không hợp lệ bị từ chối")


@ca("TC21", "Xuất ảnh trong suốt sang JPG")
def tc21():
    img = Image.new("RGBA", (60, 60), (255, 0, 0, 0))
    ImageDraw.Draw(img).rectangle((30, 30, 59, 59), fill=(10, 20, 200, 255))
    sid, _ = tai_png(img)
    _, jpg = xuat(sid, "jpg")
    p = jpg.getpixel((5, 5))
    ok(jpg.mode == "RGB" and min(p) >= 250, f"vùng trong suốt thành nền trắng {p}")
    q = jpg.getpixel((50, 50))
    ok(q[2] > 150 and q[0] < 80, "vùng không trong suốt giữ màu")


@ca("TC22", "Chất lượng xuất thấp cho tệp nhỏ hơn")
def tc22():
    sid, _ = tai_png(anh_mau(800, 600))
    for fmt in ("jpg", "webp"):
        thap, cao = len(goi("export", sid, format=fmt, quality=10).data), len(goi("export", sid, format=fmt, quality=95).data)
        ok(thap < cao, f"{fmt.upper()}: chất lượng 10 = {thap // 1024} KB < chất lượng 95 = {cao // 1024} KB")
    ok(len(goi("export", sid, format="jpg", quality=9999).data) > 0, "chất lượng quá lớn được giới hạn về 100")


@ca("TC23", "Phiên hết hạn hoặc không tồn tại")
def tc23():
    sid_cu, _ = tai_png(anh_mau(50, 50))
    photolite.STORE[sid_cu]["t"] = time.time() - photolite.TTL - 60     # giả lập quá một giờ không dùng
    sid_moi, _ = tai_png(anh_mau(50, 50))                                # lần tải mới kích hoạt dọn phiên
    ok(sid_cu not in photolite.STORE, "phiên quá hạn bị dọn khi có yêu cầu tải ảnh mới")
    for path in ("state", "op", "adjust", "undo", "redo", "reset", "export"):
        r = goi(path, sid_cu, type="flip", dir="h", format="png")
        ok(r.status_code == 404, f"/api/{path} trên phiên cũ trả 404")
    ok(goi("state", "ma-khong-ton-tai").status_code == 404, "mã phiên lạ trả 404")
    ok(goi("state", sid_moi).status_code == 200, "phiên mới vẫn dùng bình thường")


# --------------------------------------------------------------- đo hiệu năng
def multipart(data, ten, mime):
    bd = "----photolite"
    body = (f"--{bd}\r\nContent-Disposition: form-data; name=\"file\"; filename=\"{ten}\"\r\nContent-Type: {mime}\r\n\r\n").encode() + data + f"\r\n--{bd}--\r\n".encode()
    return body, {"Content-Type": "multipart/form-data; boundary=" + bd}


def do_hieu_nang(lap_lai):
    from werkzeug.serving import make_server
    srv = make_server("127.0.0.1", 0, photolite.app, threaded=True)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    port = srv.server_port

    def req(path, body=None, headers=None, json_body=None):
        c = http.client.HTTPConnection("127.0.0.1", port, timeout=120)
        if json_body is not None:
            body, headers = json.dumps(json_body), {"Content-Type": "application/json"}
        t0 = time.perf_counter()
        c.request("POST", "/api/" + path, body, headers or {})
        r = c.getresponse(); raw = r.read()
        dt = (time.perf_counter() - t0) * 1000
        c.close()
        if r.status != 200:
            raise RuntimeError(f"{path}: {r.status} {raw[:100]!r}")
        return dt, raw

    kq = {}
    for nhan, (w, h) in {"trung_binh": (1920, 1080), "lon": (4096, 3072)}.items():
        jpg = luu(anh_mau(w, h), "JPEG", quality=88)
        t = {k: [] for k in ("upload", "resize", "rotate", "brightness", "sepia", "undo", "export_png", "export_jpg")}
        kich_thuoc = {}
        for _ in range(lap_lai):
            body, hd = multipart(jpg, "anh.jpg", "image/jpeg")
            dt, raw = req("upload", body, hd); t["upload"].append(dt)
            js = json.loads(raw); sid = js["id"]
            kich_thuoc["preview_upload_kb"] = len(raw) / 1024
            t["resize"].append(req("op", json_body={"id": sid, "type": "resize", "width": w // 2, "height": h // 2})[0])
            t["undo"].append(req("undo", json_body={"id": sid})[0])
            t["rotate"].append(req("op", json_body={"id": sid, "type": "rotate", "angle": 15})[0])
            req("undo", json_body={"id": sid})
            t["brightness"].append(req("adjust", json_body={"id": sid, "brightness": 30, "filter": "none"})[0])
            t["sepia"].append(req("adjust", json_body={"id": sid, "filter": "sepia"})[0])
            req("adjust", json_body={"id": sid, "filter": "none"})
            dt, raw = req("export", json_body={"id": sid, "format": "png"}); t["export_png"].append(dt); kich_thuoc["png_mb"] = len(raw) / 1024 / 1024
            dt, raw = req("export", json_body={"id": sid, "format": "jpg", "quality": 90}); t["export_jpg"].append(dt); kich_thuoc["jpg_mb"] = len(raw) / 1024 / 1024
        kq[nhan] = {"kich_thuoc": f"{w}x{h}", "tep_goc_mb": len(jpg) / 1024 / 1024, "lap_lai": lap_lai,
                    "ms": {k: round(statistics.mean(v)) for k, v in t.items()},
                    "min_max": {k: [round(min(v)), round(max(v))] for k, v in t.items()}, "dung_luong": kich_thuoc}
    srv.shutdown()
    return kq


# ------------------------------------------------------------------- chạy
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--bench", action="store_true"); ap.add_argument("--lap", type=int, default=7)
    ap.add_argument("--json")
    a = ap.parse_args()
    for fn in (tc01, tc02, tc03, tc04, tc05, tc06, tc07, tc08, tc09, tc10, tc11, tc12, tc13, tc14, tc15, tc16, tc17, tc20, tc21, tc22, tc23):
        fn()
    tong = dat = 0
    print(f"Python {platform.python_version()} | Flask {flask.__version__ if hasattr(flask,'__version__') else '?'} | Pillow {PIL.__version__} | {platform.system()} {platform.release()}\n")
    for ma, mo_ta, ds in RESULTS:
        d = sum(1 for x, _ in ds if x)
        print(f"{ma} {'ĐẠT' if d == len(ds) else 'KHÔNG ĐẠT'} ({d}/{len(ds)})  {mo_ta}")
        for x, nd in ds:
            if not x:
                print("      ✗", nd)
        tong += len(ds); dat += d
    ca_dat = sum(1 for _, _, ds in RESULTS if all(x for x, _ in ds))
    print(f"\nTổng: {ca_dat}/{len(RESULTS)} ca đạt; {dat}/{tong} phép kiểm tra đạt")
    out = {"moi_truong": {"python": platform.python_version(), "pillow": PIL.__version__, "he_dieu_hanh": f"{platform.system()} {platform.release()}"},
           "ca": [{"ma": m, "mo_ta": t, "dat": all(x for x, _ in ds), "chi_tiet": [{"dat": x, "nd": n} for x, n in ds]} for m, t, ds in RESULTS],
           "tong_ca": len(RESULTS), "ca_dat": ca_dat, "tong_kiem_tra": tong, "kiem_tra_dat": dat}
    if a.bench:
        print("\nĐo thời gian phản hồi (HTTP cục bộ, trung bình của", a.lap, "lần)...")
        out["hieu_nang"] = do_hieu_nang(a.lap)
        for k, v in out["hieu_nang"].items():
            print(k, v["kich_thuoc"], v["ms"], v["dung_luong"])
    if a.json:
        with open(a.json, "w", encoding="utf-8") as f:
            json.dump(out, f, ensure_ascii=False, indent=1)
    sys.exit(0 if dat == tong else 1)


if __name__ == "__main__":
    main()
