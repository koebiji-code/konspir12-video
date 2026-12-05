# Konspir12 — inti mesin render video panjang 16:9 (1920x1080, 30 fps)
import os, math, json
import numpy as np
import skia

HERE = os.path.dirname(os.path.abspath(__file__))
W, H, FPS = 1920, 1080, 30
F = lambda n: skia.Typeface.MakeFromFile(os.path.join(HERE, 'fonts', n))
TF_ANTON = F('Anton-Regular.ttf'); TF_BLACK = F('InterDisplay-Black.otf'); TF_SEMI = F('InterDisplay-SemiBold.otf')
TF_MED = F('Inter-Medium.otf'); TF_MONO = F('DejaVuSansMono-Bold.ttf'); TF_SERIF = F('DejaVuSerif-Bold.ttf')
INK = '#0B0B0E'; PAPER = '#EDE6D6'; WHITE = '#F5F2EA'; GREY = '#9A9AA3'
ACCENTS = {'red': '#FF3B3B', 'amber': '#FFC23D', 'cyan': '#58C8F0', 'green': '#7CF29A', 'magenta': '#FF3FD8', 'mint': '#7CF2D0'}
SAMP = skia.SamplingOptions(skia.FilterMode.kLinear, skia.MipmapMode.kLinear)
SERIES = 'FAKTA ATAU KONSPIRASI?'

def C(h, a=255):
    h = h.lstrip('#'); return skia.ColorSetARGB(int(max(0, min(255, a))), int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16))
def clamp(x, a=0.0, b=1.0): return max(a, min(b, x))
def prog(t, a, b): return clamp((t - a) / (b - a)) if b > a else float(t >= a)
def eo(x): return 1 - (1 - x) ** 3
def eio(x): return 4 * x ** 3 if x < 0.5 else 1 - (-2 * x + 2) ** 3 / 2
def eback(x, s=1.7):
    x -= 1; return 1 + (s + 1) * x ** 3 + s * x ** 2

def paint(col, style=None, sw=None, blur=None):
    p = skia.Paint(Color=col, AntiAlias=True)
    if style == 'stroke': p.setStyle(skia.Paint.kStroke_Style); p.setStrokeWidth(sw or 2)
    if blur and blur > 0.05: p.setMaskFilter(skia.MaskFilter.MakeBlur(skia.kNormal_BlurStyle, blur))
    return p

def font(tf, size):
    f = skia.Font(tf, size); f.setSubpixel(True); f.setEdging(skia.Font.Edging.kAntiAlias); return f
def tw(text, tf, size, track=0): return font(tf, size).measureText(text) + track * size * max(0, len(text) - 1)
def fit(text, tf, maxw, maxsize, track=0):
    s = maxsize
    while tw(text, tf, s, track) > maxw and s > 12: s -= 2
    return s

def draw_text(c, text, tf, size, x, y, col, align='c', track=0, shadow=True, alpha=1.0):
    f = font(tf, size); w = tw(text, tf, size, track)
    x0 = x - w / 2 if align == 'c' else (x - w if align == 'r' else x)
    def _d(p, dy=0):
        if track == 0: c.drawString(text, x0, y + dy, f, p)
        else:
            cx = x0
            for ch in text: c.drawString(ch, cx, y + dy, f, p); cx += f.measureText(ch) + track * size
    if shadow: _d(paint(C('#000000', 150 * alpha), blur=size * 0.06), size * 0.03)
    _d(paint(skia.ColorSetA(col, int(skia.ColorGetA(col) * alpha))))
    return w

def reveal(c, text, tf, size, x, y, col, p, align='c', track=0, shadow=True):
    if p <= 0: return
    c.save(); c.clipRect(skia.Rect(0, y - size * 1.05, W, y + size * 0.3))
    draw_text(c, text, tf, size, x, y + (1 - eo(p)) * size * 1.15, col, align, track, shadow, alpha=min(1, p * 2.5)); c.restore()

