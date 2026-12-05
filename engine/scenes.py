# Template adegan + intro/outro + penyusun timeline dari plan.json
import re, math
from core import *

INTRO = 4.5      # detik sebelum VO dimulai
OUTRO = 8.0      # detik end card setelah VO selesai
GAP_END = 0.6

def norm(s): return re.findall(r"[a-z0-9]+", s.lower())

# ---------------- resolusi isyarat (cue) ----------------
class Timeline:
    def __init__(self, words, vo_dur):
        self.w = words                     # [(kata, a, b)] waktu VO
        self.tok = [x[0] for x in words]
        self.vo_dur = vo_dur
        self.dur = math.ceil(INTRO + vo_dur + GAP_END + OUTRO)
    def vt(self, sec): return INTRO + sec
    def find(self, phrase, start_idx=0):
        p = norm(phrase)
        if not p: raise ValueError('cue kosong')
        for i in range(start_idx, len(self.tok) - len(p) + 1):
            if self.tok[i:i + len(p)] == p: return i
        raise KeyError(phrase)
    def at(self, idx, end=False): return self.vt(self.w[idx][2] if end else self.w[idx][1])

def resolve(plan, tl):
    """isi waktu (detik video) ke setiap adegan & elemennya; lempar error yang jelas bila cue tidak ditemukan"""
    errors = []; cursor = 0; scenes = []
    for k, sc in enumerate(plan['scenes']):
        sc = dict(sc)
        try:
            i0 = tl.find(sc['start'], cursor); cursor = i0; sc['_i0'] = i0; sc['t0'] = tl.at(i0) - 0.25
        except KeyError as e:
            errors.append(f"adegan {k} ({sc.get('type')}): start '{sc.get('start')}' tidak ditemukan setelah kata ke-{cursor}"); continue
        def cue(key_obj, field='cue', end=False):
            ph = key_obj.get(field)
            if ph is None: return None
            try: return tl.at(tl.find(ph, sc['_i0']), end)
            except KeyError: errors.append(f"adegan {k}: cue '{ph}' tidak ditemukan"); return sc['t0'] + 0.3
        for ln in sc.get('lines', []): ln['t'] = cue(ln) if ln.get('cue') else sc['t0'] + 0.3
        for it in sc.get('items', []): it['t'] = cue(it) if it.get('cue') else sc['t0'] + 0.3
        for cc in sc.get('char_cues', []): cc['t'] = cue(cc)
        if sc.get('cue'): sc['tc'] = cue(sc)
        if sc.get('cue_end'): sc['tce'] = cue(sc, 'cue_end', end=True)
        if isinstance(sc.get('stamp'), dict) and sc['stamp'].get('cue'): sc['stamp']['t'] = cue(sc['stamp'])
        scenes.append(sc)
    scenes.sort(key=lambda s: s['t0'])
    if scenes: scenes[0]['t0'] = min(scenes[0]['t0'], INTRO)
    for a, b in zip(scenes, scenes[1:]): a['t1'] = b['t0']
    if scenes: scenes[-1]['t1'] = INTRO + tl.vo_dur + GAP_END
    return scenes, errors

# ---------------- tata letak ----------------
STYLE = {  # (font, ukuran maks, warna-kunci)
    'kicker': (TF_SEMI, 40, 'grey'), 'body': (TF_BLACK, 58, 'white'), 'title': (TF_ANTON, 120, 'white'),
    'accent': (TF_ANTON, 120, 'acc'), 'big': (TF_ANTON, 190, 'acc'), 'small': (TF_MED, 34, 'grey'), 'mono': (TF_MONO, 40, 'acc')}
GAPS = {'kicker': 70, 'body': 80, 'title': 135, 'accent': 135, 'big': 200, 'small': 52, 'mono': 64}

def col_of(key, acc, dark_text=False):
    if key == 'acc': return C(acc)
    if key == 'grey': return C('#55504A' if dark_text else GREY)
    return C(INK if dark_text else WHITE)

