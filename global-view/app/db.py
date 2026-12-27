"""
Lapisan akses database untuk arsitektur 3 laptop.

Laptop A  Node 1  (identitas_db): kunjungan_identitas (fragmen F1)
Laptop B  Node 2  (klinis_db)   : kunjungan_klinis    (fragmen F2)
Laptop C  Global  (global_db)   : foreign table ke Node 1 & Node 2 + view kunjungan_lengkap
                                  (aplikasi web ini juga berjalan di Laptop C)

- petugas : masuk lewat database Global (view gabungan, tambah, hapus)
- analis  : langsung ke Node 2 (hanya data klinis); Node 1 menolaknya
- admin   : hanya untuk halaman Status Node (cek tiap node langsung)

Aplikasi login ke database SEBAGAI peran pengguna, jadi pembatasan akses
dijaga oleh GRANT di database, bukan hanya disembunyikan oleh aplikasi.
"""
import os
from contextlib import contextmanager

import psycopg2
import psycopg2.extras


# ------------------------------------------------------------------
# Baca file .env (satu file yang sama dipakai docker compose & aplikasi)
# ------------------------------------------------------------------
def _muat_env():
    path = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), ".env")
    if not os.path.exists(path):
        return
    with open(path, encoding="utf-8") as f:
        for baris in f:
            baris = baris.strip()
            if not baris or baris.startswith("#") or "=" not in baris:
                continue
            kunci, nilai = baris.split("=", 1)
            os.environ.setdefault(kunci.strip(), nilai.strip().strip("\"'"))


_muat_env()

# ------------------------------------------------------------------
# Konfigurasi koneksi
# ------------------------------------------------------------------
NODE1, NODE2, GLOBAL = 1, 2, 3

NODE = {
    NODE1: {
        "host": os.getenv("NODE1_HOST", "localhost"),
        "port": int(os.getenv("NODE1_PORT", "5433")),
        "dbname": "identitas_db",
    },
    NODE2: {
        "host": os.getenv("NODE2_HOST", "localhost"),
        "port": int(os.getenv("NODE2_PORT", "5434")),
        "dbname": "klinis_db",
    },
    GLOBAL: {
        "host": os.getenv("GLOBAL_HOST", "localhost"),
        "port": int(os.getenv("GLOBAL_PORT", "5435")),
        "dbname": "global_db",
    },
}

# Akun database per peran (sama dengan file init/03_roles.sql & 01_global.sql)
AKUN = {
    "petugas": "petugas123",
    "analis": "analis123",
    "admin": "admin123",  # hanya dipakai halaman Status Node
}

# Batas waktu koneksi (detik) supaya node yang mati cepat terdeteksi.
CONNECT_TIMEOUT = int(os.getenv("DB_CONNECT_TIMEOUT", "3"))


class NodeTidakTersedia(Exception):
    """Dilempar saat sebuah node mati / tidak bisa dihubungi."""

    def __init__(self, node, pesan):
        self.node = node
        super().__init__(pesan)


class AksesDitolak(Exception):
    """Dilempar saat database menolak akses (GRANT tidak mengizinkan)."""


PESAN_NODE_MATI = {
    NODE1: "Node 1 (data identitas) sedang tidak dapat diakses.",
    NODE2: "Node 2 (data klinis) sedang tidak dapat diakses.",
    GLOBAL: "Database global (view gabungan) sedang tidak dapat diakses.",
}


def koneksi(node, peran):
    """Membuka koneksi ke node tertentu sebagai peran tertentu."""
    cfg = NODE[node]
    try:
        return psycopg2.connect(
            host=cfg["host"],
            port=cfg["port"],
            dbname=cfg["dbname"],
            user=peran,
            password=AKUN[peran],
            connect_timeout=CONNECT_TIMEOUT,
            cursor_factory=psycopg2.extras.RealDictCursor,
        )
    except psycopg2.OperationalError as e:
        teks = str(e)
        # Server hidup tapi peran ini tidak punya izin CONNECT (hasil GRANT/REVOKE)
        if "permission denied" in teks or "CONNECT privilege" in teks:
            raise AksesDitolak(
                f"Peran '{peran}' tidak memiliki izin mengakses Node {node}."
            ) from e
        raise NodeTidakTersedia(node, PESAN_NODE_MATI[node]) from e


@contextmanager
def kursor(node, peran):
    """Buka koneksi + cursor, commit jika sukses, rollback jika error,
    lalu SELALU menutup koneksi."""
    conn = koneksi(node, peran)
    try:
        with conn:
            with conn.cursor() as cur:
                yield cur
    finally:
        conn.close()