def pop(c, text, tf, size, x, y, col, p, align='c', track=0):
    if p <= 0: return
    s = 0.6 + 0.4 * eback(clamp(p)); ax = x if align == 'c' else (x + tw(text, tf, size) / 2 if align == 'l' else x - tw(text, tf, size) / 2)
    c.save(); c.translate(ax, y - size * 0.35); c.scale(s, s); c.translate(-ax, -(y - size * 0.35))
    draw_text(c, text, tf, size, x, y, col, align, track, alpha=min(1, p * 3)); c.restore()

def chip(c, text, x, y, p, bg='#FFC23D', fg=INK, size=34, align='c'):
    if p <= 0: return
    e = eo(p); w = tw(text, TF_BLACK, size, 0.08) + 48; h = size + 30
    if align == 'l': x = x + w / 2
    c.save(); c.translate(x, y)
    rr = skia.RRect.MakeRectXY(skia.Rect(-w / 2, -h / 2, -w / 2 + w * e, h / 2), h / 2, h / 2)
    c.drawRRect(rr, paint(C(bg))); c.clipRRect(rr, True)
    draw_text(c, text, TF_BLACK, size, 0, size * 0.36, C(fg), 'c', 0.08, shadow=False, alpha=prog(p, 0.3, 1)); c.restore()

def stamp(c, text, cx, cy, p, col='#FF3B3B', size=130, rot=-7, maxw=1100):
    if p <= 0: return
    size = min(size, fit(text, TF_ANTON, maxw, size, 0.04))
    s = 1.6 - 0.6 * eo(clamp(p)); a = min(1, p * 3)
    c.save(); c.translate(cx, cy); c.rotate(rot); c.scale(s, s)
    w = tw(text, TF_ANTON, size, 0.04) + 70; h = size * 1.28
    c.drawRoundRect(skia.Rect(-w / 2, -h / 2, w / 2, h / 2), 16, 16, paint(C(col, 255 * a), style='stroke', sw=12))
    draw_text(c, text, TF_ANTON, size, 0, size * 0.36, C(col), track=0.04, shadow=False, alpha=a); c.restore()

def vignette(c, s=150):
    sh = skia.GradientShader.MakeRadial((W / 2, H / 2), W * 0.62, [C('#000000', 0), C('#000000', 0), C('#000000', s)], [0, 0.5, 1.0])
    p = skia.Paint(); p.setShader(sh); c.drawRect(skia.Rect(0, 0, W, H), p)

def grad(c, top, bot):
    sh = skia.GradientShader.MakeLinear([(0, 0), (0, H)], [C(top), C(bot)])
    p = skia.Paint(); p.setShader(sh); c.drawRect(skia.Rect(0, 0, W, H), p)

def stars(c, t, n=140, seed=9, drift=6):
    rr = np.random.default_rng(seed)
    for i in range(n):
        x, y = rr.uniform(0, W), rr.uniform(0, H); k = 0.5 + 0.5 * math.sin(t * 2 + i)
        x = (x + t * drift * rr.uniform(0.5, 1.5)) % W
        c.drawCircle(x, y, rr.uniform(1, 2.6), paint(C(WHITE, 40 + 110 * k)))

def gridlines(c, t, col='#FFFFFF', a=14, step=80):
    p = paint(C(col, a), style='stroke', sw=1.5); off = (t * 12) % step
    for x in np.arange(-step + off, W + step, step): c.drawLine(x, 0, x, H, p)
    for y in np.arange(-step + off, H + step, step): c.drawLine(0, y, W, y, p)

def scanlines(c, a=20):
    p = paint(C('#000000', a))
    for y in range(0, H, 6): c.drawRect(skia.Rect(0, y, W, y + 2), p)

def particles(c, t, col, n=40, seed=4):
    rr = np.random.default_rng(seed)
    for i in range(n):
        x = rr.uniform(0, W); y0 = rr.uniform(0, H); sp = rr.uniform(10, 40)
        y = (y0 - t * sp) % H; r = rr.uniform(2, 6)
        c.drawCircle(x, y, r, paint(C(col, int(rr.uniform(20, 70))), blur=r))

