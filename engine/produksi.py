#!/usr/bin/env python3
"""Konspir12 — CLI produksi video panjang.
Pemakaian (dari root repo):
  python3 engine/produksi.py prep     jobs/<id>          # gabung VO -> vo.wav, cek durasi
  python3 engine/produksi.py align    jobs/<id>          # words.json dari naskah.md + vo.wav
  python3 engine/produksi.py words    jobs/<id>          # cetak kata + waktu (untuk menyusun plan.json)
  python3 engine/produksi.py validate jobs/<id>          # cek semua cue plan.json
  python3 engine/produksi.py stills   jobs/<id> 10 65 .. # lembar kontak frame (out/stills.png)
  python3 engine/produksi.py render   jobs/<id> [detik]  # render segmen yang belum ada, berhenti setelah ~detik (default 500)
  python3 engine/produksi.py audio    jobs/<id>          # musik + SFX
  python3 engine/produksi.py final    jobs/<id>          # gabung + mix + encode <=95 MB (jalankan di latar, lihat PANDUAN)
  python3 engine/produksi.py thumb    jobs/<id>          # thumbnail 1280x720 dari thumb.json
  python3 engine/produksi.py status   jobs/<id>
"""
import os, sys, json, math, glob, time, subprocess, wave
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from scenes import *

SEG = 300   # frame per segmen
TARGET_MB = 94

class Job:
    def __init__(self, d):
        self.d = os.path.abspath(d.rstrip('/')); self.out = os.path.join(self.d, 'out'); os.makedirs(self.out, exist_ok=True)
        p = os.path.join(self.d, 'plan.json'); self.plan = json.load(open(p, encoding='utf-8')) if os.path.exists(p) else {'scenes': []}
    def path(self, rel): return rel if os.path.isabs(rel) else os.path.join(self.d, rel)

def sh(cmd): subprocess.run(cmd, shell=True, check=True)
def probe_dur(f): return float(subprocess.run(f"ffprobe -v error -show_entries format=duration -of csv=p=0 '{f}'", shell=True, capture_output=True, text=True).stdout.strip())

# ---------------- prep ----------------
def cmd_prep(job):
    files = sorted(glob.glob(os.path.join(job.d, 'vo', '*')))
    files = [f for f in files if f.lower().rsplit('.', 1)[-1] in ('wav', 'mp3', 'm4a', 'ogg', 'flac', 'aac', 'webm', 'opus')]
    if not files: raise SystemExit('Tidak ada file VO di ' + os.path.join(job.d, 'vo'))
    parts = []
    for k, f in enumerate(files):
        o = os.path.join(job.out, f'part{k:02d}.wav'); sh(f"ffmpeg -loglevel error -y -i '{f}' -ar 48000 -ac 1 '{o}'"); parts.append(o)
    lst = os.path.join(job.out, 'parts.txt'); gap = os.path.join(job.out, 'gap.wav')
    sh(f"ffmpeg -loglevel error -y -f lavfi -i anullsrc=r=48000:cl=mono -t 0.45 '{gap}'")
    with open(lst, 'w') as fh:
        for k, p in enumerate(parts):
            fh.write(f"file '{os.path.abspath(p)}'\n")
            if k < len(parts) - 1: fh.write(f"file '{os.path.abspath(gap)}'\n")
    sh(f"ffmpeg -loglevel error -y -f concat -safe 0 -i '{lst}' -c pcm_s16le '{job.out}/vo.wav'")
    d = probe_dur(f'{job.out}/vo.wav'); total = math.ceil(INTRO + d + GAP_END + OUTRO)
    print(json.dumps({'file_vo': [os.path.basename(f) for f in files], 'durasi_vo': round(d, 2), 'durasi_video': total, 'menit': round(total / 60, 2)}))

def naskah_sections(md):
    """{'HOOK': teks sebelum ## pertama, 'BAB 1': ..., 'PENUTUP': ...} (kunci = judul sebelum '—')."""
    import re
    parts = re.split(r'\n## ', '\n' + md.split('\n', 1)[1] if md.startswith('# ') else '\n' + md)
    out = {'HOOK': parts[0]}
    for p in parts[1:]:
        head, _, body = p.partition('\n'); out[head.split('—')[0].split(' - ')[0].strip().upper()] = body
    return out

