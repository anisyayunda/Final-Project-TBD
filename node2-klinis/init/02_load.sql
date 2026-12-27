COPY puskesmas FROM '/data/puskesmas.csv' WITH (FORMAT csv, HEADER true);
COPY kunjungan_klinis FROM '/data/kunjungan_klinis.csv' WITH (FORMAT csv, HEADER true);