def draw_lines(c, t, lines, cx, cy, maxw, acc, align='c', dark=False):
    if not lines: return
    hs = [GAPS.get(l.get('style', 'body'), 80) for l in lines]; tot = sum(hs)
    y = cy - tot / 2
    for l, h in zip(lines, hs):
        st = l.get('style', 'body'); tf, mx, ck = STYLE.get(st, STYLE['body'])
        size = fit(l['text'], tf, maxw, mx); y += h
        p = prog(t, l['t'], l['t'] + 0.35); x = cx if align == 'c' else cx - maxw / 2
        if st in ('big', 'accent'): pop(c, l['text'], tf, size, x, y - h * 0.18, col_of(ck, acc, dark), p, align)
        else: reveal(c, l['text'], tf, size, x, y - h * 0.18, col_of(ck, acc, dark), p, align, shadow=not dark)

# ---------------- latar ----------------
def background(c, t, sc, acc, job):
    if sc.get('image') and sc.get('bg', 'image') == 'image':
        im = img(job.path(sc['image'])); z = 1.15 + 0.1 * prog(t, sc['t0'], sc['t1'])
        cover(c, im, z, 0.5, 0.5, blur=26); c.drawRect(skia.Rect(0, 0, W, H), paint(C(INK, 170)))
    else:
        BGS.get(sc.get('bg', 'dark'), BGS['dark'])(c, t, acc)

# ---------------- adegan ----------------
def area(sc):
    """kolom konten: dengan karakter di kanan -> konten di kiri"""
    if sc.get('_char_on'): return 780, 1260
    return 960, 1600

def sc_hook(c, t, sc, acc, job):
    if sc.get('image'):
        im = img(job.path(sc['image'])); cover(c, im, 1.05 + 0.15 * eio(prog(t, sc['t0'], sc['t1'])), 0.5, 0.45)
        sh = skia.GradientShader.MakeLinear([(0, 0), (0, H)], [C(INK, 200), C(INK, 60), C(INK, 230)], [0, 0.45, 1])
        p = skia.Paint(); p.setShader(sh); c.drawRect(skia.Rect(0, 0, W, H), p)
    else: background(c, t, sc, acc, job)
    scanlines(c, 16)
    cx, mw = area(sc); draw_lines(c, t, [dict(l, style=('body' if l.get('style') == 'kicker' else l.get('style', 'body'))) for l in sc.get('lines', [])], cx, H / 2 + 40, mw, acc)
    chip(c, SERIES, 80, 90, prog(t, sc['t0'], sc['t0'] + 0.5), size=28, align='l')

def sc_chapter(c, t, sc, acc, job):
    grad(c, '#0E0E12', '#040405'); gridlines(c, t, acc, 12)
    p = prog(t, sc['t0'], sc['t0'] + 0.5)
    c.drawRect(skia.Rect(0, H / 2 + 120, W * eo(p), H / 2 + 126), paint(C(acc, 200)))
    cx, mw = area(sc)
    num = sc.get('number', '')
    if num: pop(c, f'BAB {num}', TF_ANTON, 90, cx, H / 2 - 120, C(acc), p)
    ttl = sc.get('title', '')
    if ttl: reveal(c, ttl, TF_ANTON, fit(ttl, TF_ANTON, mw, 150), cx, H / 2 + 80, C(WHITE), prog(t, sc['t0'] + 0.15, sc['t0'] + 0.55))
    draw_lines(c, t, sc.get('lines', []), cx, H / 2 + 260, mw, acc)

def sc_text(c, t, sc, acc, job):
    background(c, t, sc, acc, job); cx, mw = area(sc)
    draw_lines(c, t, sc.get('lines', []), cx, H / 2, mw, acc, dark=sc.get('bg') == 'paper')

def sc_image(c, t, sc, acc, job):
    background(c, t, sc, acc, job)
    im = img(job.path(sc['image'])); iw, ih = im.width(), im.height()
    boxw, boxh = 760, 620; s = min(boxw / iw, boxh / ih); w, h = iw * s, ih * s
    photo_card(c, im, 1380, H / 2 - 10, w, h, prog(t, sc['t0'], sc['t0'] + 0.6), rot=-2, kb=0.06 * prog(t, sc['t0'], sc['t1']), label=sc.get('caption'), gray=sc.get('gray', False))
    draw_lines(c, t, sc.get('lines', []), 520, H / 2, 820, acc)

