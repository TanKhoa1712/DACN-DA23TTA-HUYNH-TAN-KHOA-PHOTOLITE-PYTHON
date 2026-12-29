"""Backend Flask + Pillow cho ứng dụng Web chỉnh sửa hình ảnh trực tuyến."""
import base64, io, os, threading, time, uuid
from flask import Flask, request, jsonify, send_file, send_from_directory
from PIL import Image, ImageOps, ImageEnhance, ImageFilter

Image.MAX_IMAGE_PIXELS = 50_000_000
app = Flask(__name__, static_folder="static", static_url_path="/static")
app.config["MAX_CONTENT_LENGTH"] = 20 * 1024 * 1024  # 20 MB
STORE, LOCK = {}, threading.Lock()
TTL, PREVIEW_MAX, MAX_HISTORY, MAX_SIDE = 3600, 1400, 5, 4096
DEFAULT = {"brightness": 0, "contrast": 0, "saturation": 0, "sharpness": 0, "blur": 0, "filter": "none"}
RANGES = {"brightness": (-100, 100), "contrast": (-100, 100), "saturation": (-100, 100), "sharpness": (0, 100), "blur": (0, 100)}
FORMATS = {"png": ("PNG", "image/png"), "jpg": ("JPEG", "image/jpeg"), "webp": ("WEBP", "image/webp")}


def err(msg, code=400):
    return jsonify(error=msg), code


def cleanup():
    now = time.time()
    with LOCK:
        for k in [k for k, v in STORE.items() if now - v["t"] > TTL]:
            del STORE[k]


def set_base(st, img):
    st["base"] = img
    small = img.copy()
    small.thumbnail((PREVIEW_MAX, PREVIEW_MAX), Image.LANCZOS)
    st["small"] = small


def adjust(img, p):
    """Sáng / tương phản / bão hòa / làm nét / làm mờ / bộ lọc (giữ alpha nếu có)."""
    alpha = img.getchannel("A") if img.mode == "RGBA" else None
    rgb = img.convert("RGB")
    if p["brightness"]:
        rgb = ImageEnhance.Brightness(rgb).enhance(1 + p["brightness"] / 100)
    if p["contrast"]:
        rgb = ImageEnhance.Contrast(rgb).enhance(1 + p["contrast"] / 100)
    if p["saturation"]:
        rgb = ImageEnhance.Color(rgb).enhance(1 + p["saturation"] / 100)
    if p["sharpness"]:
        rgb = ImageEnhance.Sharpness(rgb).enhance(1 + p["sharpness"] / 25)
    if p["blur"]:  # bán kính tính theo tỉ lệ ảnh để xem trước và xuất ảnh giống nhau
        rgb = rgb.filter(ImageFilter.GaussianBlur(p["blur"] * max(rgb.size) / 1000))
    f = p["filter"]
    if f == "gray":
        rgb = ImageOps.grayscale(rgb).convert("RGB")
    elif f == "sepia":
        rgb = ImageOps.colorize(ImageOps.grayscale(rgb), "#1a0f05", "#fdf0d5", mid="#8a6a45")
    elif f == "invert":
        rgb = ImageOps.invert(rgb)
    elif f == "auto":
        rgb = ImageOps.autocontrast(rgb, cutoff=1)
    if alpha:
        rgb.putalpha(alpha)
    return rgb


def reply(st):
    prev = adjust(st["small"], st["params"])
    buf = io.BytesIO()
    if prev.mode == "RGBA":
        prev.save(buf, "PNG"); mime = "image/png"
    else:
        prev.save(buf, "JPEG", quality=90); mime = "image/jpeg"
    w, h = st["base"].size
    return jsonify(preview=f"data:{mime};base64," + base64.b64encode(buf.getvalue()).decode(),
                   width=w, height=h, can_undo=bool(st["history"]), can_redo=bool(st["future"]), params=st["params"])


def state():
    d = request.get_json(silent=True) or {}
    st = STORE.get(d.get("id") or "")
    if st:
        st["t"] = time.time()
    return st, d


@app.route("/")
def index():
    return send_from_directory("static", "index.html")


@app.post("/api/upload")
def upload():
    cleanup()
    f = request.files.get("file")
    if not f:
        return err("Chưa chọn tệp hình ảnh.")
    try:
        img = Image.open(f.stream)
        if img.format not in ("PNG", "JPEG", "WEBP", "BMP", "GIF"):
            return err("Định dạng không được hỗ trợ (PNG, JPG, WEBP, BMP, GIF).")
        img = ImageOps.exif_transpose(img)
        img = img.convert("RGBA" if "A" in img.getbands() or img.mode == "P" and "transparency" in img.info else "RGB")
        img.thumbnail((MAX_SIDE, MAX_SIDE), Image.LANCZOS)  # giới hạn cạnh dài để tiết kiệm RAM
    except Exception:
        return err("Tệp không phải hình ảnh hợp lệ hoặc quá lớn.")
    sid = uuid.uuid4().hex
    st = {"t": time.time(), "history": [], "future": [], "orig": img.copy(), "name": os.path.splitext(f.filename or "image")[0],
          "params": dict(DEFAULT)}
    set_base(st, img)
    with LOCK:
        STORE[sid] = st
    res = reply(st).get_json()
    res["id"] = sid
    return jsonify(res)


