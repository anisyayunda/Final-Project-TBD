# Kunjungan Puskesmas DI Yogyakarta: Database Terdistribusi

Mini project Basis Data, Kelompok 2. Aplikasi ini memisahkan **data identitas pasien** dari **data klinis** ke dua server database yang berbeda (fragmentasi vertikal), lalu menggabungkannya kembali lewat view global.

- **Petugas** melihat data lengkap: identitas dan klinis.
- **Analis** hanya membaca data klinis, sehingga tidak tahu siapa pasiennya. Batasan ini dijaga oleh `GRANT` di database, bukan hanya disembunyikan di aplikasi.
- **Data:** 12 puskesmas di 5 kabupaten/kota dan 10.000 kunjungan. Semua data pasien sintetik.

## Arsitektur

Sistem berjalan di 3 laptop:

```
   Laptop A                    Laptop C                    Laptop B
+----------------+     +-----------------------+     +----------------+
| NODE 1         |     | GLOBAL VIEW           |     | NODE 2         |
| identitas_db   |<----| global_db             |---->| klinis_db      |
| port 5433      |     | port 5435             |     | port 5434      |
|                |     |                       |     |                |
| kunjungan_     |     | VIEW kunjungan_lengkap|     | kunjungan_     |
| identitas      |     | = Node 1 JOIN Node 2  |     | klinis         |
| puskesmas      |     | + aplikasi web (5000) |     | puskesmas      |
+----------------+     +-----------------------+     +----------------+
```

Database global tidak menyimpan salinan data kunjungan. Isinya *foreign table* (`postgres_fdw`) yang menunjuk ke kedua node, view `kunjungan_lengkap`, dan dua tabel antrean kecil untuk saat Node 2 mati.

| Peran | Jalur akses |
|---|---|
| `petugas` | Lewat database global, diteruskan ke Node 1 dan Node 2 |
| `analis` | Langsung ke Node 2. Ditolak di Node 1 dan database global |
| `admin` | Hanya dipakai aplikasi untuk mengecek status tiap node |

**Teknologi:** PostgreSQL 16, `postgres_fdw`, Docker Compose, Python (Flask, psycopg2), Bootstrap 5.

## Isi zip

```
node1-identitas/          Laptop A
|-- docker-compose.yml
|-- init/                 skema, muat data, hak akses
`-- data/                 puskesmas.csv, kunjungan_identitas.csv

node2-klinis/             Laptop B
|-- docker-compose.yml
|-- init/                 skema, muat data, hak akses
`-- data/                 puskesmas.csv, kunjungan_klinis.csv

global-view/              Laptop C
|-- docker-compose.yml
|-- .env.example          contoh pengaturan IP Node 1 dan Node 2
|-- requirements.txt
|-- init/01_global.sql    foreign table, view global, hak akses
`-- app/
    |-- main.py           halaman web dan login
    |-- db.py             akses database dan penanganan node mati
    |-- templates/
    `-- static/
```

Tiap folder juga punya `README.md` sendiri dengan penjelasan yang lebih rinci.

## Rancangan data

Kedua pecahan memakai kunci yang sama, `id_kunjungan`.

| Tabel | Lokasi | Kolom |
|---|---|---|
| `kunjungan_identitas` | Node 1 | `id_kunjungan`, `id_puskesmas`, `nama_pasien`, `tanggal_lahir`, `alamat` |
| `kunjungan_klinis` | Node 2 | `id_kunjungan`, `tanggal_kunjungan`, `keluhan`, `diagnosis`, `tindakan` |
| `puskesmas` | Node 1 dan Node 2 | `id_puskesmas`, `nama_puskesmas`, `kabupaten_kota` |

View global menyambungkannya kembali:

```sql
CREATE VIEW kunjungan_lengkap AS
SELECT i.id_kunjungan, i.id_puskesmas, i.nama_pasien, i.tanggal_lahir, i.alamat,
       k.tanggal_kunjungan, k.keluhan, k.diagnosis, k.tindakan
FROM kunjungan_identitas i
JOIN kunjungan_klinis k USING (id_kunjungan);
```