def cmd_align(job):
    """Tanpa vo_map.json: naskah.md utuh vs vo.wav.
    Dengan vo_map.json ({"01.wav": {"bagian": ["HOOK"], "awalan": "judul yang dibaca"}, ...}):
    tiap file VO di-align terhadap bagiannya sendiri lalu digabung (jauh lebih akurat; bab yang
    tidak direkam cukup tidak dicantumkan)."""
    import align
    mp = os.path.join(job.d, 'vo_map.json')
    if not os.path.exists(mp):
        print(align.run(os.path.join(job.d, 'naskah.md'), f'{job.out}/vo.wav', f'{job.out}/words.json')); return
    vmap = json.load(open(mp, encoding='utf-8')); secs = naskah_sections(open(os.path.join(job.d, 'naskah.md'), encoding='utf-8').read())
    parts = sorted(glob.glob(f'{job.out}/part*.wav')); names = sorted(vmap)
    if len(parts) != len(names): raise SystemExit(f'vo_map.json punya {len(names)} file, prep menghasilkan {len(parts)} part')
    words, off, rep = [], 0.0, []
    for nm, p in zip(names, parts):
        e = vmap[nm]; txt = '# x\n' + (e.get('awalan', '') + '\n\n' if e.get('awalan') else '') + '\n\n'.join(secs[s.upper()] for s in e['bagian'])
        tmd = f'{job.out}/teks_{nm}.md'; open(tmd, 'w', encoding='utf-8').write(txt)
        r = align.run(tmd, p, f'{job.out}/words_{nm}.json'); w = json.load(open(f'{job.out}/words_{nm}.json'))
        words += [(a, b + off, c + off) for a, b, c in w['words']]; rep.append((nm, f"{r['forced_aligned']}/{r['kalimat']}"))
        off += probe_dur(p) + 0.45
    dur = probe_dur(f'{job.out}/vo.wav')
    json.dump({'duration': dur, 'words': words}, open(f'{job.out}/words.json', 'w'), ensure_ascii=False)
    print({'per_file': rep, 'kata': len(words), 'durasi_vo': round(dur, 2)})

def load_tl(job):
    w = json.load(open(f'{job.out}/words.json')); return Timeline(w['words'], w['duration'])

def cmd_words(job):
    tl = load_tl(job); line = []
    for i, (n, a, b) in enumerate(tl.w):
        line.append(f'{n}@{tl.vt(a):.1f}')
        if len(line) == 14: print(' '.join(line)); line = []
    if line: print(' '.join(line))

def cmd_validate(job):
    tl = load_tl(job); scenes, errors = resolve(job.plan, tl)
    for sc in scenes:
        if sc.get('image') and not os.path.exists(job.path(sc['image'])): errors.append(f"gambar tidak ada: {sc['image']}")
        if sc['type'] not in SCENES: errors.append(f"tipe tidak dikenal: {sc['type']}")
    print(json.dumps({'adegan': len(scenes), 'durasi_video': tl.dur, 'error': errors}, ensure_ascii=False, indent=1))
    return not errors

