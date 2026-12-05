# Panduan Produksi Video Panjang — Konspir12

Repo ini berisi mesin render video panjang 16:9 (10–12 menit) untuk channel YouTube **Konspir12** dan folder kerja per episode. Semua komunikasi dengan pemilik channel memakai **Bahasa Indonesia**.

## Jadwal mingguan
| Kapan (WIB) | Apa | Siapa |
|---|---|---|
| Selasa & Sabtu 08.17 | Tugas terjadwal **naskah**: riset, tulis `jobs/<tanggal-tayang>/naskah.md` + `paket.md`, buat folder `vo/` dan `gambar/` | Claude |
| Sebelum 14.00 hari tayang | Upload VO ke `jobs/<tanggal-tayang>/vo/` (+ gambar opsional ke `gambar/`) lewat github.com | Pemilik channel |
| Rabu & Minggu 14.17 | Tugas terjadwal **produksi**: render, thumbnail, unggah, draft Buffer | Claude |
| Sebelum 18.30 | Buka draft di Buffer → **Add to Queue** (slot Rabu/Minggu 18.30) | Pemilik channel |
| Setelah tayang | Pasang thumbnail & hapus `#PoweredByBuffer` di YouTube Studio | Pemilik channel / Claude bila diminta |

`<tanggal-tayang>` berformat `YYYY-MM-DD`, misalnya `jobs/2026-12-09/`.

## Struktur satu episode
```
jobs/2026-12-09/
  naskah.md     # teks VO. "# Judul", "## BAB n — Judul bab", lalu paragraf yang DIUCAPKAN saja
  paket.md      # opsi judul, deskripsi YouTube, hashtag relevan, konsep thumbnail, sumber
  vo/           # file VO dari pemilik channel (diurutkan menurut nama: 01.mp3, 02.mp3, ...)
  gambar/       # gambar opsional dari pemilik channel
  plan.json     # rencana adegan (ditulis Claude saat produksi)
  thumb.json    # spesifikasi thumbnail
  out/          # hasil render (tidak di-commit; diabaikan .gitignore)
```

## Aturan tetap (WAJIB)
- Hashtag di deskripsi **hanya yang relevan dengan isi video** (5–8). **Jangan pernah** menulis `#PoweredByBuffer`, `#fyp`, `#reels`, atau hashtag umum.
- **Tidak pernah memublikasikan atau menjadwalkan sendiri.** Produksi hanya membuat **draft** di Buffer; pemilik channel yang menekan "Add to Queue".
- Jangan memakai karakter/IP berhak cipta, foto tokoh nyata hasil unduhan web, atau gambar dari internet. Visual = grafis mesin + gambar dari `gambar/` + maskot di `engine/karakter/`.
- Maskot channel (kepala tanda tanya, jas hitam) ada di `engine/karakter/`: `BIASA, BERTANYA, IDE, KAGET, MARAH, NGASIH_TAHU, YES`. Intro dan ending (ajakan subscribe) otomatis memakai maskot.

## Persiapan lingkungan (sekali per sesi)
```bash
pip install --break-system-packages -q skia-python pocketsphinx pillow numpy
# jika repo belum ada: add_repo(owner="koebiji-code", repo="konspir12-video", access="push"), lalu clone sesuai instruksi alat
```

## Langkah produksi (tugas terjadwal Rabu & Minggu 14.17)
Jalankan dari root repo. `J=jobs/<tanggal-hari-ini>`.

1. **Cek VO.** Jika `$J/vo/` tidak berisi file audio: kirim notifikasi ke pemilik channel ("VO untuk <judul> belum ada; upload ke jobs/<tanggal>/vo/ lalu minta Claude memproduksi di chat") dan **berhenti**.
2. `python3 engine/produksi.py prep $J` → catat durasi. Bila durasi video > 15 menit, **berhenti** dan beri tahu pemilik (batas Buffer/YouTube tanpa verifikasi 15 menit).
3. `python3 engine/produksi.py align $J` → pastikan `forced_aligned` ≥ 70% kalimat. Bila jauh di bawah, kemungkinan VO berbeda dari naskah: lanjutkan, tetapi sebutkan di notifikasi.
   - Bila VO terdiri dari beberapa file per bab, buat `$J/vo_map.json` agar tiap file di-align terhadap bagiannya sendiri (jauh lebih akurat):
     `{"01.wav": {"bagian": ["HOOK"], "awalan": "judul yang ikut dibaca"}, "02.wav": {"bagian": ["BAB 1"], "awalan": "..."}, ...}`
     Kunci bagian = `HOOK` atau judul `##` sebelum tanda "—" (mis. `BAB 2`, `PENUTUP`). Bab yang tidak direkam cukup tidak dicantumkan.
   - Untuk mengecek isi tiap file VO (bab hilang, rekaman dobel, judul ikut dibaca), transkripsikan dengan Whisper offline:
     `pip install --break-system-packages -q sherpa-onnx` lalu unduh `https://github.com/k2-fsa/sherpa-onnx/releases/download/asr-models/sherpa-onnx-whisper-small.tar.bz2` (bahasa `id`).
