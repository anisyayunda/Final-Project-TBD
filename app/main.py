import os
import sys
from datetime import date, datetime
from functools import wraps

from flask import Flask, flash, redirect, render_template, request, session, url_for

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import db  # noqa: E402

app = Flask(__name__)
app.secret_key = os.getenv("SECRET_KEY", "ganti-kunci-rahasia-ini")


@app.template_filter("tgl")
def format_tanggal(nilai):
    """Tampilkan tanggal sebagai dd-mm-yyyy (contoh: 27-02-2024)."""
    if not nilai:
        return "-"
    if hasattr(nilai, "strftime"):
        return nilai.strftime("%d-%m-%Y")
    return str(nilai)


@app.template_filter("angka")
def format_angka(nilai):
    """Tampilkan angka dengan titik ribuan (contoh: 10.000)."""
    if nilai is None:
        return "-"
    return f"{nilai:,}".replace(",", ".")


def halaman_awal(peran):
    """Petugas mulai dari Dashboard, analis dari halaman data klinis."""
    return url_for("dashboard") if peran == "petugas" else url_for("cari")

# Akun login aplikasi = akun database dengan nama yang sama.
# Setelah login, semua query dijalankan sebagai user database tersebut,
# jadi GRANT di database yang menentukan data apa yang boleh dibaca.
PERAN_LOGIN = ("petugas", "analis")


# ------------------------------------------------------------------
# Login & pembatasan halaman
# ------------------------------------------------------------------
def wajib_login(*peran_diizinkan):
    def dekorator(fungsi):
        @wraps(fungsi)
        def pembungkus(*args, **kwargs):
            peran = session.get("peran")
            if peran is None:
                return redirect(url_for("login"))
            if peran_diizinkan and peran not in peran_diizinkan:
                flash("Halaman ini tidak tersedia untuk peran Anda.", "error")
                return redirect(halaman_awal(peran))
            return fungsi(*args, **kwargs)
        return pembungkus
    return dekorator


@app.route("/")
def beranda():
    peran = session.get("peran")
    return redirect(halaman_awal(peran) if peran else url_for("login"))


@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")
        if username in PERAN_LOGIN and db.AKUN.get(username) == password:
            session["peran"] = username
            return redirect(halaman_awal(username))
        flash("Username atau password salah.", "error")
    return render_template("login.html")


@app.route("/logout")
def logout():
    peran_terakhir = session.get("peran")
    session.clear()
    return render_template("logout.html", peran_terakhir=peran_terakhir)


# ------------------------------------------------------------------
# Dashboard (hanya petugas)
# ------------------------------------------------------------------
@app.route("/dashboard")
@wajib_login("petugas")
def dashboard():
    data = db.dashboard_petugas()
    nodes = {n["node"]: n for n in data["nodes"]}
    per_wilayah = data["per_wilayah"]
    terbesar = max((w["jumlah"] for w in per_wilayah), default=0)
    for w in per_wilayah:
        w["persen"] = round(w["jumlah"] * 100 / terbesar) if terbesar else 0
    # Total kunjungan & puskesmas diambil dari node yang masih hidup
    hidup = [n for n in data["nodes"] if n["hidup"]]
    total = hidup[0]["jumlah_baris"] if hidup else None
    jumlah_puskesmas = hidup[0]["jumlah_puskesmas"] if hidup else None
    return render_template(
        "dashboard.html",
        peran=session["peran"],
        node1=nodes[1],
        node2=nodes[2],
        total=total,
        jumlah_puskesmas=jumlah_puskesmas,
        terbaru=data["terbaru"],
        per_wilayah=per_wilayah,
        peringatan=data["peringatan"],
    )


# ------------------------------------------------------------------
# Cari kunjungan
# ------------------------------------------------------------------
@app.route("/cari")
@wajib_login()
def cari():
    peran = session["peran"]
    id_kunjungan = request.args.get("id", "").strip()
    data = None
    peringatan = None
    error = None
    terbaru = []
    rekap = []

    if id_kunjungan:
        if not id_kunjungan.isdigit():
            error = "Nomor kunjungan harus berupa angka."
        else:
            try:
                if peran == "petugas":
                    data, peringatan = db.cari_kunjungan_petugas(int(id_kunjungan))
                else:
                    data = db.cari_kunjungan_analis(int(id_kunjungan))
                if data is None and error is None:
                    error = f"Kunjungan nomor {id_kunjungan} tidak ditemukan."
            except (db.NodeTidakTersedia, db.AksesDitolak) as e:
                error = str(e)

    # Analis juga melihat daftar terbaru & rekap diagnosis (semua dari Node 2)
    if peran == "analis":
        try:
            terbaru = db.kunjungan_terbaru_analis(10)
            rekap = db.rekap_diagnosis_analis()
        except db.NodeTidakTersedia as e:
            error = error or str(e)

    return render_template(
        "cari.html",
        peran=peran,
        id_kunjungan=id_kunjungan,
        data=data,
        peringatan=peringatan,
        error=error,
        terbaru=terbaru,
        rekap=rekap,
    )