# ---------------- komposisi frame ----------------
class Comp:
    def __init__(self, job):
        self.job = job; self.tl = load_tl(job); self.scenes, err = resolve(job.plan, self.tl)
        if err: raise SystemExit('plan.json bermasalah:\n' + '\n'.join(err))
        for k, sc in enumerate(self.scenes):
            sc['_acc'] = ACCENTS.get(sc.get('accent'), ACCENTS[ACC_CYCLE[k % len(ACC_CYCLE)]])
            sc['_char_on'] = sc.get('char_pos', 'right' if CHAR_DEFAULT.get(sc['type'], True) else 'none') != 'none'
            sc['_trans'] = sc.get('transition', 'glitch' if sc['type'] == 'chapter' else TRANS_CYCLE[k % len(TRANS_CYCLE)])
        self.vo_end = INTRO + self.tl.vo_dur; self.outro0 = self.vo_end + GAP_END
        self.env = self._envelope()
    def _envelope(self):
        p = f'{self.job.out}/env.npy'
        if os.path.exists(p): return np.load(p)
        w = wave.open(f'{self.job.out}/vo.wav'); sr = w.getframerate(); x = np.frombuffer(w.readframes(w.getnframes()), np.int16).astype(np.float32) / 32768
        hop = sr // FPS; n = len(x) // hop; e = np.array([np.sqrt(np.mean(x[i * hop:(i + 1) * hop] ** 2)) for i in range(n)])
        e = np.convolve(e, np.ones(3) / 3, 'same'); e = np.clip(e / (np.percentile(e, 95) + 1e-6), 0, 1); np.save(p, e); return e
    def talk(self, t):
        i = int((t - INTRO) * FPS); return float(self.env[i]) if 0 <= i < len(self.env) else 0.0
    def draw_scene(self, c, i, t):
        sc = self.scenes[i]; c.save(); SCENES[sc['type']](c, t, sc, sc['_acc'], self.job); c.restore()
    def char_state(self, i, t):
        sc = self.scenes[i]; name = sc.get('char', 'BIASA'); t_sw = sc['t0']
        for cc in sc.get('char_cues', []):
            if cc.get('t') is not None and t >= cc['t']: name = cc['char']; t_sw = cc['t']
        return name, t_sw
    def draw_char_overlay(self, c, i, t):
        sc = self.scenes[i]
        if not sc['_char_on']: return
        prev_on = i > 0 and self.scenes[i - 1]['_char_on']
        enter = 1.0 if prev_on else prog(t, sc['t0'], sc['t0'] + 0.5)
        nxt_on = i + 1 < len(self.scenes) and self.scenes[i + 1]['_char_on']
        if not nxt_on: enter = min(enter, 1 - prog(t, sc['t1'] - 0.35, sc['t1']))
        name, t_sw = self.char_state(i, t)
        flip = sc.get('char_pos') == 'left'; x = 260 if flip else 1650
        draw_char(c, name, x, H + 30, 700, t, enter=enter, talk=self.talk(t), flip=flip, swap_p=prog(t, t_sw, t_sw + 0.3))
    def brand(self, c, t):
        draw_text(c, 'KONSPIR12', TF_ANTON, 30, W - 40, 56, C(WHITE, 120), 'r', shadow=False)
    def frame(self, c, t):
        if t < INTRO: intro(c, t, self.job, 0); return
        if t >= self.outro0: outro(c, t, self.outro0, self.job); return
        idx = max([k for k, s in enumerate(self.scenes) if t >= s['t0']] or [0]); sc = self.scenes[idx]; s0 = sc['t0']
        d = 0.4; mode = sc['_trans']
        if idx > 0 and t < s0 + d:
            p = eio((t - s0) / d); self.draw_scene(c, idx - 1, t); c.save()
            if mode in ('wipe_l', 'wipe_r'):
                x = W * (1 - p) if mode == 'wipe_l' else W * p
                c.clipRect(skia.Rect(x, 0, W, H) if mode == 'wipe_l' else skia.Rect(0, 0, x, H)); c.translate((1 - p) * 200 * (1 if mode == 'wipe_l' else -1), 0)
                self.draw_scene(c, idx, t); c.restore(); c.drawRect(skia.Rect(x - 6, 0, x + 6, H), paint(C(sc['_acc'], 230 * (1 - abs(p - 0.5) * 2))))
            elif mode == 'up':
                y = H * (1 - p); c.clipRect(skia.Rect(0, y, W, H)); c.translate(0, (1 - p) * 200); self.draw_scene(c, idx, t); c.restore()
                c.drawRect(skia.Rect(0, y - 6, W, y + 6), paint(C(sc['_acc'], 230 * (1 - abs(p - 0.5) * 2))))
            elif mode == 'zoom':
                sc_ = 1.2 - 0.2 * p; c.saveLayerAlpha(None, int(255 * p)); c.translate(W / 2, H / 2); c.scale(sc_, sc_); c.translate(-W / 2, -H / 2)
                self.draw_scene(c, idx, t); c.restore(); c.restore()
            else:
                c.restore(); self.draw_scene(c, idx if p > 0.5 else idx - 1, t); off = 1 - abs(p - 0.5) * 2; glitch(c, t, off * 1.5)
                c.drawRect(skia.Rect(0, 0, W, H), paint(C(WHITE, 50 * off)))
        else:
            self.draw_scene(c, idx, t)
        self.draw_char_overlay(c, idx, t)
        self.brand(c, t); vignette(c, 110)
    def render_rgb(self, i):
        t = i / FPS; s = skia.Surface(W, H); c = s.getCanvas(); c.clear(C(INK)); self.frame(c, t)
        return s.makeImageSnapshot().toarray(colorType=skia.kRGBA_8888_ColorType)[..., :3]

