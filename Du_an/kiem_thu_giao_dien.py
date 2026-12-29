"""Kiểm thử giao diện PhotoLite bằng trình duyệt tự động (Playwright) và chụp ảnh minh họa.

Yêu cầu thêm (chỉ để kiểm thử, không cần khi chạy ứng dụng):
    py -m pip install playwright
    py -m playwright install chromium
Chạy:
    py kiem_thu_giao_dien.py            # kết quả in ra màn hình, ảnh chụp lưu ở thư mục anh_chup/
"""
import json, os, platform, sys, tempfile, threading
from PIL import Image, ImageDraw, ImageFont
from playwright.sync_api import sync_playwright
from werkzeug.serving import make_server

import app as photolite

THU_MUC = os.path.join(os.path.dirname(os.path.abspath(__file__)), "anh_chup")
os.makedirs(THU_MUC, exist_ok=True)
KET_QUA = []


def kiem(ma, noi_dung, dieu_kien):
    KET_QUA.append((ma, noi_dung, bool(dieu_kien)))
    print(("  ĐẠT   " if dieu_kien else "  LỖI   ") + f"{ma}: {noi_dung}")


def tao_anh_phong_canh(duong_dan, w=1600, h=1067):
    """Ảnh mẫu tự vẽ (bầu trời, mặt trời, núi, biển) để chụp màn hình minh họa."""
    img = Image.new("RGB", (w, h))
    d = ImageDraw.Draw(img)
    for y in range(h):
        t = y / h
        d.line([(0, y), (w, y)], fill=(int(255 - 120 * t), int(170 - 40 * t), int(110 + 90 * t)))
    d.ellipse((w * 0.62, h * 0.12, w * 0.78, h * 0.12 + w * 0.16), fill=(255, 238, 190))
    d.polygon([(0, h * 0.62), (w * 0.18, h * 0.34), (w * 0.34, h * 0.55), (w * 0.52, h * 0.28), (w * 0.74, h * 0.58), (w * 0.9, h * 0.42), (w, h * 0.6), (w, h), (0, h)], fill=(70, 80, 110))
    d.polygon([(0, h * 0.74), (w * 0.25, h * 0.58), (w * 0.5, h * 0.72), (w * 0.8, h * 0.6), (w, h * 0.7), (w, h), (0, h)], fill=(40, 60, 70))
    d.rectangle((0, h * 0.82, w, h), fill=(30, 90, 140))
    for i in range(26):
        y = h * 0.84 + i * h * 0.006
        d.line([(w * (0.05 + (i * 37 % 60) / 100), y), (w * (0.15 + (i * 37 % 60) / 100), y)], fill=(180, 210, 235), width=3)
    img.save(duong_dan)


