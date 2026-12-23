-- Node 1 (identitas_db): data identitas, analis DILARANG masuk

DO $$
BEGIN
  IF NOT EXISTS (SELECT FROM pg_roles WHERE rolname = 'analis') THEN
    CREATE ROLE analis LOGIN PASSWORD 'analis123';
  END IF;
  IF NOT EXISTS (SELECT FROM pg_roles WHERE rolname = 'petugas') THEN
    CREATE ROLE petugas LOGIN PASSWORD 'petugas123';
  END IF;
END $$;

-- Cabut izin connect bawaan (PUBLIC), lalu beri hanya ke petugas
REVOKE CONNECT ON DATABASE identitas_db FROM PUBLIC;
GRANT CONNECT ON DATABASE identitas_db TO petugas;
-- analis sengaja tidak diberi apa-apa di Node 1

GRANT USAGE ON SCHEMA public TO petugas;
GRANT SELECT, INSERT, UPDATE, DELETE ON kunjungan_identitas TO petugas;
GRANT SELECT, INSERT, DELETE ON pending_klinis TO petugas;
GRANT SELECT, INSERT, DELETE ON pending_hapus TO petugas;
GRANT SELECT ON puskesmas TO petugas;
GRANT USAGE, SELECT, UPDATE ON SEQUENCE kunjungan_identitas_id_kunjungan_seq TO petugas;

-- Agar petugas bisa memakai view global (butuh fdw.sql sudah dijalankan)
GRANT SELECT ON kunjungan_lengkap, kunjungan_klinis_remote TO petugas;

-- Agar petugas bisa menambah & menghapus data klinis di Node 2 lewat foreign table
-- (insert/delete identitas + klinis dalam satu transaksi di Node 1)
GRANT INSERT, DELETE ON kunjungan_klinis_remote TO petugas;

CREATE USER MAPPING IF NOT EXISTS FOR petugas
  SERVER node2_server
  OPTIONS (user 'petugas', password 'petugas123');