def _render_seg(args):
    d, k, a, b = args
    comp = Comp(Job(d)); out = os.path.join(d, 'out', 'seg', f'seg{k:04d}.mp4'); tmp = out + '.tmp.mp4'
    ff = subprocess.Popen(['ffmpeg', '-y', '-loglevel', 'error', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', f'{W}x{H}', '-r', str(FPS), '-i', '-',
                           '-c:v', 'libx264', '-preset', 'veryfast', '-crf', '16', '-pix_fmt', 'yuv420p', tmp], stdin=subprocess.PIPE)
    for i in range(a, b): ff.stdin.write(np.ascontiguousarray(comp.render_rgb(i)).tobytes())
    ff.stdin.close(); ff.wait(); os.replace(tmp, out); return k

def cmd_render(job, budget=500):
    tl = load_tl(job); total = tl.dur * FPS; os.makedirs(f'{job.out}/seg', exist_ok=True)
    todo = [(job.d, k, a, min(total, a + SEG)) for k, a in enumerate(range(0, total, SEG)) if not os.path.exists(f'{job.out}/seg/seg{k:04d}.mp4')]
    print(f'segmen tersisa: {len(todo)} dari {math.ceil(total / SEG)}'); t0 = time.time()
    from multiprocessing import Pool
    with Pool(max(1, os.cpu_count() or 2)) as pool:
        it = pool.imap_unordered(_render_seg, todo)
        for k in it:
            el = time.time() - t0; print(f'  selesai seg {k} ({el:.0f}s)', flush=True)
            if el > budget: pool.terminate(); break
    left = [1 for k, a in enumerate(range(0, total, SEG)) if not os.path.exists(f'{job.out}/seg/seg{k:04d}.mp4')]
    print('SISA', len(left))

