"""Daftar alat dan masa berlaku sertifikatnya. Ubah daftar BAWAAN di berkas ini."""
from .util import kunci

# (nama alat, kelas dipisah koma atau kosong = semua, tahun; 0 = tanpa masa berlaku)
BAWAAN = [
    ("mass comparator", "", 0),
    ("anak timbangan", "M1, M2, M3", 1), ("anak timbangan", "F1, F2", 2), ("anak timbangan", "E2", 3),
    ("bejana ukur", "III, IV", 1), ("bejana ukur", "II", 2), ("bejana ukur", "I", 3),
    ("timbangan", "III, IIII", 1), ("timbangan", "I, II", 2),
    ("labu ukur", "", 3), ("gelas ukur", "", 3), ("thermohygro", "", 2),
    ("jangka sorong", "", 2), ("komparator sidang", "", 2), ("mistar baja", "", 2), ("bourje", "", 2), ("salib ukur", "", 2),
    ("stopwatch", "", 1), ("tongkat ukur", "", 1), ("termometer", "", 1),
    ("neraca", "", 1), ("anak timbangan bidur", "M1, M2, M3", 1),
    ("low temperature calibration bath", "", 1), ("high temperature calibration bath", "", 1),
]


# Versi cerapan per form yang dipakai menyusun database pemeriksaan (tulisan "ver"/"rev" di cerapan),
# urut dari TERLAMA ke TERBARU. Saat ada versi baru, TAMBAHKAN di belakang: versi lama jangan dihapus.
# Daftar kosong = form ada di database tetapi tidak mencantumkan nomor versi.
VERSI_DATABASE = {
    "mass_comparator": ["26.01.07"], "anak_timbangan": ["26.01.30", "26.03.31", "26.07.21", "26.10.02", "26.11.17"], "timbangan": ["26.06.10"],
    "bejana": ["26.01.26", "26.07.16"], "gelas_ukur": ["26.01.26"], "tongkat": ["26.01.01", "26.06.10"], "salib": ["26.06.10"],
    "jangka_sorong": ["26.06.10"], "bourje": ["26.01.01"], "neraca": ["26.01.05"],
    "bidur": ["26.06.10"], "bath": ["26.01.06"],
    "stopwatch": ["26.06.10"], "termometer_gelas": ["26.01.06"], "termometer": ["26.07.02"], "thermohygro": ["26.01.06"],
}
# nama alat di daftar -> form cerapannya (yang tidak tercantum = belum ada di database)
FORM = {
    "mass comparator": "mass_comparator", "anak timbangan": "anak_timbangan", "timbangan": "timbangan",
    "bejana ukur": "bejana", "gelas ukur": "gelas_ukur", "labu ukur": "gelas_ukur",
    "komparator sidang": "tongkat", "mistar baja": "tongkat", "tongkat ukur": "tongkat",
    "bourje": "bourje", "jangka sorong": "jangka_sorong", "neraca": "neraca",
    "anak timbangan bidur": "bidur", "low temperature calibration bath": "bath",
    "high temperature calibration bath": "bath", "salib ukur": "salib", "stopwatch": "stopwatch", "termometer": "termometer",
    "thermohygro": "thermohygro",
}


def _terbaru(nama):
    """Versi terbaru untuk ditampilkan: nomor, "-" (tanpa nomor versi), atau "" (belum ada)."""
    if nama not in FORM:
        return ""
    versi = VERSI_DATABASE[FORM[nama]]
    return versi[-1] if versi else "-"


def cek_versi(form, versi):
    """Bandingkan nomor versi di cerapan dengan database. Mengembalikan (sesuai, catatan)."""
    db = VERSI_DATABASE.get(form, [])
    if not db:
        if versi:
            return False, f"Database form ini belum punya nomor versi, cerapan menulis ver {', '.join(versi)}."
        return True, "Form ini tidak mencantumkan nomor versi."
    terbaru = f"ver {db[-1]}"
    if not versi:
        return False, f"Nomor versi tidak terbaca di cerapan. Database: {terbaru}."
    if len(versi) > 1:
        return False, f"Cerapan memuat beberapa nomor versi ({', '.join(versi)}). Database: {terbaru}."
    v = versi[0]  # format tahun.bulan.tanggal (26.07.16), jadi bisa dibandingkan sebagai teks
    if v == db[-1]:
        return True, ""
    if v in db:
        return False, f"Versi lama yang masih tersimpan di database. Versi terbaru: {terbaru}."
    if v > db[-1]:
        return False, (f"LEBIH BARU daripada database ({terbaru}). Posisi data mungkin berubah: periksa manual "
                       "dan kirim contoh cerapan ini untuk dijadikan database baru.")
    if v < db[0]:
        return False, f"LEBIH LAMA daripada database dan versinya tidak tersimpan. Database: {terbaru}."
    return False, f"TIDAK SESUAI: versi ini tidak ada di database. Versi terbaru: {terbaru}."


def daftar():
    """Daftar tetap: hanya berubah lewat kode (BAWAAN di atas), tidak bisa diubah dari aplikasi."""
    return [{"nama": n, "kelas": k, "tahun": t, "versi": _terbaru(n)}
            for n, k, t in BAWAAN]


def _baku(s):
    s = kunci(s).replace("thermometer", "termometer")
    s = s.replace("caliper", "jangka sorong").replace("kaliper", "jangka sorong")
    return "komparator sidang" if "meter presisi" in s or s == "komparator" else s


def masa_berlaku(nama, kelas):
    """Tahun berlaku, atau None bila alat/kelas belum terdaftar. Nama terpanjang didahulukan."""
    nama, kelas = _baku(nama), kunci(kelas)
    for a in sorted(daftar(), key=lambda a: -len(a["nama"])):
        daftar_kelas = [kunci(k) for k in a["kelas"].split(",") if k.strip()]
        if _baku(a["nama"]) and _baku(a["nama"]) in nama and (not daftar_kelas or kelas in daftar_kelas):
            return a["tahun"]
    return None