BGS = {
    'dark': lambda c, t, acc: (grad(c, '#15151B', '#060608'), gridlines(c, t, a=10)),
    'stars': lambda c, t, acc: (grad(c, '#060A16', '#010205'), stars(c, t)),
    'grid': lambda c, t, acc: (grad(c, '#0C1418', '#040708'), gridlines(c, t, acc, 22)),
    'paper': lambda c, t, acc: grad(c, '#ECE6D8', '#D8D0BE'),
    'red': lambda c, t, acc: (grad(c, '#1C0A0C', '#070203'), particles(c, t, '#FF3B3B')),
    'blue': lambda c, t, acc: (grad(c, '#0A1A2C', '#03070D'), particles(c, t, '#58C8F0')),
    'green': lambda c, t, acc: (grad(c, '#0A1A12', '#020604'), gridlines(c, t, '#7CF29A', 16)),
    'amber': lambda c, t, acc: (grad(c, '#1C150A', '#070503'), particles(c, t, '#FFC23D')),
}

def glitch(c, t, amt):
    if amt <= 0: return
    rr = np.random.default_rng(int(t * 30))
    for i in range(int(6 * amt) + 1):
        y = rr.uniform(0, H); h = rr.uniform(6, 40)
        c.drawRect(skia.Rect(0, y, W, y + h), paint(skia.ColorSetARGB(int(60 * amt), *[int(v) for v in rr.integers(0, 255, 3)])))

# ---------- gambar ----------
_IMG = {}
def img(path):
    if path not in _IMG: _IMG[path] = skia.Image.open(path)
    return _IMG[path]

def cover(c, im, z=1.0, fx=0.5, fy=0.5, blur=0, alpha=255, dst=None, gray=False):
    dst = dst or skia.Rect(0, 0, W, H)
    iw, ih = im.width(), im.height(); dw, dh = dst.width(), dst.height()
    s = max(dw / iw, dh / ih) * z; sw, sh_ = dw / s, dh / s
    sx = (iw - sw) * fx; sy = (ih - sh_) * fy
    p = skia.Paint(AntiAlias=True); p.setAlphaf(alpha / 255)
    if blur: p.setImageFilter(skia.ImageFilters.Blur(blur, blur))
    if gray: p.setColorFilter(skia.ColorFilters.Matrix([0.3, 0.59, 0.11, 0, 0] * 3 + [0, 0, 0, 1, 0]))
    c.drawImageRect(im, skia.Rect(sx, sy, sx + sw, sy + sh_), dst, SAMP, p)

def photo_card(c, im, cx, cy, w, h, p, rot=0, kb=0.0, label=None, gray=False):
    if p <= 0: return
    e = eback(clamp(p), 1.3)
    c.save(); c.translate(cx, cy); c.rotate(rot); s = 0.78 + 0.22 * e; c.scale(s, s); c.translate(0, (1 - eo(clamp(p))) * 200)
    pad = 18; fr = skia.Rect(-w / 2 - pad, -h / 2 - pad, w / 2 + pad, h / 2 + pad + (60 if label else 0))
    c.drawRect(fr.makeOffset(10, 18), paint(C('#000000', 160), blur=24)); c.drawRect(fr, paint(C(PAPER)))
    cover(c, im, 1 + kb, 0.5, 0.5, dst=skia.Rect(-w / 2, -h / 2, w / 2, h / 2), gray=gray)
    if label: draw_text(c, label, TF_MONO, fit(label, TF_MONO, w, 30), 0, h / 2 + pad + 40, C(INK), shadow=False)
    c.save(); c.translate(0, -h / 2 - pad); c.rotate(-4); c.drawRect(skia.Rect(-80, -20, 80, 20), paint(C('#F3E3A0', 200))); c.restore()
    c.restore()