def main():
    tam = tempfile.mkdtemp()
    anh1, anh2 = os.path.join(tam, "phong_canh.png"), os.path.join(tam, "anh_thu_hai.png")
    tao_anh_phong_canh(anh1)
    Image.new("RGB", (640, 900), (200, 80, 90)).save(anh2)

    srv = make_server("127.0.0.1", 0, photolite.app, threaded=True)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    url = f"http://127.0.0.1:{srv.server_port}/"

    with sync_playwright() as p:
        br = p.chromium.launch()
        print("Trình duyệt: Chromium", br.version, "|", platform.system(), platform.release())
        ctx = br.new_context(viewport={"width": 1440, "height": 900}, device_scale_factor=1)
        pg = ctx.new_page()
        loi_console = []
        pg.on("pageerror", lambda e: loi_console.append(str(e)))
        pg.goto(url)
        pg.screenshot(path=os.path.join(THU_MUC, "hinh_0_trang_trong.png"))

        # ---- tải ảnh thứ nhất
        pg.set_input_files("#file", anh1)
        pg.wait_for_function("document.querySelector('#img').naturalWidth > 0")
        pg.wait_for_timeout(400)
        kiem("TC01", "tải ảnh bằng hộp thoại chọn tệp, hiển thị tên tệp và kích thước", pg.inner_text("#fname") == "phong_canh.png" and "1600 × 1067" in pg.inner_text("#info"))
        pg.screenshot(path=os.path.join(THU_MUC, "hinh_4_1_giao_dien_chinh.png"))

        # ---- TC07: khóa tỷ lệ khi nhập kích thước
        pg.fill("#rw", "800")
        pg.dispatch_event("#rw", "input")
        rh = int(pg.input_value("#rh"))
        kiem("TC07", f"nhập chiều rộng 800 với khóa tỷ lệ → chiều cao tự tính {rh} (kỳ vọng 534 = 800 × 1067 / 1600 làm tròn)", rh == 534)
        pg.click("#doResize"); pg.wait_for_timeout(500)
        kiem("TC07", "áp dụng đổi kích thước, thanh trạng thái hiển thị 800 × 534", "800 × 534" in pg.inner_text("#info"))
        pg.click("#undo"); pg.wait_for_timeout(400)

        # ---- TC09: kéo chọn vùng cắt theo tỷ lệ 1:1
        pg.click("#cropMode")
        pg.select_option("#ratio", "1")
        b = pg.locator("#img").bounding_box()
        x0, y0 = b["x"] + b["width"] * 0.25, b["y"] + b["height"] * 0.2
        pg.mouse.move(x0, y0); pg.mouse.down(); pg.mouse.move(x0 + b["width"] * 0.25, y0 + b["height"] * 0.2, steps=6)
        pg.mouse.move(x0 + b["width"] * 0.4, y0 + b["height"] * 0.3, steps=6); pg.mouse.up()
        c = pg.locator("#crop").bounding_box()
        kiem("TC09", f"khung chọn vùng cắt hiển thị đúng tỷ lệ 1:1 ({c['width']:.0f} × {c['height']:.0f} px màn hình)", abs(c["width"] - c["height"]) <= 2)
        pg.screenshot(path=os.path.join(THU_MUC, "hinh_4_2_bien_doi_cat.png"))
        pg.click("#doCrop"); pg.wait_for_timeout(500)
        w, h = [int(s) for s in pg.inner_text("#info").replace("px", "").split("×")]
        kiem("TC09", f"áp dụng cắt, ảnh còn {w} × {h} px (tỷ lệ gần 1:1)", abs(w - h) <= 2 and w < 1600)
        pg.once("dialog", lambda dlg: dlg.accept())
        pg.click("#reset"); pg.wait_for_timeout(500)
        kiem("TC17", "nút Đặt lại đưa ảnh về 1600 × 1067", "1600 × 1067" in pg.inner_text("#info"))

        # ---- TC12: trì hoãn gửi yêu cầu khi kéo thanh trượt
        pg.click("#rail button[data-tab=t2]")
        dem = []
        pg.on("request", lambda r: dem.append(r.url) if r.url.endswith("/api/adjust") else None)
        pg.evaluate("""async () => { const s = document.querySelector('#brightness');
            for (let i = 1; i <= 30; i++) { s.value = i; s.dispatchEvent(new Event('input', {bubbles: true})); await new Promise(r => setTimeout(r, 10)); } }""")
        pg.wait_for_timeout(700)
        kiem("TC12", f"kéo thanh trượt 30 bước liên tiếp chỉ gửi {len(dem)} yêu cầu /api/adjust", len(dem) == 1)
        kiem("TC12", "ô hiển thị giá trị cập nhật theo thanh trượt (30)", pg.inner_text("label[for=brightness] output").strip() == "30")
        pg.fill("#brightness", "20"); pg.dispatch_event("#brightness", "input")
        pg.locator("[data-f=sepia]").click(); pg.wait_for_timeout(600)
        kiem("TC13", "chọn bộ lọc Sepia: thẻ bộ lọc được đánh dấu đang chọn", "on" in (pg.get_attribute("[data-f=sepia]", "class") or ""))
        pg.screenshot(path=os.path.join(THU_MUC, "hinh_4_3_dieu_chinh_bo_loc.png"))

        # ---- TC18: thu phóng và so sánh
        pg.click("#rail button[data-tab=t1]")
        w0 = pg.locator("#img").bounding_box()["width"]
        pg.click("#zi"); pg.click("#zi"); pg.wait_for_timeout(200)
        w1 = pg.locator("#img").bounding_box()["width"]
        kiem("TC18", f"phóng to hai lần: nhãn {pg.inner_text('#zl')}, chiều rộng ảnh hiển thị {w0:.0f} → {w1:.0f} px", pg.inner_text("#zl") == "156%" and w1 > w0 * 1.5)
        pg.click("#zf"); pg.wait_for_timeout(200)
        kiem("TC18", "nút Vừa khung trả mức thu phóng về 100%", pg.inner_text("#zl") == "100%")
        truoc = pg.evaluate("fetch('/api/state',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({id:sid})}).then(r=>r.json()).then(d=>JSON.stringify([d.width,d.height,d.params]))")
        anh_sua = pg.locator("#workspace").screenshot()
        pg.hover("#compare"); pg.mouse.down(); pg.wait_for_timeout(300)
        src_goc = pg.get_attribute("#img", "src")
        anh_goc = pg.locator("#workspace").screenshot()
        nhan = pg.inner_text("#compare")
        pg.mouse.up(); pg.wait_for_timeout(300)
        src_sau = pg.get_attribute("#img", "src")
        sau = pg.evaluate("fetch('/api/state',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({id:sid})}).then(r=>r.json()).then(d=>JSON.stringify([d.width,d.height,d.params]))")
        kiem("TC18", f"giữ nút So sánh hiển thị ảnh gốc (nhãn “{nhan}”), thả ra quay lại ảnh đã chỉnh", src_goc != src_sau and "So sánh" in pg.inner_text("#compare"))
        kiem("TC18", "thu phóng và so sánh không làm thay đổi dữ liệu trên máy chủ", truoc == sau)
        # ghép ảnh trước/sau cho Hình 4.4
        a, g = Image.open(__import__("io").BytesIO(anh_goc)), Image.open(__import__("io").BytesIO(anh_sua))
        hh = max(a.height, g.height)
        gh = Image.new("RGB", (a.width + g.width + 30, hh + 46), (255, 255, 255))
        gh.paste(a, (0, 46)); gh.paste(g, (a.width + 30, 46))
        dr = ImageDraw.Draw(gh)
        try:
            ft = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 26)
        except Exception:
            ft = ImageFont.load_default()
        dr.text((a.width // 2 - 70, 8), "Ảnh gốc", fill=(0, 0, 0), font=ft); dr.text((a.width + 30 + g.width // 2 - 110, 8), "Sau khi chỉnh sửa", fill=(0, 0, 0), font=ft)
        gh.save(os.path.join(THU_MUC, "hinh_4_4_so_sanh.png"))

        # ---- thẻ Xuất ảnh
        pg.click("#rail button[data-tab=t3]"); pg.select_option("#fmt", "jpg"); pg.fill("#q", "75"); pg.dispatch_event("#q", "input")
        kiem("TC20", "thẻ Xuất ảnh hiển thị thông tin “" + pg.inner_text("#outinfo") + "”", pg.inner_text("#outinfo").startswith("JPG · 75%"))
        pg.screenshot(path=os.path.join(THU_MUC, "hinh_4_5_xuat_anh.png"))
        with pg.expect_download() as dl:
            pg.click("#savePanel")
        tep = dl.value
        kiem("TC20", f"bấm Tải ảnh về máy tải được tệp “{tep.suggested_filename}”", tep.suggested_filename == "phong_canh_edited.jpg")

        # ---- TC19: nhiều ảnh trong cùng phiên
        pg.set_input_files("#file", anh2); pg.wait_for_timeout(600)
        so_anh = pg.locator("#strip .th").count()
        kiem("TC19", f"mở ảnh thứ hai: dải ảnh có {so_anh} ảnh, tên hiển thị “{pg.inner_text('#fname')}”", so_anh == 2 and pg.inner_text("#fname") == "anh_thu_hai.png" and "640 × 900" in pg.inner_text("#info"))
        pg.locator("#strip .th").nth(0).click(); pg.wait_for_timeout(600)
        kiem("TC19", "chọn lại ảnh thứ nhất: tên và kích thước chuyển đúng", pg.inner_text("#fname") == "phong_canh.png" and "1600 × 1067" in pg.inner_text("#info"))
        pg.screenshot(path=os.path.join(THU_MUC, "hinh_4_6_nhieu_anh.png"))

        # ---- hiển thị theo kích thước màn hình
        for ten, (vw, vh) in {"may_tinh_bang": (1024, 768), "dien_thoai": (390, 844)}.items():
            ctx2 = br.new_context(viewport={"width": vw, "height": vh}, device_scale_factor=1)
            p2 = ctx2.new_page(); p2.goto(url)
            p2.set_input_files("#file", anh1); p2.wait_for_function("document.querySelector('#img').naturalWidth > 0"); p2.wait_for_timeout(400)
            tran = p2.evaluate("document.documentElement.scrollWidth > window.innerWidth + 1")
            kiem("TC24", f"màn hình {vw}×{vh}: không bị tràn ngang, ảnh hiển thị được", not tran and p2.evaluate("document.querySelector('#img').naturalWidth") > 0)
            p2.screenshot(path=os.path.join(THU_MUC, f"hinh_4_7_{ten}.png"), full_page=False)
            ctx2.close()
        kiem("JS", "không có lỗi JavaScript phát sinh trong suốt phiên kiểm thử", not loi_console)
        br.close()
    srv.shutdown()
    dat = sum(1 for *_, d in KET_QUA if d)
    print(f"\nTổng: {dat}/{len(KET_QUA)} kiểm tra giao diện đạt")
    sys.exit(0 if dat == len(KET_QUA) else 1)


if __name__ == "__main__":
    main()
