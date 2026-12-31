# spj-sppd-pb3

Aplikasi Web Lokal **SPJ & SPPD — Direktorat Pengelolaan B3 (KLH/BPLH)** untuk mengotomatisasi penyusunan berkas perjalanan dinas dari satu sumber input.

## Fitur Utama
- **Dashboard Overview:** Statistik Surat Tugas, jumlah SPPD, estimasi anggaran, distribusi wilayah, serta mode **Terang (default)** & **Gelap**.
- **Single-Input Surat Tugas → 1-Klik Generate Dokumen:**
  - **Rincian Biaya Perjalanan Dinas (PDF):** Rumus otomatis SBU × 60% (atau mode Rapat + Transportasi) + Terbilang Bahasa Indonesia otomatis.
  - **SPPD Halaman Depan (PDF):** Siap cetak bolak-balik di kertas asli ber-cap.
  - **Editor Print Timpa SPPD Belakang:** Kanvas A4 *drag & drop* + kalibrasi Epson L121 (`Offset Y = +4 mm`) + Download PDF vektor.
  - **Daftar Pengeluaran Riil / DPRill (PDF):** NIP atas & bawah otomatis sinkron.
  - **Daftar Nominatif (PDF Landscape + Excel `.xlsx` rumus aktif):** Kolom Penginapan & Taksi Lokal dihilangkan, Uang Harian 60%.
  - **Laporan Perjalanan Dinas (PDF):** Bingkai garis ganda + upload foto dokumentasi + **Auto-Crop Card GPS Map Camera**.
- **Master Data SQLite:** Pegawai (Nama, NIP, Golongan, Jabatan), Pejabat Tetap, dan Tabel Tarif SBU 38 Provinsi.
- **Akses WiFi Kantor (LAN):** Bisa diakses langsung dari laptop Windows/Mac/HP di WiFi yang sama tanpa install apa-apa dan tanpa `ngrok`.

## Cara Menjalankan
Persyaratan: Python 3 dengan `reportlab`, `openpyxl`, dan `Pillow`.

```bash
chmod +x run.sh
./run.sh
```

Lalu buka di browser:
- Lokal: `http://localhost:8000`
- WiFi Kantor: lihat alamat IP yang tampil di terminal atau pojok kanan atas aplikasi.