@app.post("/api/op")
def op():
    st, d = state()
    if not st:
        return err("Phiên làm việc đã hết hạn, hãy tải ảnh lại.", 404)
    img, t = st["base"], d.get("type")
    try:
        if t == "resize":
            w, h = int(d["width"]), int(d["height"])
            if not (1 <= w <= MAX_SIDE and 1 <= h <= MAX_SIDE):
                return err(f"Kích thước phải từ 1 đến {MAX_SIDE}px.")
            new = img.resize((w, h), Image.LANCZOS)
        elif t == "crop":
            W, H = img.size
            x, y = int(float(d["x"]) * W), int(float(d["y"]) * H)
            w, h = max(1, int(float(d["w"]) * W)), max(1, int(float(d["h"]) * H))
            x, y = min(max(x, 0), W - 1), min(max(y, 0), H - 1)
            new = img.crop((x, y, min(x + w, W), min(y + h, H)))
        elif t == "rotate":
            ang = float(d["angle"])
            if ang % 90 == 0:
                new = img.rotate(-ang, expand=True)
            else:
                new = img.convert("RGBA").rotate(-ang, expand=True, resample=Image.BICUBIC)
                # cắt bỏ viền trong suốt do xoay sinh ra để ảnh không phình to sau mỗi lần xoay
                box = new.getchannel("A").point(lambda v: 255 if v > 128 else 0).getbbox()
                if box:
                    new = new.crop(box)
        elif t == "flip":
            new = ImageOps.mirror(img) if d.get("dir") == "h" else ImageOps.flip(img)
        else:
            return err("Thao tác không hợp lệ.")
    except (KeyError, ValueError, TypeError):
        return err("Tham số không hợp lệ.")
    st["history"] = (st["history"] + [img])[-MAX_HISTORY:]
    st["future"] = []
    set_base(st, new)
    return reply(st)


@app.post("/api/adjust")
def adjust_route():
    st, d = state()
    if not st:
        return err("Phiên làm việc đã hết hạn.", 404)
    try:
        p = {k: max(lo, min(hi, float(d.get(k, 0)))) for k, (lo, hi) in RANGES.items()}
    except (ValueError, TypeError):
        return err("Tham số không hợp lệ.")
    p["filter"] = d.get("filter") if d.get("filter") in ("none", "gray", "sepia", "invert", "auto") else "none"
    st["params"] = p
    return reply(st)


@app.post("/api/state")
def get_state():
    st, _ = state()
    if not st:
        return err("Phiên làm việc đã hết hạn.", 404)
    return reply(st)


@app.post("/api/undo")
def undo():
    st, _ = state()
    if not st:
        return err("Phiên làm việc đã hết hạn.", 404)
    if st["history"]:
        st["future"] = (st["future"] + [st["base"]])[-MAX_HISTORY:]
        set_base(st, st["history"].pop())
    return reply(st)


@app.post("/api/redo")
def redo():
    st, _ = state()
    if not st:
        return err("Phiên làm việc đã hết hạn.", 404)
    if st["future"]:
        st["history"].append(st["base"])
        set_base(st, st["future"].pop())
    return reply(st)


@app.post("/api/reset")
def reset():
    st, _ = state()
    if not st:
        return err("Phiên làm việc đã hết hạn.", 404)
    st["history"], st["future"] = [], []
    st["params"] = dict(DEFAULT)
    set_base(st, st["orig"].copy())
    return reply(st)


@app.post("/api/export")
def export():
    st, d = state()
    if not st:
        return err("Phiên làm việc đã hết hạn.", 404)
    fmt = d.get("format", "png")
    if fmt not in FORMATS:
        return err("Định dạng xuất không hợp lệ.")
    out = adjust(st["base"], st["params"])
    if fmt == "jpg" and out.mode == "RGBA":
        bg = Image.new("RGB", out.size, "white"); bg.paste(out, mask=out.getchannel("A")); out = bg
    q = max(1, min(100, int(d.get("quality", 90))))
    buf = io.BytesIO()
    out.save(buf, FORMATS[fmt][0], **({"quality": q} if fmt != "png" else {}))
    buf.seek(0)
    return send_file(buf, mimetype=FORMATS[fmt][1], as_attachment=True, download_name=f"{st['name']}_edited.{fmt}")


@app.errorhandler(413)
def too_big(_):
    return err("Tệp quá lớn (tối đa 20MB).", 413)


if __name__ == "__main__":
    app.run(debug=True, use_reloader=False)
