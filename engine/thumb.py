# Thumbnail 1280x720 gaya seri "FAKTA ATAU KONSPIRASI?"
# thumb.json: {"lines": ["5 KONSPIRASI", "YANG NYATA"], "accent_line": 1, "accent": "amber", "char": "KAGET",
#              "image": "gambar/foto.jpg" (opsional), "badge": "TERBUKTI" (opsional), "bg": "red"}
import os
from core import *

TW, TH = 1280, 720

def make(job, spec, out):
    s = skia.Surface(TW, TH); c = s.getCanvas(); c.clear(C(INK))
    acc = ACCENTS.get(spec.get('accent', 'amber'), '#FFC23D')
    if spec.get('image'):
        im = img(job.path(spec['image'])); cover(c, im, 1.05, 0.5, 0.5, dst=skia.Rect(0, 0, TW, TH))
        sh = skia.GradientShader.MakeLinear([(0, 0), (TW, 0)], [C(INK, 245), C(INK, 170), C(INK, 60)], [0, 0.55, 1])
        p = skia.Paint(); p.setShader(sh); c.drawRect(skia.Rect(0, 0, TW, TH), p)
    else:
        bgc = {'red': ('#3A0C10', '#0A0203'), 'blue': ('#0C2540', '#02070D'), 'green': ('#0C3020', '#020604'), 'amber': ('#3A2A0C', '#0A0703')}.get(spec.get('bg', 'red'), ('#2A0C10', '#050203'))
        sh = skia.GradientShader.MakeRadial((TW * 0.35, TH * 0.4), TW * 0.8, [C(bgc[0]), C(bgc[1])])
        p = skia.Paint(); p.setShader(sh); c.drawRect(skia.Rect(0, 0, TW, TH), p)
        for k in range(10):
            c.drawLine(0, 60 + k * 70, TW, 20 + k * 70, paint(C('#FFFFFF', 10), style='stroke', sw=2))
    # sinar di belakang karakter
    c.drawCircle(1020, 420, 330, paint(C(acc, 70), blur=90))
    im = char_img(spec.get('char', 'KAGET')); h = 700; w = im.width() * h / im.height()
    c.drawImageRect(im, skia.Rect(0, 0, im.width(), im.height()), skia.Rect(1020 - w / 2, TH - h + 40, 1020 + w / 2, TH + 40), SAMP, skia.Paint(AntiAlias=True))
    # teks besar dengan outline
    lines = spec.get('lines', [])[:3]; al = spec.get('accent_line', len(lines) - 1)
    y = (205 if spec.get('badge') else 150) + (3 - len(lines)) * 70
    for k, ln in enumerate(lines):
        size = fit(ln, TF_ANTON, 720, 160 if spec.get('badge') else 170); y += size * 0.98
        f = font(TF_ANTON, size)
        st = skia.Paint(Color=C('#000000'), AntiAlias=True); st.setStyle(skia.Paint.kStroke_Style); st.setStrokeWidth(size * 0.12); st.setStrokeJoin(skia.Paint.kRound_Join)
        c.drawString(ln, 50, y, f, paint(C('#000000', 200), blur=18))
        c.drawString(ln, 50, y, f, st)
        c.drawString(ln, 50, y, f, paint(C(acc) if k == al else C(WHITE)))
    if spec.get('badge'):
        c.save(); c.translate(62, 150); c.rotate(-3)
        bw = tw(spec['badge'], TF_ANTON, 60) + 50
        c.drawRoundRect(skia.Rect(-20, -58, bw - 20, 18), 10, 10, paint(C('#FF3B3B')))
        draw_text(c, spec['badge'], TF_ANTON, 60, bw / 2 - 20, 4, C(WHITE), shadow=False); c.restore()
    # chip seri
    cw = tw(SERIES, TF_BLACK, 26, 0.06) + 36
    c.drawRoundRect(skia.Rect(40, 34, 40 + cw, 84), 25, 25, paint(C('#FFC23D'))); draw_text(c, SERIES, TF_BLACK, 26, 40 + cw / 2, 68, C(INK), track=0.06, shadow=False)
    im_out = s.makeImageSnapshot(); im_out.save(out, skia.kPNG)
    if os.path.getsize(out) > 1_900_000:   # batas YouTube 2 MB
        import PIL.Image as I; I.open(out).convert('RGB').save(out.replace('.png', '.jpg'), quality=90); print(out.replace('.png', '.jpg'))
    else: print(out)
