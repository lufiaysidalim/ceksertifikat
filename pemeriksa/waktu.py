from datetime import datetime

from .util import NAMA_BULAN

HARI = ["Senin", "Selasa", "Rabu", "Kamis", "Jumat", "Sabtu", "Minggu"]


def waktu_lengkap(w):
    """'Minggu, 27 Desember 2026 pukul 06.14' (jam komputer yang menjalankan aplikasi)."""
    if isinstance(w, str):
        w = datetime.fromisoformat(w)
    return f"{HARI[w.weekday()]}, {w.day:02d} {NAMA_BULAN[w.month - 1]} {w.year} pukul {w:%H.%M}"
