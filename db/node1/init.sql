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