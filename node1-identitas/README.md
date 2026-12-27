# NODE 1 – Laptop A (data identitas pasien)

Laptop ini hanya menjalankan **satu container PostgreSQL** berisi database `identitas_db`:

| Isi                   | Keterangan                                                               |
| --------------------- | ------------------------------------------------------------------------ |
| `kunjungan_identitas` | Fragmen F1: id_kunjungan, id_puskesmas, nama_pasien, tanggal_lahir, alamat (10.000 baris) |
| `puskesmas`           | Tabel referensi kecil (12 baris)                                         |
| Akses                 | `petugas` boleh baca/tulis. **`analis` tidak boleh CONNECT.**            |

## Langkah

1. Nyalakan **Docker Desktop** dan tunggu sampai berstatus _Engine running_.
2. Di folder ini:
   ```powershell
   docker compose up -d
   docker ps
   ```
   Tunggu ±30 detik sampai `puskesmas_node1` berstatus **healthy** (10.000 baris dimuat otomatis).
3. Catat IP laptop ini (IPv4 adapter **Wi-Fi**, bukan `172.x` / `192.168.56.x`):
   ```powershell
   ipconfig
   ```
   Berikan IP itu ke pemegang Laptop C (Global).
4. Buka port 5433. PowerShell **sebagai Administrator**:
   ```powershell
   New-NetFirewallRule -DisplayName "Postgres 5433" -Direction Inbound -Protocol TCP -LocalPort 5433 -Action Allow -Profile Any
   ```

> Ketiga laptop harus berada di jaringan yang sama. **Wi-Fi kampus biasanya memblokir komunikasi antar
> perangkat** (ping gagal dengan `DestinationHostUnreachable`). Pakai hotspot HP.

## Bukti untuk laporan (jalankan di laptop ini)

```powershell
docker ps
docker exec puskesmas_node1 psql -U admin -d identitas_db -P pager=off -c "\d kunjungan_identitas"
docker exec puskesmas_node1 psql -U admin -d identitas_db -P pager=off -c "SELECT inet_server_addr() AS ip_node1, COUNT(*) FROM kunjungan_identitas GROUP BY 1;"
# analis ditolak di Node 1:
docker exec puskesmas_node1 psql -U analis -d identitas_db -c "SELECT 1;"
```
Tabel `kunjungan_klinis` **tidak ada** di database ini.

## Catatan

- Akun database: `admin/admin123`, `petugas/petugas123`, `analis/analis123` (data sintetik, hanya untuk demo).
- Skrip di folder `init/` hanya berjalan saat volume masih kosong. Untuk mengulang dari awal:
  `docker compose down -v` lalu `docker compose up -d` (data hasil uji ikut terhapus).
- Penomoran `id_kunjungan` dipegang node ini (sequence + trigger `trg_isi_id_kunjungan`).
