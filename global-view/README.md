# GLOBAL VIEW – Laptop C (aplikasi web + view `kunjungan_lengkap`)

Laptop ini menjalankan **aplikasi Flask** dan **database global** (`global_db`). Database global
**tidak menyimpan data kunjungan**: isinya foreign table yang menunjuk ke Node 1 dan Node 2
(`postgres_fdw`), view gabungan `kunjungan_lengkap`, dan dua tabel antrean kecil untuk saat Node 2 mati.

```
 Laptop A: Node 1                Laptop C: GLOBAL + aplikasi web           Laptop B: Node 2
 identitas_db  (port 5433)  ◄──  global_db (port 5435)  ──►                klinis_db (port 5434)
 kunjungan_identitas (F1)        foreign table kunjungan_identitas          kunjungan_klinis (F2)
 puskesmas                       foreign table kunjungan_klinis
                                 VIEW kunjungan_lengkap = F1 ⋈ F2
                                 pending_klinis, pending_hapus
```

| Peran     | Jalur akses                                                               |
| --------- | ------------------------------------------------------------------------- |
| `petugas` | Lewat database Global (view gabungan, tambah, hapus) → diteruskan ke kedua node |
| `analis`  | Langsung ke Node 2 (hanya data klinis). Node 1 dan Global menolaknya.      |
| `admin`   | Hanya untuk halaman Status Node (mengecek tiap node langsung)              |

## Urutan menjalankan

1. **Laptop A** dan **Laptop B** dinyalakan lebih dulu (lihat `README.md` di paket masing-masing),
   lalu catat IP keduanya.
2. Di Laptop C, salin `.env.example` menjadi `.env` dan isi IP:
   ```powershell
   Copy-Item .env.example .env
   notepad .env
   ```
   Contoh isi: `NODE1_HOST=192.168.43.10` dan `NODE2_HOST=192.168.43.11`.
3. Cek Laptop C bisa menjangkau kedua node (harus `TcpTestSucceeded : True`):
   ```powershell
   Test-NetConnection <IP-Laptop-A> -Port 5433
   Test-NetConnection <IP-Laptop-B> -Port 5434
   ```
4. Nyalakan database global (Docker Desktop harus berjalan):
   ```powershell
   docker compose up -d
   docker ps
   ```
5. Siapkan Python dan jalankan aplikasi:
   ```powershell
   python -m venv .venv
   .venv\Scripts\Activate.ps1
   pip install -r requirements.txt
   python app/main.py
   ```
   Buka **http://localhost:5000**. Akun: `petugas / petugas123`, `analis / analis123`.

## Bukti untuk laporan (jalankan di Laptop C)

```powershell
# 1. Global tidak menyimpan data: hanya foreign table + view, dan alamat server remote
docker exec puskesmas_global psql -U admin -d global_db -P pager=off -c "\det+"
docker exec puskesmas_global psql -U admin -d global_db -P pager=off -c "SELECT srvname, srvoptions FROM pg_foreign_server;"
docker exec puskesmas_global psql -U admin -d global_db -P pager=off -c "\d+ kunjungan_lengkap"

# 2. Join lintas node: dua Foreign Scan ke dua server berbeda
docker exec puskesmas_global psql -U admin -d global_db -P pager=off -c "EXPLAIN (VERBOSE, COSTS OFF) SELECT * FROM kunjungan_lengkap WHERE id_kunjungan = 1;"

# 3. Hasil rekonstruksi
docker exec puskesmas_global psql -U admin -d global_db -P pager=off -c "SELECT * FROM kunjungan_lengkap WHERE id_kunjungan = 1;"
```
Pada langkah 2, `Remote SQL` pertama membaca `kunjungan_identitas` dari Node 1 dan yang kedua membaca
`kunjungan_klinis` dari Node 2. Jalankan juga bukti `\d` dan `docker ps` di Laptop A dan B untuk
menunjukkan tiap fragmen hanya ada di mesinnya sendiri.

## Demo

| Demo                  | Cara                                                                                      | Hasil                                                                 |
| --------------------- | ----------------------------------------------------------------------------------------- | --------------------------------------------------------------------- |
| Satu kunjungan utuh   | Login `petugas`, cari nomor `1`                                                            | Nama (Node 1) dan diagnosis (Node 2) tampil bersama                   |
| Analis dibatasi       | Login `analis`, cari `1`, klik **Uji Akses Node 1**                                        | Hanya data klinis; Node 1 menolak                                     |
| Node 2 mati           | Di Laptop B: `docker compose stop node2`, lalu tambah kunjungan                            | Identitas tersimpan, data klinis masuk antrean; sinkron otomatis saat `docker compose start node2` |
| Node 1 mati           | Di Laptop A: `docker compose stop node1`, lalu cari kunjungan                              | Peringatan Node 1 mati, data klinis tetap tampil; tambah/hapus ditolak |

## Mengganti IP (jaringan berubah)

IP laptop bisa berubah saat berpindah Wi-Fi/hotspot. Tanpa membuat ulang database:

```powershell
docker exec puskesmas_global psql -U admin -d global_db -c "ALTER SERVER node1_server OPTIONS (SET host '<IP-Laptop-A>');"
docker exec puskesmas_global psql -U admin -d global_db -c "ALTER SERVER node2_server OPTIONS (SET host '<IP-Laptop-B>');"
```
Ubah juga `.env`, lalu jalankan ulang `python app/main.py`.

## Batasan yang perlu diketahui

- **Tidak ada two-phase commit.** Tambah/hapus ke dua node dilakukan dalam satu transaksi dari database
  Global, tetapi PostgreSQL meng-commit tiap node berurutan. Kegagalan tepat di antara dua commit
  (sangat jarang) bisa meninggalkan data setengah jadi.
- **Nomor kunjungan bisa melompat** jika penyimpanan pernah gagal (nilai sequence tidak dikembalikan).
  Penyetelan ulang sequence setelah hapus dari versi sebelumnya dihapus karena sequence ada di Node 1
  dan tidak bisa disetel dari Global.
- Batas waktu sambungan ke node remote 2 detik (`connect_timeout`). Node yang mati ditampilkan sebagai
  pesan jelas, bukan error.
- Skrip di `init/` hanya berjalan saat volume masih kosong. Untuk mengulang: `docker compose down -v`.
- **Wi-Fi kampus biasanya memblokir komunikasi antar perangkat.** Pakai hotspot HP.

## Troubleshooting

| Masalah                                         | Solusi                                                                       |
| ----------------------------------------------- | ---------------------------------------------------------------------------- |
| `docker compose up` minta `NODE1_HOST`          | File `.env` belum dibuat (salin dari `.env.example`)                         |
| Halaman menampilkan "Node X tidak dapat diakses" | Cek `Test-NetConnection` ke node itu, `docker ps` di laptopnya, dan IP di `.env` |
| `docker` error `dockerDesktopLinuxEngine`        | Docker Desktop belum berjalan                                                |
| Semua data kosong / tabel tidak ada             | `docker compose down -v` lalu `docker compose up -d`                         |
