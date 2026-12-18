import csv
import random
from datetime import date, timedelta
from faker import Faker

# Set seed supaya hasilnya konsisten tiap kali dijalankan
random.seed(42)
fake = Faker('id_ID')
Faker.seed(42)

# ==========================================
# 1. Buat 12 puskesmas di 5 kabupaten/kota DIY
# ==========================================
kabupaten_list = [
    ("Kota Yogyakarta", 2),
    ("Sleman", 3),
    ("Bantul", 3),
    ("Kulon Progo", 2),
    ("Gunungkidul", 2),
]

puskesmas_rows = []
id_puskesmas = 1
for kab, jumlah in kabupaten_list:
    for i in range(1, jumlah + 1):
        nama = f"Puskesmas {kab} {i}"
        puskesmas_rows.append({
            "id_puskesmas": id_puskesmas,
            "nama_puskesmas": nama,
            "kabupaten_kota": kab,
        })
        id_puskesmas += 1

with open("data/puskesmas.csv", "w", newline="", encoding="utf-8") as f:
    writer = csv.DictWriter(f, fieldnames=["id_puskesmas", "nama_puskesmas", "kabupaten_kota"])
    writer.writeheader()
    writer.writerows(puskesmas_rows)

print(f"puskesmas.csv: {len(puskesmas_rows)} baris")

# ==========================================
# 2. Buat 10.000 kunjungan (identitas + klinis)
# ==========================================
JUMLAH_KUNJUNGAN = 10000
KELUHAN = ["Demam", "Batuk", "Pusing", "Nyeri perut", "Diare", "Sesak napas", "Nyeri dada", "Lemas"]
DIAGNOSIS = ["ISPA", "Gastritis", "Hipertensi", "Diabetes tipe 2", "Dispepsia", "Migrain", "Influenza", "Anemia"]
TINDAKAN = ["Observasi", "Rawat jalan", "Rujuk", "Pemberian obat", "Edukasi", "Cek lab"]

tanggal_mulai = date(2024, 1, 1)

identitas_rows = []
klinis_rows = []

for id_k in range(1, JUMLAH_KUNJUNGAN + 1):
    id_ps = random.randint(1, 12)
    tanggal_lahir = fake.date_of_birth(minimum_age=1, maximum_age=90)
    tanggal_kunjungan = tanggal_mulai + timedelta(days=random.randint(0, 364))

    identitas_rows.append({
        "id_kunjungan": id_k,
        "id_puskesmas": id_ps,
        "nama_pasien": fake.name(),
        "tanggal_lahir": tanggal_lahir.isoformat(),
        "alamat": fake.address().replace("\n", ", "),
    })

    klinis_rows.append({
        "id_kunjungan": id_k,
        "tanggal_kunjungan": tanggal_kunjungan.isoformat(),
        "keluhan": random.choice(KELUHAN),
        "diagnosis": random.choice(DIAGNOSIS),
        "tindakan": random.choice(TINDAKAN),
    })

with open("data/kunjungan_identitas.csv", "w", newline="", encoding="utf-8") as f:
    writer = csv.DictWriter(f, fieldnames=["id_kunjungan", "id_puskesmas", "nama_pasien", "tanggal_lahir", "alamat"])
    writer.writeheader()
    writer.writerows(identitas_rows)

with open("data/kunjungan_klinis.csv", "w", newline="", encoding="utf-8") as f:
    writer = csv.DictWriter(f, fieldnames=["id_kunjungan", "tanggal_kunjungan", "keluhan", "diagnosis", "tindakan"])
    writer.writeheader()
    writer.writerows(klinis_rows)

print(f"kunjungan_identitas.csv: {len(identitas_rows)} baris")
print(f"kunjungan_klinis.csv: {len(klinis_rows)} baris")
print("Selesai.")