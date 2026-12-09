"""Photo clean-up: background removal for product shots, light touch-ups for tags and close-ups.

Product shots get the background removed and are centred on a plain off-white
canvas. Tag, detail and flaw photos are only straightened, brightened and
resized, so buyers see the item exactly as it is.
"""
import io

from PIL import Image, ImageFilter, ImageOps

from . import config

_session = None


def _rembg_session():
    global _session
    if _session is None:
        from rembg import new_session
        _session = new_session("isnet-general-use")
    return _session


def load(data):
    img = Image.open(io.BytesIO(data))
    img = ImageOps.exif_transpose(img)  # fix phone rotation
    return img.convert("RGB")


def to_jpeg(img, quality=90):
    buf = io.BytesIO()
    img.save(buf, "JPEG", quality=quality, optimize=True, progressive=True)
    return buf.getvalue()


def small_copy_for_ai(data, max_side=1024):
    img = load(data)
    img.thumbnail((max_side, max_side))
    return to_jpeg(img, 85)


def _touch_up(img):
    """Gentle, honest improvements: an even brightness lift (same for every colour
    channel, so colours stay true) and a little sharpening. Dim phone photos get
    brightened up to 20%; well-lit photos are barely changed."""
    hist = img.convert("L").histogram()
    total, running, bright_point = sum(hist), 0, 255
    for level in range(255, -1, -1):
        running += hist[level]
        if running >= total * 0.01:   # 99th percentile of brightness
            bright_point = level
            break
    gain = min(1.20, 245 / max(bright_point, 1))
    if gain > 1.01:
        img = img.point(lambda v: min(255, int(v * gain + 0.5)))
    img = img.filter(ImageFilter.UnsharpMask(radius=1.2, percent=60, threshold=3))
    return img


def _fit_on_canvas(cutout_rgba, margin=0.07):
    bg = Image.new("RGB", (config.CANVAS_W, config.CANVAS_H), config.BACKGROUND)
    box = cutout_rgba.getbbox()
    if box:
        cutout_rgba = cutout_rgba.crop(box)
    max_w = int(config.CANVAS_W * (1 - 2 * margin))
    max_h = int(config.CANVAS_H * (1 - 2 * margin))
    scale = min(max_w / cutout_rgba.width, max_h / cutout_rgba.height)
    new_size = (max(1, int(cutout_rgba.width * scale)), max(1, int(cutout_rgba.height * scale)))
    cutout_rgba = cutout_rgba.resize(new_size, Image.LANCZOS)

    # soft contact shadow so the item doesn't look pasted on
    alpha = cutout_rgba.split()[3]
    shadow = Image.new("RGBA", cutout_rgba.size, (0, 0, 0, 0))
    shadow.putalpha(alpha.point(lambda a: int(a * 0.18)))
    shadow = shadow.filter(ImageFilter.GaussianBlur(18))

    x = (config.CANVAS_W - cutout_rgba.width) // 2
    y = (config.CANVAS_H - cutout_rgba.height) // 2
    bg.paste(shadow, (x + 6, y + 14), shadow)
    bg.paste(cutout_rgba, (x, y), cutout_rgba)
    return bg


def _fit_plain(img):
    """Resize a close-up to the same 4:5 frame without cutting anything out."""
    img = ImageOps.fit(img, (config.CANVAS_W, config.CANVAS_H), Image.LANCZOS, centering=(0.5, 0.5)) \
        if abs(img.width / img.height - config.CANVAS_W / config.CANVAS_H) < 0.08 \
        else ImageOps.pad(img, (config.CANVAS_W, config.CANVAS_H), Image.LANCZOS, color=config.BACKGROUND)
    return img


def clean_product_shot(data):
    img = _touch_up(load(data))
    try:
        from rembg import remove
        cutout = remove(img, session=_rembg_session(), post_process_mask=True)
        alpha = cutout.split()[3]
        coverage = sum(alpha.histogram()[128:]) / (alpha.width * alpha.height)
        # If the cut-out kept almost nothing or almost everything, it probably failed
        if 0.04 < coverage < 0.97:
            return to_jpeg(_fit_on_canvas(cutout))
    except Exception as exc:  # keep going with a plain touch-up
        print(f"background removal skipped: {type(exc).__name__}")
    return to_jpeg(_fit_plain(img))


def clean_closeup(data):
    return to_jpeg(_fit_plain(_touch_up(load(data))))


def process(photos, roles, hero_index=0):
    """photos: list of raw bytes. roles: list like ["product", "tag", ...].
    Returns cleaned JPEGs with the best product shot first."""
    order = list(range(len(photos)))
    if 0 <= hero_index < len(photos):
        order.remove(hero_index)
        order.insert(0, hero_index)
    # product shots first, then details, tags, flaws
    rank = {"product": 0, "detail": 1, "tag": 2, "flaw": 3}
    order = [order[0]] + sorted(order[1:], key=lambda i: rank.get(roles[i] if i < len(roles) else "product", 1))

    cleaned = []
    for i in order:
        role = roles[i] if i < len(roles) else "product"
        cleaned.append(clean_product_shot(photos[i]) if role == "product" else clean_closeup(photos[i]))
    return cleaned