def cmd_stills(job, ts):
    import PIL.Image as I
    comp = Comp(job); ims = []
    for t in ts:
        i = int(float(t) * FPS); ims.append(I.fromarray(comp.render_rgb(i)).resize((480, 270)))
    cols = 4; rows = (len(ims) + cols - 1) // cols; shc = I.new('RGB', (cols * 480, rows * 270))
    for k, im in enumerate(ims): shc.paste(im, ((k % cols) * 480, (k // cols) * 270))
    shc.save(f'{job.out}/stills.png'); print(f'{job.out}/stills.png')

# ---------------- audio ----------------
SR = 48000
def cmd_audio(job):
    comp = Comp(job); DUR = comp.tl.dur; N = int(SR * DUR); t = np.arange(N) / SR; rng = np.random.default_rng(7)
    L = np.zeros(N); R = np.zeros(N)
    def env(a, b, fi=1.0, fo=1.0):
        e = np.zeros(N); m = (t >= a) & (t < b); tt = t[m]; e[m] = np.minimum(1, (tt - a) / fi) * np.minimum(1, (b - tt) / fo); return np.clip(e, 0, 1)
    note = lambda n: 440 * 2 ** ((n - 69) / 12)
    chords = [[45, 52, 57, 60], [41, 48, 53, 57], [43, 50, 55, 58], [40, 47, 52, 55]]
    seg = 6.0; k = 0; s0 = 0.0
    while s0 < DUR:
        ch = chords[k % 4]; e = env(s0, min(DUR, s0 + seg + 1.0)); s = np.zeros(N)
        for n_ in ch:
            for dd in (-0.6, 0, 0.6):
                ph = rng.uniform(0, 6.28); f = note(n_) + dd; s += np.sin(2 * np.pi * f * t + ph) + 0.25 * np.sin(4 * np.pi * f * t + ph)
        s = s / (len(ch) * 3) * e * 0.5 * (0.75 + 0.25 * np.sin(2 * np.pi * 0.12 * t)); L += s; R += np.roll(s, 240); k += 1; s0 += seg
    sub = np.sin(2 * np.pi * note(33) * t) * 0.16 * env(0, DUR, 1.5, 2); L += sub; R += sub
    pulse = np.zeros(N); bt = INTRO
    while bt < comp.vo_end:
        for off, g in ((0, 1.0), (0.22, 0.5)):
            st = int((bt + off) * SR); ln = int(0.35 * SR)
            if st + ln < N:
                tt = np.arange(ln) / SR; f = 55 * np.exp(-tt * 6) + 38; pulse[st:st + ln] += g * np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-tt * 9)
        bt += 120 / 92
    L += pulse * 0.25; R += pulse * 0.25
    def add(at, x):
        st = int(at * SR)
        if st < 0 or st >= N: return
        x = x[:N - st]; L[st:st + len(x)] += x; R[st:st + len(x)] += x
    def whoosh(at, amp=1.0):
        ln = int(0.6 * SR); n = rng.standard_normal(ln); tt = np.linspace(0, 1, ln); hp = np.diff(n, prepend=0)
        add(at - 0.3, (n * (1 - tt) * 0.4 + hp * tt * 0.6) * np.sin(np.pi * tt) ** 2 * 0.26 * amp)
    def boom(at, amp=1.0):
        ln = int(2.0 * SR); tt = np.arange(ln) / SR; f = 70 * np.exp(-tt * 3) + 32
        add(at, (np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-tt * 2.4) + rng.standard_normal(ln) * np.exp(-tt * 18) * 0.12) * 0.5 * amp)
    def hit(at, amp=1.0):
        ln = int(0.5 * SR); tt = np.arange(ln) / SR; add(at, (np.sin(2 * np.pi * 110 * tt) * np.exp(-tt * 10) + rng.standard_normal(ln) * np.exp(-tt * 40) * 0.5) * 0.35 * amp)
    def riser(at, d=1.2, amp=1.0):
        ln = int(d * SR); tt = np.linspace(0, 1, ln); f = 200 + 1400 * tt ** 2
        add(at - d, (np.sin(2 * np.pi * np.cumsum(f) / SR) * 0.3 + rng.standard_normal(ln) * 0.25 * tt) * tt ** 2 * 0.22 * amp)
    def typing(at, d):
        for j in range(int(d * 14)):
            ln = int(0.03 * SR); add(at + j / 14, np.diff(rng.standard_normal(ln) * np.exp(-np.arange(ln) / SR * 220), prepend=0) * 0.15)
    def stampsfx(at):
        ln = int(0.3 * SR); tt = np.arange(ln) / SR; add(at, (rng.standard_normal(ln) * np.exp(-tt * 30) * 0.6 + np.sin(2 * np.pi * 80 * tt) * np.exp(-tt * 15)) * 0.4)
    def click(at):
        ln = int(0.05 * SR); add(at, rng.standard_normal(ln) * np.exp(-np.arange(ln) / SR * 120) * 0.45)
    # intro sting
    whoosh(0.4, 1.2); boom(0.6, 1.0); hit(1.1); whoosh(INTRO - 0.2)
    for i, sc in enumerate(comp.scenes):
        if i > 0: whoosh(sc['t0'], 0.8)
        if sc['type'] == 'chapter': riser(sc['t0'], 1.0, 0.8); boom(sc['t0'], 0.8)
        if sc['type'] == 'counter' and sc.get('tc'): riser(sc.get('tce', sc['tc'] + 1.5), 1.2, 0.7); hit(sc.get('tce', sc['tc'] + 1.5))
        if sc['type'] == 'document': typing(sc['t0'] + 0.3, 1.0)
        if isinstance(sc.get('stamp'), dict) and sc['stamp'].get('t'): stampsfx(sc['stamp']['t'])
        for it in sc.get('items', []): click(it['t'])
        for ln in sc.get('lines', []):
            if ln.get('style') in ('big', 'accent') and ln.get('cue'): hit(ln['t'], 0.7)
        for cc in sc.get('char_cues', []):
            if cc.get('t'): click(cc['t'])
    o = comp.outro0; whoosh(o, 1.0); boom(o + 0.2, 0.6); click(o + 2.1); hit(o + 2.2, 0.6)
    for k_ in range(3): click(o + 2.6 + k_ * 0.25)
    mx = max(np.abs(L).max(), np.abs(R).max()); L = L / mx * 0.85; R = R / mx * 0.85
    w = wave.open(f'{job.out}/music.wav', 'wb'); w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR)
    w.writeframes((np.stack([L, R], 1) * 32767).astype(np.int16).tobytes()); w.close(); print('music.wav', DUR)