def _node_gagal(e):
    """Dari pesan error postgres_fdw, tentukan node mana yang tidak bisa
    dihubungi database Global. Mengembalikan 1, 2, atau None (bukan masalah node)."""
    teks = str(e)
    if 'node1_server' in teks:
        return NODE1
    if 'node2_server' in teks:
        return NODE2
    return None


# ------------------------------------------------------------------
# Puskesmas (untuk dropdown formulir)
# ------------------------------------------------------------------
def daftar_puskesmas():
    """Ambil daftar puskesmas lewat database Global (tabel referensi di Node 1).
    Jika Node 1 mati, ambil salinannya langsung dari Node 2."""
    try:
        with kursor(GLOBAL, "petugas") as cur:
            cur.execute(
                "SELECT id_puskesmas, nama_puskesmas, kabupaten_kota "
                "FROM puskesmas ORDER BY id_puskesmas"
            )
            return cur.fetchall()
    except NodeTidakTersedia:
        pass
    except psycopg2.Error as e:
        if _node_gagal(e) is None:
            raise

    try:
        with kursor(NODE2, "petugas") as cur:
            cur.execute(
                "SELECT id_puskesmas, nama_puskesmas, kabupaten_kota "
                "FROM puskesmas ORDER BY id_puskesmas"
            )
            return cur.fetchall()
    except NodeTidakTersedia:
        return []


# ------------------------------------------------------------------
# Cari kunjungan
# ------------------------------------------------------------------
def cari_kunjungan_petugas(id_kunjungan):
    """Petugas: data lengkap lewat view global kunjungan_lengkap (database Global).

    Mengembalikan (data, peringatan):
    - kedua node hidup  -> data lengkap, peringatan None
    - Node 2 mati       -> hanya identitas (+ klinis sementara dari antrean), dengan peringatan
    - Node 1 mati       -> hanya klinis (dibaca langsung dari Node 2), dengan peringatan
    """
    sinkronkan_pending()
    conn = koneksi(GLOBAL, "petugas")
    try:
        with conn, conn.cursor() as cur:
            try:
                cur.execute(
                    """
                    SELECT v.*, p.nama_puskesmas, p.kabupaten_kota
                    FROM kunjungan_lengkap v
                    JOIN puskesmas p USING (id_puskesmas)
                    WHERE v.id_kunjungan = %s
                    """,
                    (id_kunjungan,),
                )
                return cur.fetchone(), None
            except psycopg2.Error as e:
                gagal = _node_gagal(e)
                if gagal is None:
                    raise
                conn.rollback()

            if gagal == NODE1:
                # Node 1 mati: identitas tidak bisa dibaca, ambil klinis saja dari Node 2
                klinis = cari_kunjungan_analis(id_kunjungan)
                return klinis, "Data identitas tidak tersedia karena Node 1 mati. Hanya data klinis yang ditampilkan."

            # Node 2 sedang tidak aktif: ambil identitas + data klinis sementara (jika ada di pending_klinis)
            try:
                cur.execute(
                    """
                    SELECT i.*, p.nama_puskesmas, p.kabupaten_kota,
                           pk.tanggal_kunjungan, pk.keluhan, pk.diagnosis, pk.tindakan
                    FROM kunjungan_identitas i
                    JOIN puskesmas p USING (id_puskesmas)
                    LEFT JOIN pending_klinis pk USING (id_kunjungan)
                    WHERE i.id_kunjungan = %s
                    """,
                    (id_kunjungan,),
                )
            except psycopg2.Error as e:
                if _node_gagal(e) == NODE1:
                    raise NodeTidakTersedia(NODE1, PESAN_NODE_MATI[NODE1]) from e
                raise
            data = cur.fetchone()
            if data and data.get("diagnosis"):
                return data, "Berkas kunjungan ditampilkan dari penyimpanan layanan utama dan menunggu sinkronisasi otomatis ke arsip rekam medis."
            return data, "Sebagian riwayat klinis belum dapat ditampilkan karena layanan arsip rekam medis sedang tidak aktif."
    finally:
        conn.close()


def cari_kunjungan_analis(id_kunjungan):
    """Analis: hanya data klinis, langsung dari Node 2."""
    sinkronkan_pending()
    with kursor(NODE2, "analis") as cur:
        cur.execute(
            "SELECT id_kunjungan, tanggal_kunjungan, keluhan, diagnosis, tindakan "
            "FROM kunjungan_klinis WHERE id_kunjungan = %s",
            (id_kunjungan,),
        )
        return cur.fetchone()