## Hak akses

| Peran | Node 1 | Node 2 | Global |
|---|---|---|---|
| `petugas` | Baca, tambah, ubah, hapus | Baca, tambah, ubah, hapus | Baca view, tambah, ubah, hapus |
| `analis` | Ditolak (tanpa izin `CONNECT`) | Hanya `SELECT` | Tidak punya akun |

Aturan utamanya ada di `init/03_roles.sql` pada tiap node:

```sql
-- Node 1: analis sengaja tidak diberi izin apa pun
REVOKE CONNECT ON DATABASE identitas_db FROM PUBLIC;
GRANT CONNECT ON DATABASE identitas_db TO petugas;

-- Node 2: analis hanya boleh membaca
GRANT SELECT ON kunjungan_klinis, puskesmas TO analis;
```

## Fitur aplikasi

| Halaman | Petugas | Analis |
|---|---|---|
| Dashboard | Ringkasan, kunjungan terbaru, sebaran per wilayah | Tidak tersedia |
| Cari Kunjungan / Data Klinis | Identitas dan data klinis | Data klinis, rekap diagnosis, 10 pemeriksaan terbaru |
| Tambah Kunjungan | Tersedia | Tidak tersedia |
| Hapus Kunjungan | Tersedia dari hasil pencarian | Tidak tersedia |
| Cek pembatasan akses | Tidak tersedia | Mencoba membaca Node 1 untuk menunjukkan penolakan database |
| Status Layanan (Status Node) | Tersedia | Tersedia |

## Cara menjalankan

**Kebutuhan:** Docker Desktop di ketiga laptop, dan Python 3 di Laptop C.

Ketiga laptop harus bisa saling terhubung. Pilih salah satu:

- **Satu Wi-Fi atau hotspot:** pakai IPv4 adapter Wi-Fi dari `ipconfig`.
- **Jaringan berbeda:** pasang Tailscale di ketiga laptop dalam satu tailnet, lalu pakai IP dari `tailscale ip -4`.

### 1. Laptop A: Node 1

Di folder `node1-identitas`:

```powershell
docker compose up -d
docker ps
```

Tunggu sampai `puskesmas_node1` berstatus **healthy**. Lalu buka port lewat PowerShell sebagai administrator:

```powershell
New-NetFirewallRule -DisplayName "Postgres 5433" -Direction Inbound -Protocol TCP -LocalPort 5433 -Action Allow -Profile Any
```

### 2. Laptop B: Node 2

Di folder `node2-klinis`:

```powershell
docker compose up -d
docker ps
```

Tunggu sampai `puskesmas_node2` berstatus **healthy**. Lalu buka port lewat PowerShell sebagai administrator:

```powershell
New-NetFirewallRule -DisplayName "Postgres 5434" -Direction Inbound -Protocol TCP -LocalPort 5434 -Action Allow -Profile Any
```

### 3. Laptop C: view global dan aplikasi

Di folder `global-view`, buat file `.env`:

```powershell
Copy-Item .env.example .env
notepad .env
```

Isi dengan IP Laptop A dan B, biarkan baris lain:

```
NODE1_HOST=IP_LAPTOP_A
NODE2_HOST=IP_LAPTOP_B
```

Nyalakan database global, lalu tes sambungannya. Keduanya harus menjawab `accepting connections`:

```powershell
docker compose up -d
docker exec puskesmas_global pg_isready -h IP_LAPTOP_A -p 5433
docker exec puskesmas_global pg_isready -h IP_LAPTOP_B -p 5434
```

Jalankan aplikasi:

```powershell
python -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
.venv\Scripts\python app/main.py
```

Buka `http://localhost:5000` di Laptop C.

| Peran | Username | Password |
|---|---|---|
| Petugas | `petugas` | `petugas123` |
| Analis | `analis` | `analis123` |

### Kalau IP berubah

`.env` hanya dibaca database global saat pertama kali dibuat. Kalau IP berubah setelah itu, ubah `.env`, jalankan dua perintah ini, lalu jalankan ulang aplikasi:

