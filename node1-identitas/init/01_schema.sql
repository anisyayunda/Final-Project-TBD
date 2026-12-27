-- NODE 1 (Laptop A) - database identitas_db
-- Fragmen F1 = kunjungan_identitas(id_kunjungan, id_puskesmas, nama_pasien, tanggal_lahir, alamat)

CREATE TABLE puskesmas (
    id_puskesmas     SERIAL PRIMARY KEY,
    nama_puskesmas   VARCHAR(100) NOT NULL,
    kabupaten_kota   VARCHAR(50)  NOT NULL
);

CREATE TABLE kunjungan_identitas (
    id_kunjungan   SERIAL PRIMARY KEY,
    id_puskesmas   INT NOT NULL REFERENCES puskesmas(id_puskesmas),
    nama_pasien    VARCHAR(100) NOT NULL,
    tanggal_lahir  DATE NOT NULL,
    alamat         TEXT NOT NULL
);

CREATE INDEX idx_identitas_puskesmas ON kunjungan_identitas(id_puskesmas);

-- Penomoran id_kunjungan tetap dipegang Node 1. Insert dari database Global lewat
-- postgres_fdw mengirim id_kunjungan = NULL (default remote tidak ikut berlaku),
-- jadi trigger ini mengisinya dari sequence milik Node 1. Nama sequence wajib memakai
-- schema (public.) karena postgres_fdw menjalankan sesi remote dengan search_path kosong.
CREATE FUNCTION isi_id_kunjungan() RETURNS trigger AS $$
BEGIN
  IF NEW.id_kunjungan IS NULL THEN
    NEW.id_kunjungan := nextval('public.kunjungan_identitas_id_kunjungan_seq');
  END IF;
  RETURN NEW;
END;
$$ LANGUAGE plpgsql;

CREATE TRIGGER trg_isi_id_kunjungan
  BEFORE INSERT ON kunjungan_identitas
  FOR EACH ROW EXECUTE FUNCTION isi_id_kunjungan();
