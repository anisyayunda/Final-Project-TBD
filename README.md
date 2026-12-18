# Final Project Basis Data – Kelompok 2

**Database Terdistribusi: Kunjungan Puskesmas DI Yogyakarta**

Aplikasi web yang menyimpan data kunjungan puskesmas di **dua node PostgreSQL** dengan
**fragmentasi vertikal**: kolom identitas pasien disimpan di Node 1, kolom klinis di Node 2.
Kedua pecahan disambung kembali lewat `id_kunjungan` yang sama, dan hak akses tiap peran
diatur langsung di database dengan `GRANT`.

---

## Rancangan

```
                    ┌──────────────────────────┐
                    │   Aplikasi Web (Flask)   │
                    │   http://localhost:5000  │
                    └──────┬────────────┬──────┘
          petugas          │            │   petugas / analis
                           ▼            ▼
┌──────────────────────────────┐   ┌──────────────────────────────┐
│ Node 1 – identitas_db (5433) │   │ Node 2 – klinis_db (5434)    │
│                              │   │                              │
│ kunjungan_identitas          │   │ kunjungan_klinis             │
│   id_kunjungan (PK)          │   │   id_kunjungan (PK)          │
│   id_puskesmas               │   │   tanggal_kunjungan          │
│   nama_pasien                │   │   keluhan                    │
│   tanggal_lahir              │   │   diagnosis                  │
│   alamat                     │   │   tindakan                   │
│ puskesmas                    │   │ puskesmas                    │
│                              │   │                              │
│ kunjungan_klinis_remote ─────┼──►│ (dibaca lewat postgres_fdw)  │
│   (foreign table)            │   │                              │
│ VIEW kunjungan_lengkap       │   │                              │
│  = identitas JOIN klinis     │   │                              │
└──────────────────────────────┘   └──────────────────────────────┘
```

| Komponen                   | Isi                                                                               |
| -------------------------- | --------------------------------------------------------------------------------- |
| Node 1 (`puskesmas_node1`) | Data identitas pasien + foreign table ke Node 2 + view global `kunjungan_lengkap` |
| Node 2 (`puskesmas_node2`) | Data klinis kunjungan                                                             |
| `puskesmas`                | Tabel kecil (12 baris) yang disalin di kedua node                                 |
| Kunci penghubung           | `id_kunjungan` sama di kedua node                                                 |

### Hak akses per peran

| Peran     | Node 1 (identitas)     | Node 2 (klinis)        | Keterangan                                     |
| --------- | ---------------------- | ---------------------- | ---------------------------------------------- |
| `petugas` | SELECT, INSERT, UPDATE | SELECT, INSERT, UPDATE | Melihat data lengkap, menambah kunjungan       |
| `analis`  | **Tidak bisa CONNECT** | SELECT saja            | Hanya data klinis, tidak tahu identitas pasien |

Aplikasi login ke database **sebagai user `petugas` atau `analis`**, sehingga pembatasan akses
dijaga oleh database itu sendiri, bukan hanya disembunyikan di tampilan aplikasi.

---

## Struktur Folder

```
Final-Project-TBD/
├── docker-compose.yml       # 2 container PostgreSQL 16 + skrip init otomatis
├── requirements.txt         # library Python
├── app/
│   ├── main.py              # route Flask (login, cari, tambah, status node)
│   ├── db.py                # koneksi ke 2 node + semua query
│   └── templates/           # halaman HTML (Jinja2)
├── data/
│   ├── generate_data.py     # generator data sintetik (Faker)
│   ├── puskesmas.csv
│   ├── kunjungan_identitas.csv
│   └── kunjungan_klinis.csv
└── db/
    ├── node1/init.sql       # tabel Node 1
    ├── node1/load.sql       # muat CSV + setval sequence
    ├── node2/init.sql       # tabel Node 2
    ├── node2/load.sql       # muat CSV
    ├── fdw.sql              # postgres_fdw, foreign table, view kunjungan_lengkap
    ├── roles_node1.sql      # role & GRANT Node 1
    └── roles_node2.sql      # role & GRANT Node 2
```