# ---------------- final ----------------
def cmd_final(job):
    tl = load_tl(job); DUR = tl.dur; FR = DUR * FPS; segs = sorted(glob.glob(f'{job.out}/seg/seg*.mp4'))
    need = math.ceil(FR / SEG)
    if len(segs) != need: raise SystemExit(f'segmen belum lengkap: {len(segs)}/{need}')
    with open(f'{job.out}/segs.txt', 'w') as fh:
        for s in segs: fh.write(f"file '{os.path.abspath(s)}'\n")
    delay = int(INTRO * 1000)
    sh(f"""ffmpeg -y -loglevel error -i '{job.out}/vo.wav' -i '{job.out}/music.wav' -filter_complex "[0:a]aresample=48000,pan=stereo|c0=c0|c1=c0,adelay={delay}:all=1,apad=whole_dur={DUR},atrim=0:{DUR},asetpts=PTS-STARTPTS,asplit=2[v1][v2];[1:a]atrim=0:{DUR},asetpts=PTS-STARTPTS,volume=0.30,afade=t=out:st={DUR-2}:d=2[bg];[bg][v1]sidechaincompress=threshold=0.03:ratio=6:attack=20:release=350[duck];[duck][v2]amix=inputs=2:duration=longest:dropout_transition=0,volume=2,alimiter=limit=0.93[a]" -map "[a]" -c:a aac -b:a 128k -ar 48000 '{job.out}/mix.m4a'""")
    vbit = int((TARGET_MB * 8 * 1024 * 1024) / DUR - 128_000 - 30_000)
    vbit = min(vbit, 6_000_000)
    inp = f"ffmpeg -y -loglevel error -f concat -safe 0 -i '{job.out}/segs.txt'"
    enc = f"-frames:v {FR} -c:v libx264 -preset faster -tune animation -b:v {vbit} -maxrate {int(vbit*1.6)} -bufsize {int(vbit*3)} -pix_fmt yuv420p -r 30"
    sh(f"cd '{job.out}' && {inp} {enc} -pass 1 -an -f mp4 /dev/null && {inp} -i mix.m4a -map 0:v -map 1:a {enc} -pass 2 -c:a copy -t {DUR} -movflags +faststart video.mp4")
    verify(job, DUR)

def verify(job, DUR):
    f = f'{job.out}/video.mp4'; r = {}
    r['ukuran_MB'] = round(os.path.getsize(f) / 1048576, 1)
    r['durasi'] = probe_dur(f)
    r['frame'] = int(subprocess.run(f"ffprobe -v error -count_packets -select_streams v:0 -show_entries stream=nb_read_packets -of csv=p=0 '{f}'", shell=True, capture_output=True, text=True).stdout.strip() or 0)
    r['target_durasi'] = DUR; r['target_frame'] = DUR * FPS
    r['hitam'] = subprocess.run(f"ffmpeg -i '{f}' -vf blackdetect=d=0.15:pix_th=0.05 -an -f null - 2>&1 | grep -c black_start", shell=True, capture_output=True, text=True).stdout.strip()
    r['ok'] = r['ukuran_MB'] < 99 and abs(r['durasi'] - DUR) < 0.05 and r['frame'] == DUR * FPS
    json.dump(r, open(f'{job.out}/verify.json', 'w')); print(json.dumps(r))

# ---------------- thumbnail ----------------
def cmd_thumb(job):
    import thumb; spec = json.load(open(os.path.join(job.d, 'thumb.json'), encoding='utf-8')); thumb.make(job, spec, f'{job.out}/thumbnail.png')

def cmd_status(job):
    tl = load_tl(job) if os.path.exists(f'{job.out}/words.json') else None
    segs = len(glob.glob(f'{job.out}/seg/seg*.mp4'))
    print(json.dumps({'vo': os.path.exists(f'{job.out}/vo.wav'), 'words': tl is not None, 'plan': os.path.exists(os.path.join(job.d, 'plan.json')),
                      'segmen': f"{segs}/{math.ceil(tl.dur*FPS/SEG) if tl else '?'}", 'music': os.path.exists(f'{job.out}/music.wav'),
                      'video': os.path.exists(f'{job.out}/video.mp4'), 'thumbnail': os.path.exists(f'{job.out}/thumbnail.png')}))

if __name__ == '__main__':
    cmd, d = sys.argv[1], sys.argv[2]; job = Job(d)
    if cmd == 'prep': cmd_prep(job)
    elif cmd == 'align': cmd_align(job)
    elif cmd == 'words': cmd_words(job)
    elif cmd == 'validate': sys.exit(0 if cmd_validate(job) else 1)
    elif cmd == 'stills': cmd_stills(job, sys.argv[3:])
    elif cmd == 'render': cmd_render(job, float(sys.argv[3]) if len(sys.argv) > 3 else 500)
    elif cmd == 'audio': cmd_audio(job)
    elif cmd == 'final': cmd_final(job)
    elif cmd == 'thumb': cmd_thumb(job)
    elif cmd == 'status': cmd_status(job)
    else: print(__doc__)