def sc_image_full(c, t, sc, acc, job):
    im = img(job.path(sc['image'])); cover(c, im, 1.0 + 0.12 * eio(prog(t, sc['t0'], sc['t1'])), sc.get('fx', 0.5), sc.get('fy', 0.5))
    sh = skia.GradientShader.MakeLinear([(0, 0), (W, 0)], [C(INK, 235), C(INK, 120), C(INK, 0)], [0, 0.45, 0.8])
    p = skia.Paint(); p.setShader(sh); c.drawRect(skia.Rect(0, 0, W, H), p)
    draw_lines(c, t, sc.get('lines', []), 560, H / 2, 900, acc)
    if sc.get('caption'): draw_text(c, sc['caption'], TF_MED, 24, W - 40, H - 36, C(WHITE, 160), 'r', shadow=True)

def sc_counter(c, t, sc, acc, job):
    background(c, t, sc, acc, job); cx, mw = area(sc)
    a, b = sc.get('from', 0), sc.get('to', 100); t0 = sc.get('tc', sc['t0'] + 0.3); t1 = sc.get('tce', t0 + 1.5)
    if t >= t0 - 0.05:
        v = a + (b - a) * eo(prog(t, t0, t1)); s = f"{sc.get('prefix', '')}{int(round(v)):,}{sc.get('suffix', '')}".replace(',', '.')
        size = fit(s, TF_ANTON, mw - 120, 280); bump = 1 + 0.06 * math.sin(min(1, max(0, (t - t1) / 0.25)) * math.pi)
        c.save(); c.translate(cx, H / 2 - 60); c.scale(bump, bump); c.translate(-cx, -(H / 2 - 60))
        draw_text(c, s, TF_ANTON, size, cx, H / 2 - 20, C(acc), alpha=prog(t, t0 - 0.05, t0 + 0.2)); c.restore()
    draw_lines(c, t, sc.get('lines', []), cx, H / 2 + 230, mw, acc)

def sc_document(c, t, sc, acc, job):
    background(c, t, sc, acc, job)
    document(c, 1010, 150, 760, 800, t, sc.get('doc_title', 'DOKUMEN RAHASIA'), prog(t, sc['t0'], sc['t0'] + 0.5), rot=2, line_t0=sc['t0'] + 0.3)
    st = sc.get('stamp')
    if isinstance(st, dict): stamp(c, st['text'], 1390, 560, prog(t, st['t'], st['t'] + 0.3), col=ACCENTS.get(st.get('color', 'red'), '#FF3B3B'), size=110, rot=-14, maxw=700)
    draw_lines(c, t, sc.get('lines', []), 500, H / 2, 820, acc)
    draw_text(c, 'ilustrasi', TF_MED, 22, W - 30, H - 26, C(WHITE, 110), 'r', shadow=False)

def sc_timeline(c, t, sc, acc, job):
    background(c, t, sc, acc, job); cx, mw = area(sc)
    items = sc.get('items', []); x0, x1 = cx - mw / 2 + 40, cx + mw / 2 - 40; y = H / 2 + 120
    pl = eio(prog(t, sc['t0'], items[-1]['t'] + 0.4 if items else sc['t0'] + 1))
    c.drawLine(x0, y, x0 + (x1 - x0) * pl, y, paint(C(WHITE, 160), style='stroke', sw=5))
    for k, it in enumerate(items):
        x = x0 + (x1 - x0) * (k / max(1, len(items) - 1)); p = prog(t, it['t'], it['t'] + 0.3)
        if p <= 0: continue
        c.drawCircle(x, y, 18 * eback(p), paint(C(acc)))
        lab = it['text']; draw_text(c, lab, TF_ANTON, fit(lab, TF_ANTON, (x1 - x0) / max(1, len(items)) - 10, 70), x, y - 50, C(WHITE), alpha=p)
        if it.get('sub'): draw_text(c, it['sub'], TF_SEMI, fit(it['sub'], TF_SEMI, (x1 - x0) / max(1, len(items)) - 10, 32), x, y + 70, C(GREY), alpha=p, shadow=False)
    draw_lines(c, t, sc.get('lines', []), cx, H / 2 - 220, mw, acc)

