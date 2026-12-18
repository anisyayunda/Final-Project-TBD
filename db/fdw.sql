-- Jalankan di identitas_db (Node 1)
CREATE EXTENSION IF NOT EXISTS postgres_fdw;

DROP SERVER IF EXISTS node2_server CASCADE;

CREATE SERVER node2_server
  FOREIGN DATA WRAPPER postgres_fdw
  OPTIONS (host 'node2', port '5432', dbname 'klinis_db');

CREATE USER MAPPING FOR admin
  SERVER node2_server
  OPTIONS (user 'admin', password 'admin123');

CREATE FOREIGN TABLE kunjungan_klinis_remote (
    id_kunjungan       INT,
    tanggal_kunjungan  DATE,
    keluhan            TEXT,
    diagnosis          VARCHAR(200),
    tindakan           TEXT
) SERVER node2_server
  OPTIONS (schema_name 'public', table_name 'kunjungan_klinis');

CREATE OR REPLACE VIEW kunjungan_lengkap AS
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
JOIN kunjungan_klinis_remote k USING (id_kunjungan);