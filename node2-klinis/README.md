# NODE 2 – Laptop B (data klinis kunjungan)

Laptop ini hanya menjalankan **satu container PostgreSQL** berisi database `klinis_db`:

| Isi                | Keterangan                                                                   |
| ------------------ | ---------------------------------------------------------------------------- |
| `kunjungan_klinis` | Fragmen F2: id_kunjungan, tanggal_kunjungan, keluhan, diagnosis, tindakan (10.000 baris) |
| `puskesmas`        | Salinan tabel referensi kecil (12 baris)                                     |
| Akses              | `analis` hanya baca. `petugas` baca/tulis/hapus.                             |

## Langkah

1. Nyalakan **Docker Desktop** dan tunggu sampai berstatus _Engine running_.
2. Di folder ini:
   ```powershell
   docker compose up -d
   docker ps
   ```
   Tunggu ±30 detik sampai `puskesmas_node2` berstatus **healthy**.
3. Catat IP laptop ini (IPv4 adapter **Wi-Fi**, bukan `172.x` / `192.168.56.x`):
   ```powershell
   ipconfig
   ```
   Berikan IP itu ke pemegang Laptop C (Global).
4. Buka port 5434. PowerShell **sebagai Administrator**:
   ```powershell
   New-NetFirewallRule -DisplayName "Postgres 5434" -Direction Inbound -Protocol TCP -LocalPort 5434 -Action Allow -Profile Any
   ```

> Ketiga laptop harus berada di jaringan yang sama. **Wi-Fi kampus biasanya memblokir komunikasi antar
> perangkat.** Pakai hotspot HP.

## Bukti untuk laporan (jalankan di laptop ini)

```powershell
docker ps
docker exec puskesmas_node2 psql -U admin -d klinis_db -P pager=off -c "\d kunjungan_klinis"
docker exec puskesmas_node2 psql -U admin -d klinis_db -P pager=off -c "SELECT inet_server_addr() AS ip_node2, COUNT(*) FROM kunjungan_klinis GROUP BY 1;"
```
Tabel `kunjungan_identitas` **tidak ada** di database ini.

## Demo "Node 2 mati"

```powershell
docker compose stop node2     # matikan
docker compose start node2    # nyalakan lagi
```
Saat mati, aplikasi di Laptop C tetap berjalan: data baru disimpan di antrean dan disinkronkan
otomatis begitu node ini hidup kembali.

## Catatan

- Akun database: `admin/admin123`, `petugas/petugas123`, `analis/analis123` (data sintetik, untuk demo).
- Untuk mengulang dari awal: `docker compose down -v` lalu `docker compose up -d`.
