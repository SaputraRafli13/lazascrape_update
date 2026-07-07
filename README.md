# LazaScrape 🛍️
Web app scraper toko Lazada berbasis Flask + Selenium.

---

## Struktur Project

```
lazascrape/
├── app.py                   ← Flask app utama
├── requirements.txt         ← Dependensi Python
├── README.md
├── scraper/
│   ├── __init__.py
│   └── toko_scraper.py      ← Logic scraping (refactored dari script asli)
└── templates/
    └── index.html           ← UI web (sidebar, form, tabel, dashboard)
```

---

## Cara Setup

### 1. Buat virtual environment
```bash
python -m venv venv

# Windows
venv\Scripts\activate

# Mac/Linux
source venv/bin/activate
```

### 2. Install dependensi
```bash
pip install -r requirements.txt
```

### 3. Jalankan Flask
```bash
python app.py
```

### 4. Buka di browser
```
http://localhost:5000
```

---

## Cara Pakai

1. **Scraper** — Isi keyword (pisahkan koma), tentukan target toko, klik "Mulai Scraping"
2. **Hasil** — Lihat tabel hasil, search nama toko, export CSV atau Excel
3. **Dashboard** — Grafik distribusi toko per keyword
4. **Riwayat** — Daftar semua sesi scraping yang pernah dijalankan

---

## Kode Lokasi Lazada

| Kode | Wilayah |
|------|---------|
| R80010424 | Kota Bekasi |
| R80010413 | Kabupaten Bekasi |
| R80010001 | Jakarta |
| R80010411 | Bandung |
| (kosong) | Semua lokasi |

---

## Catatan

- Scraping berjalan di **thread background** — UI tidak freeze
- Progress & log update **real-time** via polling setiap 1.5 detik
- Data tersimpan di **memory** selama server jalan (bisa tambah database nanti)
- Jika muncul CAPTCHA, jalankan dengan mode `Tampilkan browser` agar bisa diselesaikan manual
- Gunakan **headless mode** untuk scraping lebih cepat tanpa perlu monitor

---

## Upgrade Berikutnya (opsional)

- [ ] Tambah database SQLite/PostgreSQL untuk simpan history permanen
- [ ] Tambah Redis + Celery untuk queue job yang lebih robust
- [ ] Login & multi-user session
- [ ] Jadwal scraping otomatis (cron)

---

## Deploy Gratis ke Render.com

Project ini sudah dilengkapi `Dockerfile` + `render.yaml` agar bisa langsung di-deploy.

### Langkah-langkah

1. **Push project ini ke GitHub** (public atau private repo).
2. Buka [render.com](https://render.com) → daftar/login (tidak perlu kartu kredit untuk free tier).
3. Klik **New +** → **Blueprint**, lalu hubungkan repo GitHub kamu.
   Render otomatis membaca `render.yaml` dan menyiapkan service-nya.
   - Kalau mau manual (tanpa Blueprint): **New +** → **Web Service** → pilih repo →
     Environment: **Docker** → Instance Type: **Free** → Deploy.
4. Tunggu proses build (instal Chromium di dalam image, bisa 3-5 menit di build pertama).
5. Setelah selesai, Render kasih URL publik seperti `https://lazascrape.onrender.com`.

### ⚠️ Batasan penting free tier Render (baca sebelum demo ke dosen)

- **RAM cuma 512MB.** Chromium headless lumayan makan memori — kalau scraping dengan
  banyak keyword/target besar sekaligus, service bisa crash/restart karena OOM.
  **Saran: untuk demo, pakai target toko kecil (misal 5-10) dan 1 keyword dulu.**
- **Auto-sleep setelah 15 menit idle.** Kalau tidak ada yang akses, service "tidur" dan
  butuh 30-60 detik untuk bangun lagi saat diakses. Ini normal untuk free tier, bukan bug.
- **Selenium `-w 1` (satu worker).** Sudah diatur di Dockerfile — jangan diubah, karena
  data job disimpan di memori (bukan database), jadi harus 1 proses saja.
- **Kemungkinan Lazada mendeteksi IP datacenter** dan minta CAPTCHA. Kalau ini terjadi
  terus-menerus, itu keterbatasan yang wajar dijelaskan di laporan KP (server hosting
  publik lebih mudah dicurigai sebagai bot dibanding IP rumahan/kampus).
- Data hasil scraping **hilang setiap kali service di-restart/redeploy** (masih in-memory).
  Kalau perlu histori permanen untuk laporan, export ke Excel/CSV setelah tiap sesi selesai.

### Testing Dockerfile secara lokal (opsional, sebelum push ke Render)

```bash
docker build -t lazascrape .
docker run -p 10000:10000 lazascrape
# buka http://localhost:10000
```
