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
]


# Versi cerapan yang sudah dipakai menyusun database pemeriksaan (tulisan "ver"/"rev" di cerapan).
# Berlaku untuk semua kelas. Nama alat yang tidak ada di sini = belum ada di database.
_BEJANA_GELAS = "26.07.16 (bejana), 26.01.26 (gelas)"
VERSI_CERAPAN = {
    "mass comparator": "26.01.07", "anak timbangan": "26.11.17", "timbangan": "26.06.10",
    "bejana ukur": _BEJANA_GELAS, "gelas ukur": _BEJANA_GELAS, "labu ukur": _BEJANA_GELAS,
    "thermohygro": "-",  # cerapannya tidak mencantumkan versi
    "komparator sidang": "26.06.10", "mistar baja": "26.06.10", "tongkat ukur": "26.06.10",
    "bourje": "26.06.10", "salib ukur": "26.06.10",
    "stopwatch": "26.06.10", "termometer": "26.07.02",
}


def daftar():
    """Daftar tetap: hanya berubah lewat kode (BAWAAN di atas), tidak bisa diubah dari aplikasi."""
    return [{"nama": n, "kelas": k, "tahun": t, "versi": VERSI_CERAPAN.get(n, "")}
            for n, k, t in BAWAAN]


def _baku(s):
    s = kunci(s).replace("thermometer", "termometer")
    return s.replace("caliper", "jangka sorong").replace("kaliper", "jangka sorong")


def masa_berlaku(nama, kelas):
    """Tahun berlaku, atau None bila alat/kelas belum terdaftar. Nama terpanjang didahulukan."""
    nama, kelas = _baku(nama), kunci(kelas)
    for a in sorted(daftar(), key=lambda a: -len(a["nama"])):
        daftar_kelas = [kunci(k) for k in a["kelas"].split(",") if k.strip()]
        if _baku(a["nama"]) and _baku(a["nama"]) in nama and (not daftar_kelas or kelas in daftar_kelas):
            return a["tahun"]
    return None