def sc_list(c, t, sc, acc, job):
    background(c, t, sc, acc, job); cx, mw = area(sc)
    lines = sc.get('lines', []); draw_lines(c, t, lines, cx, 200, mw, acc)
    items = sc.get('items', []); n = len(items); y0 = H / 2 - (n - 1) * 70 + 60
    for k, it in enumerate(items):
        p = prog(t, it['t'], it['t'] + 0.35)
        if p <= 0: continue
        y = y0 + k * 140; x = cx - mw / 2 + 60
        c.save(); c.translate((1 - eo(p)) * -80, 0)
        c.drawRoundRect(skia.Rect(x - 10, y - 60, x + 90, y + 40), 18, 18, paint(C(acc, int(255 * min(1, p * 2)))))
        draw_text(c, str(k + 1), TF_ANTON, 70, x + 40, y + 14, C(INK), shadow=False, alpha=min(1, p * 2))
        draw_text(c, it['text'], TF_BLACK, fit(it['text'], TF_BLACK, mw - 180, 60), x + 130, y + 10, C(WHITE), 'l', alpha=min(1, p * 2))
        c.restore()

def sc_globe(c, t, sc, acc, job):
    grad(c, '#060A16', '#010205'); stars(c, t)
    lon, lat = sc.get('lon', 0), sc.get('lat', 0); tc = sc.get('tc', sc['t0'] + 0.6)
    k = eio(prog(t, sc['t0'], tc)); l0 = lon - 70 * (1 - k) + 3 * math.sin(t * 0.3); la0 = lat * 0.6 * k + 10 * (1 - k)
    gx, gy, r = 1400, H / 2, 400; globe(c, gx, gy, r, l0, la0)
    px, py, vis = globe_point(gx, gy, r, l0, la0, lon, lat); pp = prog(t, tc, tc + 0.35)
    if vis and pp > 0:
        for j in range(2):
            q = ((t - tc) * 0.8 + j * 0.5) % 1
            c.drawCircle(px, py, 10 + 60 * q, paint(C(acc, 200 * (1 - q)), style='stroke', sw=4))
        c.drawCircle(px, py, 12 * eback(pp), paint(C(acc)))
        if sc.get('label'): chip(c, sc['label'], px, py - 60, pp, bg=acc, fg=INK, size=30)
    draw_lines(c, t, sc.get('lines', []), 520, H / 2, 820, acc)

def sc_quote(c, t, sc, acc, job):
    background(c, t, sc, acc, job); cx, mw = area(sc)
    q = sc.get('quote', ''); words = q.split(); lines = []; cur = ''
    size = 64
    for w_ in words:
        if tw((cur + ' ' + w_).strip(), TF_SERIF, size) > mw - 120: lines.append(cur); cur = w_
        else: cur = (cur + ' ' + w_).strip()
    if cur: lines.append(cur)
    t0 = sc.get('tc', sc['t0'] + 0.3); total = len(q); y = H / 2 - len(lines) * 45; shown = int(max(0, t - t0) * 30)
    draw_text(c, '“', TF_SERIF, 220, cx - mw / 2 + 60, y - 10, C(acc, 160), 'l', shadow=False)
    for ln in lines:
        k = min(len(ln), shown); shown -= len(ln) + 1
        if k > 0: draw_text(c, ln[:k], TF_SERIF, size, cx, y + 60, C(WHITE), 'c')
        y += 90
    if sc.get('by'): draw_text(c, '— ' + sc['by'], TF_SEMI, 38, cx, y + 70, C(GREY), alpha=prog(t, t0 + total / 30, t0 + total / 30 + 0.4))

