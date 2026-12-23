-- Node 2 (klinis_db): data klinis, analis boleh baca di sini

-- Buat role hanya jika belum ada (supaya aman dijalankan ulang)
DO $$
BEGIN
  IF NOT EXISTS (SELECT FROM pg_roles WHERE rolname = 'analis') THEN
    CREATE ROLE analis LOGIN PASSWORD 'analis123';
  END IF;
  IF NOT EXISTS (SELECT FROM pg_roles WHERE rolname = 'petugas') THEN
    CREATE ROLE petugas LOGIN PASSWORD 'petugas123';
  END IF;
END $$;

GRANT CONNECT ON DATABASE klinis_db TO analis, petugas;
GRANT USAGE ON SCHEMA public TO analis, petugas;

-- Analis: hanya membaca
GRANT SELECT ON kunjungan_klinis, puskesmas TO analis;

-- Petugas: membaca, menulis, dan menghapus data klinis
GRANT SELECT, INSERT, UPDATE, DELETE ON kunjungan_klinis TO petugas;
GRANT SELECT ON puskesmas TO petugas;