```powershell
docker exec puskesmas_global psql -U admin -d global_db -c "ALTER SERVER node1_server OPTIONS (SET host 'IP_LAPTOP_A');"
docker exec puskesmas_global psql -U admin -d global_db -c "ALTER SERVER node2_server OPTIONS (SET host 'IP_LAPTOP_B');"
```

## Demo

| No. | Demo | Cara | Hasil |
|---|---|---|---|
| 1 | **Wajib 1:** satu kunjungan utuh | Login `petugas`, cari nomor `1` | Identitas (Node 1) dan data klinis (Node 2) tampil bersama |
| 2 | Tambah kunjungan | Isi formulir **Tambah Kunjungan**, simpan | Baris di kedua node bertambah satu dengan `id_kunjungan` yang sama |
| 3 | **Wajib 2:** hak akses analis | Login `analis`, cari `1`, klik **Cek pembatasan akses** | Hanya data klinis yang tampil, Node 1 menolak akses |
| 4 | **Wajib 3:** Node 1 mati | Di Laptop A: `docker compose stop node1`, lalu cari `1` sebagai analis dan petugas | Data klinis tetap terbaca, identitas tidak tersedia |

Nyalakan lagi Node 1 dengan `docker compose start node1`.

Bukti bahwa view global membaca dari dua server berbeda (jalankan di Laptop C):

```powershell
docker exec puskesmas_global psql -U admin -d global_db -P pager=off -c "EXPLAIN (VERBOSE, COSTS OFF) SELECT * FROM kunjungan_lengkap WHERE id_kunjungan = 1;"
```

Hasilnya menampilkan dua `Foreign Scan`: satu ke `kunjungan_identitas`, satu ke `kunjungan_klinis`.

## Perilaku saat node mati

| Kegiatan | Node 1 mati | Node 2 mati |
|---|---|---|
| Analis membaca data klinis | Normal | Tidak tersedia |
| Petugas mencari kunjungan | Hanya data klinis, dengan pesan | Hanya identitas, dengan pesan |
| Tambah kunjungan | Ditolak, tidak ada data tersimpan | Identitas tersimpan, data klinis masuk antrean |
| Hapus kunjungan | Ditolak, tidak ada data terhapus | Identitas terhapus, penghapusan klinis masuk antrean |

Tambah kunjungan ditolak saat Node 1 mati karena `id_kunjungan` dibuat oleh Node 1. Antrean dikirim ke Node 2 saat aplikasi dibuka lagi setelah node itu hidup.

## Batasan

- **Tanpa two-phase commit.** Penyimpanan ke dua node memakai satu transaksi dari database global, tetapi tiap node di-commit berurutan. Kegagalan tepat di antara dua commit bisa meninggalkan data yang tidak lengkap. Peluangnya kecil.
- **Nomor kunjungan bisa melompat**, karena nomor dari data yang gagal disimpan atau dihapus tidak dipakai ulang.
- **Batas sambungan antar node 2 detik.** Pada jaringan lambat, node yang hidup bisa terbaca mati.
- **Tampilan butuh internet** di Laptop C, karena Bootstrap, ikon, dan font diambil dari CDN.
- **Password tertulis di kode** dan hanya cocok untuk demo. Jangan buka port database ke internet.

## Masalah umum

| Masalah | Solusi |
|---|---|
| `docker compose up` meminta `NODE1_HOST` | Buat file `.env` dari `.env.example` |
| `pg_isready` menjawab `no response` | Cek jaringan atau Tailscale, status container di laptop node, dan aturan firewall |
| `pg_isready` berhasil tetapi aplikasi menyebut node mati | IP di database global masih lama. Jalankan `ALTER SERVER` |
| Error `dockerDesktopLinuxEngine` | Docker Desktop belum berjalan |
| Ingin mengulang data dari awal | Jalankan `docker compose down -v`, lalu `docker compose up -d` di **ketiga** laptop supaya isi kedua node tetap cocok. Semua data hasil uji terhapus permanen |
