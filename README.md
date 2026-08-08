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