@app.route("/uji-akses")
@wajib_login("analis")
def uji_akses():
    """Demo wajib 2: analis mencoba membaca Node 1 dan ditolak database."""
    ditolak, pesan = db.coba_baca_identitas_sebagai_analis()
    flash(pesan, "ditolak" if ditolak else "error")
    return redirect(url_for("cari"))


# ------------------------------------------------------------------
# Tambah kunjungan (hanya petugas)
# ------------------------------------------------------------------
@app.route("/tambah", methods=["GET", "POST"])
@wajib_login("petugas")
def tambah():
    form = request.form if request.method == "POST" else {}

    if request.method == "POST":
        wajib = ["id_puskesmas", "nama_pasien", "tanggal_lahir", "alamat",
                 "tanggal_kunjungan", "keluhan", "diagnosis", "tindakan"]
        kosong = [k for k in wajib if not form.get(k, "").strip()]
        if kosong:
            flash("Semua kolom wajib diisi.", "error")
        elif form["tanggal_lahir"] > form["tanggal_kunjungan"]:
            flash("Tanggal lahir tidak boleh setelah tanggal kunjungan.", "error")
        else:
            identitas = {
                "id_puskesmas": int(form["id_puskesmas"]),
                "nama_pasien": form["nama_pasien"].strip(),
                "tanggal_lahir": form["tanggal_lahir"],
                "alamat": form["alamat"].strip(),
            }
            klinis = {
                "tanggal_kunjungan": form["tanggal_kunjungan"],
                "keluhan": form["keluhan"].strip(),
                "diagnosis": form["diagnosis"].strip(),
                "tindakan": form["tindakan"].strip(),
            }
            try:
                id_baru, menunggu_sinkron = db.tambah_kunjungan(identitas, klinis)
                if menunggu_sinkron:
                    flash(
                        f"Rekam kunjungan nomor {id_baru} berhasil dicatat dan dapat diakses lengkap oleh petugas. "
                        f"Layanan arsip rekam medis sedang dalam pemeliharaan, sehingga data akan disinkronkan secara otomatis saat layanan kembali aktif.",
                        "info",
                    )
                else:
                    flash(
                        f"Rekam kunjungan nomor {id_baru} berhasil dicatat dan tersimpan lengkap pada layanan puskesmas.",
                        "sukses",
                    )
                return redirect(url_for("cari", id=id_baru))
            except db.NodeTidakTersedia as e:
                flash(str(e), "error")

    try:
        puskesmas = db.daftar_puskesmas()
    except db.AksesDitolak:
        puskesmas = []

    return render_template(
        "tambah.html",
        peran=session["peran"],
        puskesmas=puskesmas,
        form=form,
        hari_ini=date.today().isoformat(),
    )


# ------------------------------------------------------------------
# Hapus kunjungan (hanya petugas)
# ------------------------------------------------------------------
@app.route("/hapus/<int:id_kunjungan>", methods=["POST"])
@wajib_login("petugas")
def hapus(id_kunjungan):
    try:
        terhapus = db.hapus_kunjungan(id_kunjungan)
        if terhapus:
            flash(f"Kunjungan nomor {id_kunjungan} berhasil dihapus dari sistem.", "sukses")
            return redirect(url_for("dashboard"))
        flash(f"Kunjungan nomor {id_kunjungan} tidak ditemukan.", "error")
    except (db.NodeTidakTersedia, db.AksesDitolak) as e:
        flash(str(e), "error")
    return redirect(url_for("cari", id=id_kunjungan))


# ------------------------------------------------------------------
# Status node
# ------------------------------------------------------------------
@app.route("/status")
@wajib_login()
def status():
    return render_template(
        "status_node.html",
        peran=session["peran"],
        nodes=db.status_node(),
        diperiksa=datetime.now().strftime("%H.%M.%S"),
    )


if __name__ == "__main__":
    app.run(debug=True, port=int(os.getenv("PORT", "5000")))