def sc_stamp(c, t, sc, acc, job):
    if sc.get('image'): background(c, t, dict(sc, bg='image'), acc, job)
    else: background(c, t, sc, acc, job)
    cx, mw = area(sc); draw_lines(c, t, sc.get('lines', []), cx, H / 2 - 200, mw, acc)
    st = sc.get('stamp', {})
    if st: stamp(c, st.get('text', ''), cx, H / 2 + 150, prog(t, st.get('t', sc['t0'] + 0.5), st.get('t', sc['t0'] + 0.5) + 0.3), col=ACCENTS.get(st.get('color', 'red'), '#FF3B3B'), size=170, maxw=mw - 260)

def sc_versus(c, t, sc, acc, job):
    background(c, t, sc, acc, job); cx, mw = area(sc)
    draw_lines(c, t, sc.get('lines', []), cx, 210, mw, acc)
    items = sc.get('items', [])[:2]
    for k, it in enumerate(items):
        p = prog(t, it['t'], it['t'] + 0.35)
        if p <= 0: continue
        x = cx + (k - 0.5) * (mw / 2); colr = ACCENTS.get(it.get('color', 'cyan' if k == 0 else 'red'))
        e = eback(p); c.save(); c.translate(x, H / 2 + 80); c.scale(e, e)
        c.drawRoundRect(skia.Rect(-mw / 4 + 30, -230, mw / 4 - 30, 230), 30, 30, paint(C('#11131A', 235)))
        c.drawRoundRect(skia.Rect(-mw / 4 + 30, -230, mw / 4 - 30, 230), 30, 30, paint(C(colr), style='stroke', sw=5))
        draw_text(c, it['text'], TF_ANTON, fit(it['text'], TF_ANTON, mw / 2 - 120, 110), 0, 40, C(colr), shadow=False)
        if it.get('sub'): draw_text(c, it['sub'], TF_SEMI, fit(it['sub'], TF_SEMI, mw / 2 - 120, 34), 0, 130, C(WHITE), shadow=False)
        c.restore()
    if len(items) == 2 and prog(t, items[1]['t'], items[1]['t'] + 0.3) > 0:
        draw_text(c, 'VS', TF_ANTON, 90, cx, H / 2 + 110, C(WHITE), alpha=prog(t, items[1]['t'], items[1]['t'] + 0.3))

SCENES = {'hook': sc_hook, 'chapter': sc_chapter, 'text': sc_text, 'image': sc_image, 'image_full': sc_image_full, 'counter': sc_counter,
          'document': sc_document, 'timeline': sc_timeline, 'list': sc_list, 'globe': sc_globe, 'quote': sc_quote, 'stamp': sc_stamp, 'versus': sc_versus}
CHAR_DEFAULT = {'hook': False, 'chapter': True, 'text': True, 'image': False, 'image_full': False, 'counter': True, 'document': False,
                'timeline': True, 'list': True, 'globe': False, 'quote': True, 'stamp': True, 'versus': True}
ACC_CYCLE = ['amber', 'red', 'cyan', 'green', 'amber', 'magenta', 'red', 'cyan']
TRANS_CYCLE = ['wipe_l', 'zoom', 'glitch', 'up', 'wipe_r', 'zoom']

# ---------------- intro & outro ----------------
def intro(c, t, job, talk):
    grad(c, '#0D0D12', '#040405'); gridlines(c, t, '#FFC23D', 12); particles(c, t, '#FFC23D')
    p = prog(t, 0.1, 0.6)
    draw_char(c, 'NGASIH_TAHU', 520, H + 40, 860, t, enter=prog(t, 0.0, 0.7), talk=0.2 * (0.5 + 0.5 * math.sin(t * 6)))
    pop(c, 'KONSPIR12', TF_ANTON, 190, 1280, 420, C(WHITE), p)
    chip(c, SERIES, 1280, 520, prog(t, 0.5, 1.0), size=34)
    ttl = job.plan.get('title', '')
    if ttl:
        words = ttl.upper().split(); l1, l2 = ttl.upper(), ''
        if tw(l1, TF_ANTON, 96) > 1000:
            half = len(words) // 2; l1, l2 = ' '.join(words[:half]), ' '.join(words[half:])
        reveal(c, l1, TF_ANTON, fit(l1, TF_ANTON, 1000, 96), 1280, 690, C('#FFC23D'), prog(t, 1.1, 1.5))
        if l2: reveal(c, l2, TF_ANTON, fit(l2, TF_ANTON, 1000, 96), 1280, 800, C('#FFC23D'), prog(t, 1.35, 1.75))
    out = prog(t, INTRO - 0.35, INTRO)
    if out > 0: c.drawRect(skia.Rect(0, 0, W, H), paint(C(INK, 255 * out)))
    vignette(c, 150)