---

## Prasyarat

- [Docker Desktop](https://www.docker.com/products/docker-desktop/) (sudah berjalan)
- Python 3.10 atau lebih baru
- Git

---

## Cara Menjalankan

Semua perintah dijalankan dari **folder utama proyek** (yang berisi `docker-compose.yml`).

### 1. Nyalakan kedua node database

```bash
docker compose up -d
```

Tunggu ±20 detik, lalu cek:

```bash
docker compose ps
```

Kedua container (`puskesmas_node1` dan `puskesmas_node2`) harus berstatus **Up (healthy)**.

Saat pertama kali dijalankan, Docker otomatis menjalankan skrip di `db/` secara berurutan:

| Node 1                                    | Node 2                              |
| ----------------------------------------- | ----------------------------------- |
| 1. `init.sql` – buat tabel                | 1. `init.sql` – buat tabel          |
| 2. `load.sql` – muat CSV, setval sequence | 2. `load.sql` – muat CSV            |
| 3. `fdw.sql` – foreign table + view       | 3. `roles_node2.sql` – role & GRANT |
| 4. `roles_node1.sql` – role & GRANT       |                                     |

### 2. Siapkan Python

Windows (PowerShell):

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

macOS / Linux:

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

> Jika PowerShell menolak menjalankan `Activate.ps1`, jalankan sekali:
> `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned`

### 3. Jalankan aplikasi

```bash
python app/main.py
```

Buka **http://localhost:5000**. Tekan `Ctrl+C` di terminal untuk menghentikan aplikasi.

---

## Akun Demo

| Username  | Password     | Bisa mengakses                                                                    |
| --------- | ------------ | --------------------------------------------------------------------------------- |
| `petugas` | `petugas123` | Cari kunjungan (data lengkap), tambah kunjungan, status node                      |
| `analis`  | `analis123`  | Cari kunjungan (data klinis saja), rekap diagnosis, uji akses Node 1, status node |
| `admin`   | `admin123`   | Hanya untuk akses database langsung (superuser), bukan untuk login aplikasi       |

---

## Cara Mengisi Data Awal

Data awal sudah tersedia di folder `data/` dan **dimuat otomatis** saat container pertama kali dibuat.

| Data      | Jumlah                                                                                           |
| --------- | ------------------------------------------------------------------------------------------------ |
| Puskesmas | 12, tersebar di 5 kabupaten/kota DIY (Kota Yogyakarta, Sleman, Bantul, Kulon Progo, Gunungkidul) |
| Kunjungan | 10.000 (identitas di Node 1, klinis di Node 2, `id_kunjungan` 1–10000)                           |

Semua data **sintetik**, dibuat dengan [Faker](https://faker.readthedocs.io/) (locale `id_ID`).
Tidak ada data pribadi orang asli.

### Membuat ulang data

```bash
pip install -r requirements.txt
python data/generate_data.py
```

Lalu buat ulang database supaya CSV baru dimuat:

```bash
docker compose down -v
docker compose up -d
```

> **Penting:** skrip init hanya berjalan jika volume database masih kosong.
> Opsi `-v` menghapus volume lama sehingga semua skrip dijalankan ulang dari awal.

### Cek data lewat terminal

```bash
docker exec -it puskesmas_node1 psql -U admin -d identitas_db -P pager=off \
  -c "SELECT * FROM kunjungan_lengkap LIMIT 3;"
```

---

## Demo Wajib

### Demo 1 – Menampilkan satu kunjungan utuh dari kedua node

1. Login sebagai `petugas`.
2. Menu **Cari Kunjungan**, masukkan nomor `1`.
3. Identitas (Node 1) dan data klinis (Node 2) tampil bersama, diambil lewat view global
   `kunjungan_lengkap`.

Menambah kunjungan baru: menu **Tambah Kunjungan**. Identitas dan data klinis disimpan dalam
**satu transaksi** di Node 1 (data klinis dikirim ke Node 2 lewat foreign table
`kunjungan_klinis_remote`). Jika Node 2 gagal, seluruh transaksi dibatalkan sehingga tidak ada
data setengah jadi.

### Demo 2 – Analis hanya boleh membaca Node 2

1. Login sebagai `analis`.
2. Cari kunjungan nomor `1`: hanya data klinis yang tampil, tanpa nama dan alamat.
3. Klik menu **Uji Akses Node 1**: muncul pesan
   _"Ditolak oleh database: Peran 'analis' tidak memiliki izin mengakses Node 1."_

Bukti langsung di database:

```bash
# analis ditolak di Node 1
docker exec -it puskesmas_node1 psql -U analis -d identitas_db -c "SELECT 1;"
# -> FATAL: permission denied for database "identitas_db"

# analis bisa membaca Node 2
docker exec -it puskesmas_node2 psql -U analis -d klinis_db -c "SELECT COUNT(*) FROM kunjungan_klinis;"
```

### Demo 3 – Node 1 dimatikan

```bash
docker stop puskesmas_node1
```

| Halaman                  | Hasil                                                                                |
| ------------------------ | ------------------------------------------------------------------------------------ |
| Analis – cari kunjungan  | Tetap berjalan, data klinis terbaca dari Node 2                                      |
| Petugas – cari kunjungan | Pesan _"Data identitas tidak tersedia karena Node 1 mati"_, data klinis tetap tampil |
| Status Node              | Node 1 **Mati**, Node 2 **Hidup**                                                    |

Nyalakan kembali:

```bash
docker start puskesmas_node1
```

---

## Catatan Teknis

- **Foreign table & view global.** `fdw.sql` membuat server `node2_server` (postgres_fdw), foreign
  table `kunjungan_klinis_remote`, dan view `kunjungan_lengkap` yang men-JOIN identitas lokal
  dengan klinis remote berdasarkan `id_kunjungan`.
- **Sequence.** `id_kunjungan` di Node 1 memakai `SERIAL`. Karena data awal dimuat dengan id
  1–10000, `load.sql` memajukan sequence dengan `setval` agar kunjungan baru tidak bentrok.
- **Nomor kunjungan bisa melompat.** Jika penyimpanan pernah gagal (misalnya Node 2 mati),
  nilai sequence yang sudah terpakai tidak dikembalikan. Ini perilaku normal PostgreSQL;
  tidak ada data yang hilang.
- **Timeout koneksi.** Aplikasi memakai `connect_timeout=2` sehingga node yang mati cepat
  terdeteksi dan ditampilkan sebagai pesan yang jelas, bukan error.
- **Port.** Node 1 di `localhost:5433`, Node 2 di `localhost:5434`. Bisa diubah lewat
  environment variable `NODE1_HOST`, `NODE1_PORT`, `NODE2_HOST`, `NODE2_PORT`.

---

## Troubleshooting

| Masalah                                   | Solusi                                                                                   |
| ----------------------------------------- | ---------------------------------------------------------------------------------------- |
| `No module named 'flask'`                 | Aktifkan `.venv` lalu `pip install -r requirements.txt`                                  |
| Data tidak muncul / tabel kosong          | `docker compose down -v` lalu `docker compose up -d`                                     |
| Port 5433/5434 sudah dipakai              | Matikan PostgreSQL lain, atau ubah port di `docker-compose.yml` dan environment variable |
| Tampilan `(END)` di psql                  | Tekan `q`, atau tambahkan `-P pager=off`                                                 |
| Semua halaman error "tidak dapat diakses" | Pastikan Docker Desktop berjalan dan `docker compose ps` menunjukkan _healthy_           |

---

## Anggota Kelompok

| Nama | NIM | Bagian                                     |
| ---- | --- | ------------------------------------------ |
|      |     | Infrastruktur (Docker, postgres_fdw, view) |
|      |     | Data (generator Faker)                     |
|      |     | Keamanan (role & GRANT)                    |
|      |     | Backend & database                         |
|      |     | Frontend & Status Node                     |
