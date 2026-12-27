-- NODE 1 (identitas_db): analis DILARANG masuk. Hanya petugas (dan admin) yang boleh.

DO $$
BEGIN
  IF NOT EXISTS (SELECT FROM pg_roles WHERE rolname = 'analis') THEN
    CREATE ROLE analis LOGIN PASSWORD 'analis123';
  END IF;
  IF NOT EXISTS (SELECT FROM pg_roles WHERE rolname = 'petugas') THEN
    CREATE ROLE petugas LOGIN PASSWORD 'petugas123';
  END IF;
END $$;

-- Cabut izin connect bawaan (PUBLIC), lalu beri hanya ke petugas.
-- analis sengaja tidak diberi apa-apa di Node 1.
REVOKE CONNECT ON DATABASE identitas_db FROM PUBLIC;
GRANT CONNECT ON DATABASE identitas_db TO petugas;

GRANT USAGE ON SCHEMA public TO petugas;
GRANT SELECT, INSERT, UPDATE, DELETE ON kunjungan_identitas TO petugas;
GRANT SELECT ON puskesmas TO petugas;
GRANT USAGE, SELECT, UPDATE ON SEQUENCE kunjungan_identitas_id_kunjungan_seq TO petugas;
