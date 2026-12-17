# DECIDE — Simulator Keputusan Mahasiswa (Web)

Aplikasi web untuk menganalisis **kesiapan mahasiswa** sebelum bergabung dalam
organisasi kampus. Versi web ini merupakan konversi dari aplikasi desktop
Tkinter `decide.py`, dibangun dengan **Streamlit** dan bergaya
**neo-brutalism** (border hitam tebal, hard shadow, warna kuning/lavender/pink).

## Fitur

| Halaman | Isi |
|---|---|
| Welcome / Login / Register | Autentikasi (password di-hash SHA-256), panel lavender + stiker 01–03 |
| Dashboard | Statistik 2×2, simulasi terbaru (tab filter), grafik garis, donut + legenda chip, kalender, progress bar, aksi cepat |
| Simulasi | Form penilaian kesiapan (nama, NIM, minat organisasi, nama organisasi, waktu luang, beban akademik, jam organisasi) → skor & rekomendasi (kartu hasil ala modal desktop) |
| Data Mahasiswa | Satu kartu: isian nama/NIM/program studi + tombol kecil **+ TAMBAH / EDIT / HAPUS / BERSIHKAN**, lalu tabel gaya Treeview setinggi jendela |
| Riwayat | Tabel gaya Treeview setinggi jendela + tombol **EKSPOR CSV** & **HAPUS TERPILIH** di baris judul + filter pencarian |
| Laporan | Statistik, distribusi rekomendasi, rata-rata per organisasi |
| Pengaturan | Penyimpanan data + kartu kuning **KONEKSI DATABASE** + tombol tes koneksi |
| Sidebar (semua halaman) | Logo berpanah, menu blok, kartu **Tips Keputusan**, tombol **« Ciutkan** (lebar 300px → 118px, menu jadi ikon); status lipat sepenuhnya milik tombol ini — sidebar tidak bisa lenyap walau jendela diubah ukurannya |
| Bilah atas (semua halaman) | Kolom pencarian (⌕ + hint *Enter untuk cari*), tombol notifikasi pink, kartu profil (avatar + nama + *Mahasiswa*, nama panjang dipotong elipsis) + tautan **Keluar** |

Desain web ini meniru aplikasi desktop `decide.py` (neo-brutalism: palet warna
identik, border 2px ink, hard shadow, kisi skor putus-putus + area biru pada
grafik garis, donat berlubang putih bertepi ink dengan angka total di tengah).

**Akun demo:** `demo@decide.com` / `demo123`

## Rumus skor

```
score = min(waktu*3, 30) + {Ringan:30, Sedang:20, Berat:10}[beban]
        + max(0, 25 - jam) + 15            # dibatasi 0..100
>=75 Sangat direkomendasikan | >=55 Perlu pertimbangan | <55 Perlu persiapan
```

## Menjalankan lokal

```bash
pip install -r requirements.txt
streamlit run decide_web.py
```

Buka http://localhost:8501.

## Deploy ke Streamlit Community Cloud (link publik)

Lihat berkas **PANDUAN_DEPLOY_STREAMLIT.md** untuk langkah demi langkah.
Secara singkat:

1. Upload berkas ini ke sebuah repositori GitHub.
2. Buka https://share.streamlit.io → **New app**.
3. Pilih repo, Branch `main`, **Main file path**: `decide_web.py`.
4. Klik **Deploy** → dapat link `https://<nama>.streamlit.app`.

## Penyimpanan data

Secara bawaan data disimpan pada SQLite (`decide.db`). Pada Streamlit Cloud
berkas ini bersifat **ephemeral** (bisa ter-reset saat restart/redeploy),
sehingga akun yang sudah didaftarkan pun bisa hilang.

**Agar akun permanen**, sediakan URL Postgres gratis (Supabase/Neon) lalu isi
lewat **Manage app → Settings → Secrets**:

```toml
DATABASE_URL = "postgresql://user:sandi@host:5432/nama_db?sslmode=require"
```

Aplikasi otomatis memakai Postgres (tabel + akun demo dibuat sendiri) dan halaman
**Pengaturan** akan menampilkan **Mode: PostgreSQL**. Bila URL salah atau driver
belum ada, aplikasi tetap jalan dengan SQLite disertai peringatan. Driver
`psycopg2-binary` sudah tercantum di `requirements.txt`. Selengkapnya lihat
`PANDUAN_DEPLOY_STREAMLIT.md` (Langkah 4b) dan `README_decide_web.md` (bagian
*Akun permanen: Postgres*). Antarmuka kelas sengaja dibuat mirip
`MySQLDatabase` pada `decide.py`.
