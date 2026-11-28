# ig_scrap_py

Scraper post Instagram pakai Selenium. Mengambil link post/reel dari sebuah profil, lalu untuk tiap post menyimpan tanggal, likes, komentar, caption, hashtag, dan gambar.

## Kebutuhan

- Python 3.9+
- Google Chrome (chromedriver diunduh otomatis oleh Selenium 4.6+)

```bash
pip install selenium pandas python-dotenv
```

## Setup

```bash
cp .env.example .env
```

Isi `.env`:

| Variabel  | Isi                                   |
|-----------|---------------------------------------|
| `IG_USER` | username akun untuk login             |
| `IG_PASS` | password akun untuk login             |
| `TARGET`  | username profil yang mau di-scrape    |

Jumlah post maksimal diatur lewat `MAX_POST` di `main.py` (default 30).

## Menjalankan

```bash
python main.py
```

Login pertama dilakukan lewat browser. Kalau muncul 2FA/checkpoint, selesaikan manual (ditunggu sampai 120 detik). Setelah berhasil, cookie disimpan ke `ig_cookies.pkl` dan dipakai lagi di run berikutnya.

## Output

| File                    | Isi                                              |
|-------------------------|--------------------------------------------------|
| `<TARGET>_posts.csv`    | data semua post                                  |
| `<TARGET>_posts.json`   | data yang sama dalam JSON                        |
| `<TARGET>_images/`      | gambar tiap post (`<shortcode>.jpg` / `.webp`)   |

Kolom: `url`, `tipe`, `tanggal`, `likes`, `komentar`, `caption`, `hashtag`, `gambar`, `gambar_file`.

Gambar diunduh karena link CDN Instagram bisa kedaluwarsa.

## Catatan

- `.env` dan `ig_cookies.pkl` berisi kredensial/sesi. Jangan di-commit (sudah ada di `.gitignore`).
- Pakai akun cadangan. Scraping melanggar ToS Instagram dan akun bisa kena batasan.
- Selector bergantung pada tampilan Instagram saat ini; kalau IG mengubah layout, scraper bisa berhenti jalan.
- Di Colab/Kaggle: set `headless=True`, pasang Chrome, dan upload `ig_cookies.pkl` hasil login lokal, karena login dari IP cloud biasanya kena checkpoint.