4. `python3 engine/produksi.py words $J` → baca kata + waktu (detik video).
5. **Tulis `$J/plan.json`** (lihat spesifikasi di bawah). Lalu `python3 engine/produksi.py validate $J` sampai `error` kosong.
6. `python3 engine/produksi.py stills $J <8–16 detik pilihan>` → buka `$J/out/stills.png` dengan Read; perbaiki tumpang-tindih/teks terlalu panjang.
7. **Tulis `$J/thumb.json`**, lalu `python3 engine/produksi.py thumb $J` → periksa `$J/out/thumbnail.png`.
8. Render: ulangi `python3 engine/produksi.py render $J 520` (setiap panggilan ≤ ~9 menit) **sampai output `SISA 0`**. Gunakan timeout perintah 600000 ms.
9. `python3 engine/produksi.py audio $J`
10. Encode akhir di latar (bisa > 10 menit):
    `nohup python3 engine/produksi.py final $J > $J/out/final.log 2>&1 &`
    lalu periksa berkala `sleep 240; cat $J/out/final.log` sampai ada JSON verifikasi. Wajib `"ok": true` (ukuran < 99 MB, durasi & jumlah frame tepat).
11. **Unggah ke cabang `upload`** (ganti isi cabang, jangan menumpuk riwayat):
    ```bash
    D=$(mktemp -d); cp $J/out/video.mp4 $D/<tanggal>.mp4; cp $J/out/thumbnail.png $D/<tanggal>-thumbnail.png
    git worktree add --orphan -b up-tmp /tmp/up && cd /tmp/up && cp $D/* . && git add . && git commit -m "Antrean: <judul>" && git push -f origin up-tmp:upload
    cd - && git worktree remove --force /tmp/up && git branch -D up-tmp
    ```
    Cek: `curl -sI https://raw.githubusercontent.com/koebiji-code/konspir12-video/upload/<tanggal>.mp4` → HTTP 200 dan content-length sesuai.
12. **Draft Buffer** (organisasi "My organization", channel YouTube "Konspir12"): `create_post` dengan `saveToDraft: true`, `schedulingType: automatic`, aset video = URL raw di atas, `metadata.youtube = {type: "regularVideo", title: <judul ≤100 karakter>, categoryId: "24", privacy: "public", madeForKids: false}`, `text` = deskripsi dari `paket.md` (+ chapter dengan timestamp **aktual** dari words.json, dihitung + 4,5 detik intro). Pastikan Buffer membaca durasi video (asset.video.durationMs ≠ 0).
13. Commit `naskah.md`, `paket.md`, `plan.json`, `thumb.json` ke `main` (bukan isi `out/`).
14. Notifikasi ke pemilik channel: judul, durasi, link pratinjau video & thumbnail (URL raw), dan langkah: "Buka Buffer → Drafts → periksa → **Add to Queue** (masuk slot 18.30). Setelah tayang: YouTube Studio → video → unggah thumbnail (link di atas) dan hapus #PoweredByBuffer di deskripsi."

## Spesifikasi `plan.json`
```json
{
  "title": "Judul episode (tampil di intro)",
  "sources": "ringkas sumber untuk ending",
  "scenes": [ { "type": "hook", "start": "frasa persis dari VO", ... }, ... ]
}
```
- `start` / `cue` = **frasa persis** (1–4 kata) dari naskah sesuai urutan; dicari setelah awal adegan. Waktu otomatis dari words.json.
- Adegan berganti setiap **6–15 detik**; adegan pertama `hook` dimulai di kata pertama VO. Tiap `## BAB` → adegan `chapter` (`number`, `title`).
- Teks layar = kata kunci (maks ±6 kata per baris), bukan kalimat penuh. `lines`: `[{"text","style","cue"}]`, style: `kicker` | `body` | `title` | `accent` | `big` | `small` | `mono`.
- Opsi umum: `bg` (`dark` | `stars` | `grid` | `paper` | `red` | `blue` | `green` | `amber`), `accent` (`amber` | `red` | `cyan` | `green` | `magenta` | `mint`), `transition` (`wipe_l` | `wipe_r` | `zoom` | `glitch` | `up`).
- **Maskot**: `char` (ekspresi awal), `char_cues: [{"cue","char"}]` untuk ganti ekspresi, `char_pos`: `right` (default) | `left` | `none`. Pilih ekspresi sesuai kalimat: fakta mengejutkan → `KAGET`; pertanyaan → `BERTANYA`; penjelasan → `NGASIH_TAHU`; jawaban/temuan → `IDE`; skandal/ketidakadilan → `MARAH`; terbukti/kemenangan → `YES`; netral → `BIASA`. Default tampil di: chapter, text, counter, timeline, list, quote, stamp, versus.

| type | field khusus |
|---|---|
| `hook` | `image` (opsional, layar penuh) |
| `chapter` | `number`, `title` |
| `text` | — |
| `image` | `image` (wajib), `caption`, `gray` |
| `image_full` | `image`, `caption`, `fx`, `fy` |
| `counter` | `from`, `to`, `prefix`, `suffix`, `cue`, `cue_end` |
| `document` | `doc_title`, `stamp: {text, cue, color}` |
| `timeline` | `items: [{text, sub, cue}]` (2–5) |
| `list` | `items: [{text, cue}]` (2–5) |
| `globe` | `lon`, `lat`, `cue`, `label` |
| `quote` | `quote`, `by`, `cue` |
| `stamp` | `stamp: {text, cue, color}`, `image` (opsional) |
| `versus` | `items: [{text, sub, cue, color}]` (2) |

Variasikan tipe adegan; hindari tipe sama lebih dari 2 kali berturut-turut. Gunakan `image`/`image_full` bila ada gambar di `gambar/`.

## Spesifikasi `thumb.json`
```json
{"lines": ["MAKS 3 BARIS", "KATA KUNCI", "BESAR"], "accent_line": 2, "accent": "amber", "char": "KAGET",
 "image": "gambar/xxx.jpg", "badge": "TEKS KECIL MERAH", "bg": "red"}
```
Maks ±4 kata total, kontras tinggi, ekspresi maskot sesuai emosi judul.
