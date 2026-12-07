# NataSEO Website

Website React/Vite untuk `https://nataseo.asia`. Build produksi menghasilkan HTML prerender untuk setiap URL publik agar konten, metadata, canonical, dan structured data tersedia tanpa menunggu JavaScript.

## Menjalankan lokal

```bash
npm ci
npm run dev
```

## Pemeriksaan sebelum rilis

```bash
npm run lint
npm run build
npm run check:routes
npm audit --audit-level=high
```

`npm run build` menghasilkan folder `dist/` yang siap dilayani sebagai static site. Jangan hanya mengunggah `dist/index.html`; seluruh isi `dist/`, termasuk direktori route, aset, `404.html`, `robots.txt`, dan `sitemap.xml`, harus ikut terunggah.

## Deploy VPS

1. Pasang dependency dari lockfile dan jalankan seluruh pemeriksaan di atas.
2. Salin isi `dist/` ke `/var/www/nataseo/dist/`.
3. Pasang sertifikat TLS untuk `nataseo.asia` dan `www.nataseo.asia`.
4. Sesuaikan lalu aktifkan [`deploy/nginx.conf.example`](deploy/nginx.conf.example).
5. Pastikan URL tanpa trailing slash mengembalikan halaman yang benar, URL tidak dikenal mengembalikan HTTP 404, dan `https://www.nataseo.asia/*` diarahkan ke domain utama.
6. Uji formulir konsultasi dan audit memakai data uji yang jelas sebelum menerima trafik publik.

Formulir mengirim data ke Formspree. Kebijakan privasi tersedia di `/kebijakan-privasi`, dan semua formulir publik mewajibkan persetujuan pengguna.

## Project Monitor internal

Dashboard di `/admin/projects` mengelola project, VPS/shared hosting, domain dan jadwal perpanjangan. Implementasi ini memakai **VPS Linux, Nginx, systemd, Python 3.9+, curl dan SQLite**. Deployment static-only (termasuk Vercel static) memerlukan backend terpisah. Data operasional disimpan di luar direktori publik. Halaman dilindungi HTTP Basic melalui HTTPS, dengan username `admin`.

### Instalasi di VPS Debian/Ubuntu

Jalankan dari root checkout dengan hak administrator. Gabungkan blok `location = /admin/projects` dari contoh Nginx ke server HTTPS yang sudah aktif.

```bash
sudo apt-get install python3 gunicorn curl tzdata
sudo install -d -m 755 /opt/nataseo-monitor
sudo install -m 644 monitor/*.py monitor/dashboard.css /opt/nataseo-monitor/
sudo install -m 644 deploy/nataseo-monitor*.service deploy/nataseo-monitor-check.timer /etc/systemd/system/
sudo touch /etc/nataseo-monitor.env
sudo chmod 600 /etc/nataseo-monitor.env
sudoedit /etc/nataseo-monitor.env
```

Isi file environment dengan nilai milik sendiri:

```ini
MONITOR_PASSWORD=GANTI_DENGAN_PASSWORD_ACAK_PANJANG
TELEGRAM_BOT_TOKEN=
TELEGRAM_CHAT_ID=
```

Telegram opsional. Mulai chat dengan bot atau tambahkan bot ke grup tujuan, lalu isi token dan chat ID untuk mengaktifkan pengiriman.

```bash
sudo systemctl daemon-reload
sudo systemctl enable --now nataseo-monitor.service nataseo-monitor-check.timer
sudo nginx -t && sudo systemctl reload nginx
```

Buka `https://nataseo.asia/admin/projects`. Tambahkan hosting dan domain, lalu hubungkan saat membuat project. URL monitoring opsional untuk project dalam pengembangan. Worker mengecek website HTTP(S) yang dapat dijangkau melalui IPv4 publik, mengikuti maksimal empat redirect dan mencatat status akhir serta waktu respons. Tiga kegagalan beruntun memicu satu peringatan, disusul pesan pemulihan ketika website kembali online. Pemeriksaan berikutnya dimulai lima menit setelah putaran selesai. Pengingat domain dan hosting dikirim pada H-30, H-7, H-1 menurut waktu Jakarta. Tanggal perpanjangan diisi dan diperbarui manual. Gunakan `journalctl -u nataseo-monitor-check.service` untuk melihat log penjadwal. Untuk backup konsisten gunakan fitur backup SQLite pada `/var/lib/nataseo-monitor/data.sqlite3`.
