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

-- Antrean sinkronisasi data klinis saat Node 2 sedang mati
CREATE TABLE IF NOT EXISTS pending_klinis (
    id_kunjungan       INT PRIMARY KEY REFERENCES kunjungan_identitas(id_kunjungan) ON DELETE CASCADE,
    tanggal_kunjungan  DATE NOT NULL,
    keluhan            TEXT NOT NULL,
    diagnosis          VARCHAR(100) NOT NULL,
    tindakan           VARCHAR(150) NOT NULL,
    dibuat_pada        TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Antrean penghapusan data klinis saat Node 2 sedang mati
CREATE TABLE IF NOT EXISTS pending_hapus (
    id_kunjungan  INT PRIMARY KEY,
    dihapus_pada  TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);