def outro(c, t, t0, job):
    lt = t - t0
    grad(c, '#120A1C', '#050308'); particles(c, t, '#FFC23D', 50)
    inp = prog(t, t0, t0 + 0.4)
    draw_char(c, 'YES', 380, H + 30, 820, t, enter=prog(t, t0 + 0.1, t0 + 0.8), talk=0.15)
    pop(c, 'TERIMA KASIH SUDAH MENONTON!', TF_ANTON, fit('TERIMA KASIH SUDAH MENONTON!', TF_ANTON, 1100, 80), 1200, 170, C(WHITE), prog(t, t0 + 0.2, t0 + 0.6))
    # tombol subscribe generik
    bp = prog(t, t0 + 0.8, t0 + 1.2)
    if bp > 0:
        clicked = lt > 2.2; s = eback(bp) * (0.92 if 2.05 < lt < 2.2 else 1)
        c.save(); c.translate(1200, 330); c.scale(s, s)
        c.drawRoundRect(skia.Rect(-280, -62, 280, 62), 62, 62, paint(C('#3A3A44') if clicked else C('#FF3B3B')))
        draw_text(c, 'SUBSCRIBED ✓' if clicked else 'SUBSCRIBE', TF_BLACK, 58, 0, 21, C(WHITE), shadow=False); c.restore()
        cp = prog(t, t0 + 1.5, t0 + 2.05)
        if cp > 0 and lt < 2.8:
            x = 1200 + 420 - 260 * eo(cp); y = 330 + 200 - 180 * eo(cp)
            cur = skia.Path(); cur.moveTo(x, y); cur.lineTo(x, y + 64); cur.lineTo(x + 16, y + 50); cur.lineTo(x + 31, y + 78); cur.lineTo(x + 42, y + 72); cur.lineTo(x + 27, y + 44); cur.lineTo(x + 50, y + 44); cur.close()
            c.drawPath(cur, paint(C(WHITE))); c.drawPath(cur, paint(C(INK), style='stroke', sw=3))
        if clicked:
            rp = prog(t, t0 + 2.2, t0 + 2.8); c.drawCircle(1200, 330, 100 + 300 * rp, paint(C(WHITE, 110 * (1 - rp)), style='stroke', sw=6))
    for k, lab in enumerate(['LIKE', 'KOMENTAR', 'SHARE']):
        pk = prog(t, t0 + 2.6 + k * 0.25, t0 + 3.0 + k * 0.25)
        chip(c, lab, 960 + k * 250, 470, pk, bg='#FFC23D', fg=INK, size=36)
    # ruang end screen YouTube (2 video)
    for k in range(2):
        pk = prog(t, t0 + 1.0 + k * 0.2, t0 + 1.5 + k * 0.2)
        if pk <= 0: continue
        x0 = 800 + k * 560; c.drawRoundRect(skia.Rect(x0, 600, x0 + 500, 881), 18, 18, paint(C('#FFFFFF', int(40 * pk)), style='stroke', sw=4))
        draw_text(c, 'VIDEO BERIKUTNYA', TF_SEMI, 32, x0 + 250, 750, C(WHITE, int(140 * pk)), shadow=False)
    draw_text(c, 'Dunia menyimpan lebih banyak misteri dari yang kamu tahu.', TF_MED, 30, 1200, 960, C(WHITE, 170), alpha=prog(t, t0 + 3.5, t0 + 4.2), shadow=False)
    src = job.plan.get('sources')
    if src: draw_text(c, 'Sumber: ' + src, TF_MED, 22, 1200, 1030, C(WHITE, 120), alpha=prog(t, t0 + 1, t0 + 1.6), shadow=False)
    if inp < 1: c.drawRect(skia.Rect(0, 0, W, H), paint(C(INK, 255 * (1 - inp))))