def kunjungan_terbaru_analis(batas=20):
    """Analis: daftar kunjungan klinis terbaru (Node 2)."""
    sinkronkan_pending()
    with kursor(NODE2, "analis") as cur:
        cur.execute(
            "SELECT id_kunjungan, tanggal_kunjungan, keluhan, diagnosis, tindakan "
            "FROM kunjungan_klinis ORDER BY id_kunjungan DESC LIMIT %s",
            (batas,),
        )
        return cur.fetchall()


def rekap_diagnosis_analis():
    """Analis: jumlah kunjungan per diagnosis (bahan laporan, tanpa identitas)."""
    with kursor(NODE2, "analis") as cur:
        cur.execute(
            "SELECT diagnosis, COUNT(*) AS jumlah FROM kunjungan_klinis "
            "GROUP BY diagnosis ORDER BY jumlah DESC"
        )
        return cur.fetchall()


def coba_baca_identitas_sebagai_analis():
    """Untuk demo: analis mencoba membuka Node 1 dan harus ditolak database.
    Mengembalikan pesan hasil percobaan."""
    try:
        with kursor(NODE1, "analis") as cur:
            cur.execute("SELECT COUNT(*) FROM kunjungan_identitas")
            return False, "Analis BISA membaca Node 1 (hak akses salah!)."
    except AksesDitolak as e:
        return True, f"Ditolak oleh database: {e}"
    except NodeTidakTersedia as e:
        return True, str(e)


# ------------------------------------------------------------------
# Tambah kunjungan
# ------------------------------------------------------------------
_SQL_TAMBAH = """
    WITH baru AS (
        INSERT INTO kunjungan_identitas
            (id_puskesmas, nama_pasien, tanggal_lahir, alamat)
        VALUES (%s, %s, %s, %s)
        RETURNING id_kunjungan
    )
    INSERT INTO {tujuan}
        (id_kunjungan, tanggal_kunjungan, keluhan, diagnosis, tindakan)
    SELECT id_kunjungan, %s, %s, %s, %s FROM baru
    RETURNING id_kunjungan
"""


def tambah_kunjungan(identitas, klinis):
    """Petugas menambah kunjungan baru lewat database Global dalam SATU transaksi:
    identitas masuk ke Node 1 dan klinis masuk ke Node 2 (keduanya lewat foreign
    table), dengan id_kunjungan yang dibuat Node 1 dan dipakai di kedua node.

    Jika Node 2 sedang mati: identitas tetap disimpan di Node 1 dan data klinis
    dimasukkan ke tabel antrean pending_klinis (di database Global) agar otomatis
    tersinkron ke Node 2 saat Node 2 aktif kembali.
    Jika Node 1 mati: seluruh transaksi dibatalkan, tidak ada data tersimpan.

    Mengembalikan tuple (id_kunjungan, menunggu_sinkron).
    """
    parameter = (
        identitas["id_puskesmas"],
        identitas["nama_pasien"],
        identitas["tanggal_lahir"],
        identitas["alamat"],
        klinis["tanggal_kunjungan"],
        klinis["keluhan"],
        klinis["diagnosis"],
        klinis["tindakan"],
    )
    pesan_node1 = "Kunjungan gagal disimpan karena Node 1 mati. Tidak ada data yang tersimpan di kedua node."

    conn = koneksi(GLOBAL, "petugas")
    try:
        try:
            with conn:  # commit jika sukses, rollback jika error
                with conn.cursor() as cur:
                    cur.execute(_SQL_TAMBAH.format(tujuan="kunjungan_klinis"), parameter)
                    return cur.fetchone()["id_kunjungan"], False
        except psycopg2.Error as e:
            gagal = _node_gagal(e)
            if gagal is None:
                raise
            if gagal == NODE1:
                raise NodeTidakTersedia(NODE1, pesan_node1) from e

        # Fallback: Node 2 mati -> identitas ke Node 1, data klinis ke antrean di Global
        try:
            with conn:
                with conn.cursor() as cur:
                    cur.execute(_SQL_TAMBAH.format(tujuan="pending_klinis"), parameter)
                    return cur.fetchone()["id_kunjungan"], True
        except psycopg2.Error as e:
            if _node_gagal(e) == NODE1:
                raise NodeTidakTersedia(NODE1, pesan_node1) from e
            raise
    finally:
        conn.close()


