# Penyelarasan naskah <-> voiceover (waktu per kata), tanpa internet.
# Metode: pecah naskah per kalimat, perkirakan batas kalimat dari kecepatan bicara lalu "jepret" ke jeda terdekat,
# kemudian forced-alignment pocketsphinx per kalimat; bila gagal, bagi proporsional per suku kata.
import re, json, subprocess, sys
import numpy as np

EN = {'cia': 'S IY AY EY', 'fbi': 'EH F B IY AY', 'nasa': 'N AE S AH', 'ufo': 'Y UW EH F OW', 'operation': 'AA P ER EY SH AH N',
      'project': 'P R AA JH EH K T', 'new': 'N UW', 'york': 'Y AO R K', 'london': 'L AH N D AH N', 'game': 'G EY M', 'channel': 'CH EH N AH L',
      'subscribe': 'S AH B S K R AY B', 'like': 'L AY K', 'share': 'SH EH R', 'video': 'V IH D IY OW', 'online': 'AO N L AY N'}
RULES = [('ng', 'NG'), ('ny', 'N Y'), ('sy', 'SH'), ('kh', 'HH'), ('ai', 'AY'), ('au', 'AW'), ('a', 'AA'), ('i', 'IY'), ('u', 'UW'), ('e', 'EH'), ('o', 'AO'),
         ('b', 'B'), ('c', 'CH'), ('d', 'D'), ('f', 'F'), ('g', 'G'), ('h', 'HH'), ('j', 'JH'), ('k', 'K'), ('l', 'L'), ('m', 'M'), ('n', 'N'), ('p', 'P'),
         ('q', 'K'), ('r', 'R'), ('s', 'S'), ('t', 'T'), ('v', 'V'), ('w', 'W'), ('x', 'K S'), ('y', 'Y'), ('z', 'Z')]
DIG = {'0': 'nol', '1': 'satu', '2': 'dua', '3': 'tiga', '4': 'empat', '5': 'lima', '6': 'enam', '7': 'tujuh', '8': 'delapan', '9': 'sembilan'}

def g2p(w):
    if w in EN: return EN[w]
    if w.isdigit(): w = ''.join(DIG[d] for d in w)
    out = []; i = 0
    while i < len(w):
        for a, b in RULES:
            if w.startswith(a, i): out.append(b); i += len(a); break
        else: i += 1
    return ' '.join(out)

def tok(s): return re.findall(r"[a-z0-9]+", s.lower())
def syl(w): return max(1, len(re.findall(r'[aiueo]+', w)))

def spoken_text(md):
    """ambil teks yang diucapkan dari naskah.md: buang judul (#), label [..], penanda markdown"""
    out = []
    for line in md.splitlines():
        s = line.strip()
        if not s or s.startswith('#') or s.startswith('>') or s.startswith('---'): continue
        s = re.sub(r'\[[^\]]*\]', ' ', s); s = re.sub(r'[*_`]', '', s)
        out.append(s)
    return ' '.join(out)

def sentences(text):
    return [s for s in re.split(r'(?<=[\.\?\!…])\s+', text) if tok(s)]

def silences(wav, noise=-35, d=0.12):
    out = subprocess.run(f"ffmpeg -hide_banner -i '{wav}' -af silencedetect=noise={noise}dB:d={d} -f null - 2>&1 | grep -o 'silence_\\(start\\|end\\): [0-9.]*'",
                         shell=True, capture_output=True, text=True).stdout.split()
    v = [float(x) for x in out[1::2]]
    return [(v[i], v[i + 1]) for i in range(0, len(v) - 1, 2)]

def run(naskah_md, wav, out_json):
    from pocketsphinx import Decoder, get_model_path
    text = spoken_text(open(naskah_md, encoding='utf-8').read())
    sents = sentences(text)
    raw16 = wav + '.16k.raw'
    subprocess.run(f"ffmpeg -loglevel error -y -i '{wav}' -ar 16000 -ac 1 -f s16le '{raw16}'", shell=True, check=True)
    raw = open(raw16, 'rb').read(); dur = len(raw) / 32000
    sil = silences(wav)
    start = sil[0][1] if sil and sil[0][0] < 0.05 else 0.0
    endt = sil[-1][0] if sil and sil[-1][1] > dur - 0.05 else dur
    pauses = [(a, b) for a, b in sil if start + 0.05 < a and b < endt - 0.05]
    speech_total = (endt - start) - sum(b - a for a, b in pauses)
    sy = [sum(syl(w) for w in tok(s)) for s in sents]; rate = sum(sy) / max(1e-6, speech_total)
    def speech_between(a, b): return (b - a) - sum(max(0, min(b, pb) - max(a, pa)) for pa, pb in pauses)
    words = sorted(set(w for s in sents for w in tok(s)))
    dictf = wav + '.dict'; open(dictf, 'w').write('\n'.join(f'{w} {g2p(w)}' for w in words if g2p(w)) + '\n')
    m = get_model_path()
    def fa(a, b, ws):
        seg = raw[int(a * 16000) * 2:int(b * 16000) * 2]
        for beam in (1e-48, 1e-80):
            try:
                d = Decoder(hmm=f'{m}/en-us/en-us', dict=dictf, samprate=16000, bestpath=False, loglevel='FATAL', beam=beam, wbeam=beam, pbeam=beam)
                d.set_align_text(' '.join(ws)); d.start_utt(); d.process_raw(seg, full_utt=True); d.end_utt()
                d.set_alignment(); d.start_utt(); d.process_raw(seg, full_utt=True); d.end_utt()
                r = [(s.name.split('(')[0], a + s.start / 100, a + (s.start + s.duration) / 100) for s in d.get_alignment() if s.name != '<sil>']
                if len(r) == len(ws): return r
            except Exception: pass
        return None
    res = []; cur = start; n_fa = 0
    for k, s in enumerate(sents):
        ws = [w for w in tok(s) if g2p(w)]
        if not ws: continue
        exp = sy[k] / rate
        if k == len(sents) - 1:
            opts = [(endt, endt)]
        else:
            cands = [p for p in pauses if p[0] > cur + 0.15 and 0.4 * exp <= speech_between(cur, p[0]) <= 2.0 * exp]
            cands.sort(key=lambda p: abs(speech_between(cur, p[0]) - exp))
            opts = cands[:5] or [(cur + exp, cur + exp)]
        chosen = None
        for end, nxt in opts:
            r = fa(max(0, cur - 0.05), min(dur, end + 0.1), ws)
            if r:
                # kata terakhir harus berakhir dekat batas (bukan dipaksa ke ujung)
                chosen = (r, end, nxt); break
        if chosen:
            r, end, nxt = chosen; res += r; n_fa += 1
            last = r[-1][2]
            nxt = last
            for pa, pb in pauses:
                if pa >= last - 0.25 and pa <= last + 0.4: nxt = pb; break
        else:
            end, nxt = opts[0]; tot = sum(syl(w) for w in ws); c = cur
            for w in ws: d_ = (end - cur) * syl(w) / tot; res.append((w, c, c + d_)); c += d_
        cur = nxt
    json.dump({'duration': dur, 'words': res}, open(out_json, 'w'))
    return {'kalimat': len(sents), 'forced_aligned': n_fa, 'kata': len(res), 'durasi_vo': round(dur, 2)}

if __name__ == '__main__':
    print(run(sys.argv[1], sys.argv[2], sys.argv[3]))
