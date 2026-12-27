COPY puskesmas FROM '/data/puskesmas.csv' WITH (FORMAT csv, HEADER true);
COPY kunjungan_identitas FROM '/data/kunjungan_identitas.csv' WITH (FORMAT csv, HEADER true);

SELECT setval('puskesmas_id_puskesmas_seq', (SELECT MAX(id_puskesmas) FROM puskesmas));
SELECT setval('kunjungan_identitas_id_kunjungan_seq', (SELECT MAX(id_kunjungan) FROM kunjungan_identitas));