def document(c, x, y, w, h, t, title, p, rot=0, redact=(1, 3, 4, 7), line_t0=None, seed=3):
    if p <= 0: return
    c.save(); c.translate(x + w / 2, y + h / 2); c.rotate(rot); c.translate(-(x + w / 2), -(y + h / 2)); c.translate(0, (1 - eo(clamp(p))) * 400)
    c.drawRect(skia.Rect(x, y, x + w, y + h).makeOffset(12, 20), paint(C('#000000', 150), blur=26)); c.drawRect(skia.Rect(x, y, x + w, y + h), paint(C(PAPER)))
    if title: draw_text(c, title, TF_MONO, fit(title, TF_MONO, w - 100, 34), x + 50, y + 80, C(INK), 'l', shadow=False)
    rr = np.random.default_rng(seed)
    for i in range(12):
        ly = y + 140 + i * 50
        if ly > y + h - 50: break
        lw = (w - 100) * rr.uniform(0.55, 1.0)
        pr = 1.0 if line_t0 is None else eo(prog(t, line_t0 + i * 0.06, line_t0 + i * 0.06 + 0.3))
        c.drawRect(skia.Rect(x + 50, ly - (24 if i in redact else 10), x + 50 + lw * pr, ly + (10 if i in redact else 0)), paint(C(INK) if i in redact else C('#3A3428', 170)))
    c.restore()

def typewriter(c, text, x, y, size, col, t, t0, cps=26, tf=None, align='l'):
    tf = tf or TF_MONO; n = int(max(0, t - t0) * cps)
    if n <= 0: return
    s = text[:n]; draw_text(c, s, tf, size, x, y, col, align, shadow=False)

# ---------- globe ----------
LAND = []
for f_ in json.load(open(os.path.join(HERE, 'data', 'land-110m.json')))['features']:
    g = f_['geometry']; ps = [g['coordinates']] if g['type'] == 'Polygon' else g['coordinates']
    for poly in ps: LAND.append(np.radians(np.array(poly[0])))
def _mask():
    MW, MH = 2048, 1024; s = skia.Surface(MW, MH); cc = s.getCanvas(); cc.clear(skia.ColorBLACK); pw = paint(skia.ColorWHITE)
    for ring in LAND:
        lon = np.degrees(np.unwrap(ring[:, 0])); lat = np.degrees(ring[:, 1])
        for off in (-MW, 0, MW):
            path = skia.Path(); xs = (lon + 180) / 360 * MW + off; ys = (90 - lat) / 180 * MH
            path.moveTo(xs[0], ys[0])
            for a, b in zip(xs[1:], ys[1:]): path.lineTo(a, b)
            path.close(); cc.drawPath(path, pw)
    return s.makeImageSnapshot().toarray(colorType=skia.kRGBA_8888_ColorType)[..., 0].astype(np.float32) / 255
