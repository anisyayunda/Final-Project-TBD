-- NODE 2 (Laptop B) - database klinis_db
-- Fragmen F2 = kunjungan_klinis(id_kunjungan, tanggal_kunjungan, keluhan, diagnosis, tindakan)

CREATE TABLE puskesmas (
    id_puskesmas     INT PRIMARY KEY,
    nama_puskesmas   VARCHAR(100) NOT NULL,
    kabupaten_kota   VARCHAR(50)  NOT NULL
);

CREATE TABLE kunjungan_klinis (
    id_kunjungan       INT PRIMARY KEY,
    tanggal_kunjungan  DATE NOT NULL,
    keluhan            TEXT NOT NULL,
    diagnosis          VARCHAR(200) NOT NULL,
    tindakan           TEXT NOT NULL
);

CREATE INDEX idx_klinis_tanggal ON kunjungan_klinis(tanggal_kunjungan);
