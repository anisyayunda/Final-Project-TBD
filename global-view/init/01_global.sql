-- GLOBAL (Laptop C) - database global_db
-- Database ini TIDAK menyimpan data kunjungan. Isinya hanya:
--   * foreign table yang menunjuk ke Node 1 dan Node 2 (postgres_fdw)
--   * view global kunjungan_lengkap = identitas JOIN klinis
--   * antrean sinkronisasi (pending_*) saat Node 2 mati
-- Alamat Node 1/Node 2 dibaca dari environment variable (file .env).

\getenv node1_host NODE1_HOST
\getenv node1_port NODE1_PORT
\getenv node2_host NODE2_HOST
\getenv node2_port NODE2_PORT

CREATE EXTENSION IF NOT EXISTS postgres_fdw;

-- ---------- Role ----------
DO $$
BEGIN
  IF NOT EXISTS (SELECT FROM pg_roles WHERE rolname = 'petugas') THEN
    CREATE ROLE petugas LOGIN PASSWORD 'petugas123';
  END IF;
END $$;

-- ---------- Server remote ----------
-- connect_timeout: node yang mati terdeteksi dalam 2 detik, tidak menggantung.
CREATE SERVER node1_server
  FOREIGN DATA WRAPPER postgres_fdw
  OPTIONS (host :'node1_host', port :'node1_port', dbname 'identitas_db', connect_timeout '2');

CREATE SERVER node2_server
  FOREIGN DATA WRAPPER postgres_fdw
  OPTIONS (host :'node2_host', port :'node2_port', dbname 'klinis_db', connect_timeout '2');

-- Pemetaan user: user lokal -> user di node remote
CREATE USER MAPPING FOR admin   SERVER node1_server OPTIONS (user 'admin',   password 'admin123');
CREATE USER MAPPING FOR admin   SERVER node2_server OPTIONS (user 'admin',   password 'admin123');
CREATE USER MAPPING FOR petugas SERVER node1_server OPTIONS (user 'petugas', password 'petugas123');
CREATE USER MAPPING FOR petugas SERVER node2_server OPTIONS (user 'petugas', password 'petugas123');

-- ---------- Foreign table (tanpa data lokal) ----------
CREATE FOREIGN TABLE kunjungan_identitas (
    id_kunjungan   INT,
    id_puskesmas   INT,
    nama_pasien    VARCHAR(100),
    tanggal_lahir  DATE,
    alamat         TEXT
) SERVER node1_server OPTIONS (schema_name 'public', table_name 'kunjungan_identitas');

CREATE FOREIGN TABLE kunjungan_klinis (
    id_kunjungan       INT,
    tanggal_kunjungan  DATE,
    keluhan            TEXT,
    diagnosis          VARCHAR(200),
    tindakan           TEXT
) SERVER node2_server OPTIONS (schema_name 'public', table_name 'kunjungan_klinis');

-- Tabel referensi puskesmas dibaca dari Node 1
CREATE FOREIGN TABLE puskesmas (
    id_puskesmas    INT,
    nama_puskesmas  VARCHAR(100),
    kabupaten_kota  VARCHAR(50)
) SERVER node1_server OPTIONS (schema_name 'public', table_name 'puskesmas');

-- ---------- View global (rekonstruksi R = F1 JOIN F2) ----------
CREATE VIEW kunjungan_lengkap AS
SELECT
    i.id_kunjungan,
    i.id_puskesmas,
    i.nama_pasien,
    i.tanggal_lahir,
    i.alamat,
    k.tanggal_kunjungan,
    k.keluhan,
    k.diagnosis,
    k.tindakan
FROM kunjungan_identitas i
JOIN kunjungan_klinis k USING (id_kunjungan);

-- ---------- Antrean saat Node 2 mati (satu-satunya data lokal) ----------
CREATE TABLE pending_klinis (
    id_kunjungan       INT PRIMARY KEY,
    tanggal_kunjungan  DATE NOT NULL,
    keluhan            TEXT NOT NULL,
    diagnosis          VARCHAR(200) NOT NULL,
    tindakan           TEXT NOT NULL,
    dibuat_pada        TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE pending_hapus (
    id_kunjungan  INT PRIMARY KEY,
    dihapus_pada  TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- ---------- Hak akses: hanya petugas ----------
REVOKE CONNECT ON DATABASE global_db FROM PUBLIC;
GRANT CONNECT ON DATABASE global_db TO petugas;
GRANT USAGE ON SCHEMA public TO petugas;

GRANT SELECT ON kunjungan_lengkap, puskesmas TO petugas;
GRANT SELECT, INSERT, UPDATE, DELETE ON kunjungan_identitas, kunjungan_klinis TO petugas;
GRANT SELECT, INSERT, DELETE ON pending_klinis, pending_hapus TO petugas;