LANDMASK = None
def globe(c, cx, cy, r, lon0, lat0, glow=True):
    global LANDMASK
    if LANDMASK is None: LANDMASK = _mask()
    if glow: c.drawCircle(cx, cy, r * 1.08, paint(C('#58C8F0', 70), blur=r * 0.12))
    n = int(2 * r) + 2; yy, xx = np.mgrid[0:n, 0:n].astype(np.float32)
    x = (xx - n / 2) / r; y = -(yy - n / 2) / r; rr2 = x * x + y * y; inside = rr2 < 1; z = np.sqrt(np.clip(1 - rr2, 0, 1))
    p0 = math.radians(lat0); l0 = math.radians(lon0)
    lat = np.arcsin(np.clip(y * math.cos(p0) + z * math.sin(p0), -1, 1)); lon = l0 + np.arctan2(x, z * math.cos(p0) - y * math.sin(p0))
    MH, MW = LANDMASK.shape
    u = (((np.degrees(lon) + 180) % 360) / 360 * (MW - 1)).astype(np.int32); v = ((90 - np.degrees(lat)) / 180 * (MH - 1)).astype(np.int32)
    land = LANDMASK[v, u][..., None]
    sea = np.array([6, 34, 58], np.float32) + (np.array([16, 92, 140], np.float32) - np.array([6, 34, 58], np.float32)) * z[..., None]
    polar = (np.abs(np.degrees(lat)) > 66)[..., None]
    col = sea * (1 - land) + np.where(polar, np.array([225, 240, 245], np.float32), np.array([62, 155, 106], np.float32)) * land
    col = np.clip(col * np.clip(0.35 + 0.75 * (x * -0.45 + y * 0.5 + z * 0.75), 0.15, 1.15)[..., None], 0, 255)
    a = np.dstack([col, (np.clip((1 - np.sqrt(rr2)) * r / 1.5, 0, 1) * 255)[..., None]]).astype(np.uint8); a[~inside] = 0
    im = skia.Image.fromarray(np.ascontiguousarray(a), colorType=skia.kRGBA_8888_ColorType, alphaType=skia.kUnpremul_AlphaType)
    c.drawImage(im, cx - n / 2, cy - n / 2, SAMP)
    c.drawCircle(cx, cy, r, paint(C('#BDEBFF', 90), style='stroke', sw=3))

def globe_point(cx, cy, r, lon0, lat0, lon, lat):
    p0 = math.radians(lat0); l = math.radians(lon - lon0); la = math.radians(lat)
    x = math.cos(la) * math.sin(l); y = math.cos(p0) * math.sin(la) - math.sin(p0) * math.cos(la) * math.cos(l)
    z = math.sin(p0) * math.sin(la) + math.cos(p0) * math.cos(la) * math.cos(l)
    return cx + x * r, cy - y * r, z > 0

# ---------- karakter (maskot) ----------
CHAR_DIR = os.path.join(HERE, 'karakter')
CHARS = ['BIASA', 'BERTANYA', 'IDE', 'KAGET', 'MARAH', 'NGASIH_TAHU', 'YES']
def char_img(name):
    name = name.upper().replace(' ', '_')
    if name not in CHARS: name = 'BIASA'
    return img(os.path.join(CHAR_DIR, name + '.png'))

def draw_char(c, name, cx, base_y, h, t, enter=1.0, talk=0.0, flip=False, swap_p=1.0):
    """karakter berdiri dengan dasar di base_y; enter 0..1 = muncul dari bawah; talk 0..1 = energi suara"""
    if enter <= 0: return
    im = char_img(name); s = h / im.height(); w = im.width() * s
    e = eback(clamp(enter), 1.4)
    breathe = 1 + 0.012 * math.sin(t * 2.2) + 0.03 * talk
    sway = 1.2 * math.sin(t * 1.3) + 2.5 * talk * math.sin(t * 18)
    bounce = (1 - eback(clamp(swap_p), 2.2)) * 0.12
    c.save(); c.translate(cx, base_y + (1 - e) * h * 0.9); c.rotate(sway)
    c.scale((-1 if flip else 1) * (1 + bounce), breathe * (1 - bounce * 0.6))
    c.drawRect(skia.Rect(-w * 0.35, -14, w * 0.35, 10), paint(C('#000000', 70), blur=14))
    c.drawImageRect(im, skia.Rect(0, 0, im.width(), im.height()), skia.Rect(-w / 2, -h, w / 2, 0), SAMP, skia.Paint(AntiAlias=True))
    c.restore()

# ---------- grain ----------
_rng = np.random.default_rng(5); GRAIN = []
for i in range(4):
    n = _rng.integers(0, 255, (H // 2, W // 2), dtype=np.uint8); a = np.zeros((H // 2, W // 2, 4), np.uint8)
    a[..., 0] = n; a[..., 1] = n; a[..., 2] = n; a[..., 3] = 4
    GRAIN.append(skia.Image.fromarray(a, colorType=skia.kRGBA_8888_ColorType))