def sinkronkan_pending():
    """Mendorong data klinis dari antrean pending_klinis (database Global) ke Node 2,
    dan menjalankan antrean penghapusan pending_hapus.

    Aman dipanggil berulang kali: jika Global/Node 2 mati atau antrean kosong,
    fungsi ini diam-diam mengembalikan 0.
    """
    try:
        conn = koneksi(GLOBAL, "petugas")
    except (NodeTidakTersedia, AksesDitolak):
        return 0

    try:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT id_kunjungan, tanggal_kunjungan, keluhan, diagnosis, tindakan
                FROM pending_klinis
                ORDER BY id_kunjungan
                """
            )
            daftar = cur.fetchall()
            cur.execute("SELECT id_kunjungan FROM pending_hapus ORDER BY id_kunjungan")
            daftar_hapus = cur.fetchall()
        conn.commit()
    except psycopg2.Error:
        conn.rollback()
        conn.close()
        return 0

    if not daftar and not daftar_hapus:
        conn.close()
        return 0

    tersinkron = 0
    try:
        for row in daftar:
            try:
                with conn:
                    with conn.cursor() as cur:
                        cur.execute(
                            "SELECT 1 FROM kunjungan_klinis WHERE id_kunjungan = %s",
                            (row["id_kunjungan"],),
                        )
                        sudah_ada = cur.fetchone() is not None
                        if not sudah_ada:
                            cur.execute(
                                """
                                INSERT INTO kunjungan_klinis
                                    (id_kunjungan, tanggal_kunjungan, keluhan, diagnosis, tindakan)
                                VALUES (%s, %s, %s, %s, %s)
                                """,
                                (
                                    row["id_kunjungan"],
                                    row["tanggal_kunjungan"],
                                    row["keluhan"],
                                    row["diagnosis"],
                                    row["tindakan"],
                                ),
                            )
                        cur.execute(
                            "DELETE FROM pending_klinis WHERE id_kunjungan = %s",
                            (row["id_kunjungan"],),
                        )
                tersinkron += 1
            except psycopg2.Error as e:
                if _node_gagal(e) == NODE2:
                    # Node 2 masih mati, hentikan sinkronisasi sementara
                    return tersinkron
                raise

        for row in daftar_hapus:
            try:
                with conn:
                    with conn.cursor() as cur:
                        cur.execute(
                            "DELETE FROM kunjungan_klinis WHERE id_kunjungan = %s",
                            (row["id_kunjungan"],),
                        )
                        cur.execute(
                            "DELETE FROM pending_hapus WHERE id_kunjungan = %s",
                            (row["id_kunjungan"],),
                        )
                tersinkron += 1
            except psycopg2.Error as e:
                if _node_gagal(e) == NODE2:
                    return tersinkron
                raise
    finally:
        conn.close()
    return tersinkron


# ------------------------------------------------------------------
# Hapus kunjungan (hanya petugas)
# ------------------------------------------------------------------
def hapus_kunjungan(id_kunjungan):
    """Petugas menghapus kunjungan dari kedua node lewat database Global dalam
    SATU transaksi: data klinis dihapus dari Node 2, lalu identitas dari Node 1.
    Jika salah satu node gagal, transaksi dibatalkan (tidak ada data terhapus setengah).

    Jika Node 2 mati: identitas dihapus di Node 1 dan penghapusan data klinis
    diantrekan (pending_hapus) untuk dijalankan saat Node 2 aktif kembali.

    Mengembalikan True jika ada data yang terhapus, False jika tidak ditemukan.
    """
    pesan_node1 = "Penghapusan gagal karena Node 1 mati. Tidak ada data yang terhapus."
    conn = koneksi(GLOBAL, "petugas")
    try:
        try:
            with conn:
                with conn.cursor() as cur:
                    # Buang antrean sinkron milik kunjungan ini agar tidak "hidup lagi"
                    cur.execute(
                        "DELETE FROM pending_klinis WHERE id_kunjungan = %s",
                        (id_kunjungan,),
                    )
                    cur.execute(
                        "DELETE FROM kunjungan_klinis WHERE id_kunjungan = %s",
                        (id_kunjungan,),
                    )
                    klinis_terhapus = cur.rowcount
                    cur.execute(
                        "DELETE FROM kunjungan_identitas WHERE id_kunjungan = %s",
                        (id_kunjungan,),
                    )
                    identitas_terhapus = cur.rowcount
                    return (klinis_terhapus > 0) or (identitas_terhapus > 0)
        except psycopg2.Error as e:
            gagal = _node_gagal(e)
            if gagal is None:
                raise
            if gagal == NODE1:
                raise NodeTidakTersedia(NODE1, pesan_node1) from e

        # Fallback: Node 2 mati -> hapus di Node 1 & antrekan penghapusan di Node 2
        try:
            with conn:
                with conn.cursor() as cur:
                    cur.execute(
                        "DELETE FROM pending_klinis WHERE id_kunjungan = %s",
                        (id_kunjungan,),
                    )
                    ada_di_pending = cur.rowcount > 0
                    cur.execute(
                        "DELETE FROM kunjungan_identitas WHERE id_kunjungan = %s",
                        (id_kunjungan,),
                    )
                    identitas_terhapus = cur.rowcount
                    if identitas_terhapus > 0 and not ada_di_pending:
                        cur.execute(
                            """
                            INSERT INTO pending_hapus (id_kunjungan)
                            VALUES (%s)
                            ON CONFLICT (id_kunjungan) DO NOTHING
                            """,
                            (id_kunjungan,),
                        )
                    return identitas_terhapus > 0
        except psycopg2.Error as e:
            if _node_gagal(e) == NODE1:
                raise NodeTidakTersedia(NODE1, pesan_node1) from e
            raise
    finally:
        conn.close()


# ------------------------------------------------------------------
# Status node
# ------------------------------------------------------------------
def status_node():
    """Cek tiap node langsung (sebagai admin): hidup/mati dan jumlah baris tabelnya."""
    hasil = []
    daftar = [
        (NODE1, "Node 1 - Identitas", "kunjungan_identitas"),
        (NODE2, "Node 2 - Klinis", "kunjungan_klinis"),
    ]
    for node, nama, tabel in daftar:
        cfg = NODE[node]
        info = {
            "node": node,
            "nama": nama,
            "alamat": f"{cfg['host']}:{cfg['port']}/{cfg['dbname']}",
            "tabel": tabel,
            "hidup": False,
            "jumlah_baris": None,
            "jumlah_puskesmas": None,
        }
        try:
            with kursor(node, "admin") as cur:
                cur.execute(f"SELECT COUNT(*) AS n FROM {tabel}")
                info["jumlah_baris"] = cur.fetchone()["n"]
                cur.execute("SELECT COUNT(*) AS n FROM puskesmas")
                info["jumlah_puskesmas"] = cur.fetchone()["n"]
                info["hidup"] = True
        except (NodeTidakTersedia, AksesDitolak):
            pass
        hasil.append(info)
    return hasil


# ------------------------------------------------------------------
# Dashboard petugas
# ------------------------------------------------------------------
def dashboard_petugas(batas=5):
    """Data untuk halaman Dashboard petugas.

    Setiap bagian diambil terpisah, supaya jika satu node mati
    bagian lain tetap bisa tampil. Mengembalikan dict:
      nodes       : hasil status_node() (hidup/mati + jumlah baris)
      terbaru     : kunjungan terbaru dari view kunjungan_lengkap (butuh 2 node)
      per_wilayah : jumlah kunjungan per kabupaten/kota (Node 1)
      peringatan  : daftar pesan jika ada bagian yang tidak bisa dimuat
    """
    sinkronkan_pending()
    hasil = {"nodes": status_node(), "terbaru": [], "per_wilayah": [], "peringatan": []}

    try:
        with kursor(GLOBAL, "petugas") as cur:
            cur.execute(
                """
                SELECT p.kabupaten_kota, COUNT(*) AS jumlah
                FROM kunjungan_identitas i
                JOIN puskesmas p USING (id_puskesmas)
                GROUP BY p.kabupaten_kota
                ORDER BY jumlah DESC
                """
            )
            hasil["per_wilayah"] = cur.fetchall()
    except NodeTidakTersedia as e:
        hasil["peringatan"].append(str(e))
        return hasil
    except psycopg2.Error as e:
        if _node_gagal(e) != NODE1:
            raise
        hasil["peringatan"].append(PESAN_NODE_MATI[NODE1])
        return hasil

    try:
        with kursor(GLOBAL, "petugas") as cur:
            cur.execute(
                """
                SELECT v.id_kunjungan, v.nama_pasien, v.tanggal_kunjungan,
                       v.diagnosis, p.nama_puskesmas
                FROM kunjungan_lengkap v
                JOIN puskesmas p USING (id_puskesmas)
                ORDER BY v.id_kunjungan DESC
                LIMIT %s
                """,
                (batas,),
            )
            hasil["terbaru"] = cur.fetchall()
    except psycopg2.Error as e:
        if _node_gagal(e) is None:
            raise
        hasil["peringatan"].append(
            "Daftar kunjungan terbaru tidak tersedia karena Node 2 (data klinis) mati."
        )

    return hasil
