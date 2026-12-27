"""Tanggal dalam berbagai gaya: angka (hari/bulan atau bulan/hari), Indonesia, Inggris."""
import re
from datetime import date
from itertools import product

_NAMA = [("jan", "januari january"), ("feb", "februari february peb pebruari"), ("mar", "maret march"),
         ("apr", "april"), ("mei", "may"), ("jun", "juni june"), ("jul", "juli july"),
         ("agu", "agustus august aug ags agt agust"), ("sep", "september sept"),
         ("okt", "oktober october oct"), ("nov", "november nop nopember"), ("des", "desember december dec")]
BULAN = {kata: i for i, (a, b) in enumerate(_NAMA, 1) for kata in [a, *b.split()]}
_B = "(?:" + "|".join(sorted(BULAN, key=len, reverse=True)) + r")(?![a-z])"
POLA = re.compile(
    rf"(?<!\d)(?:\d{{1,2}}(?:st|nd|rd|th)?[ \-/.]*{_B}\.?[ \-/.,]*\d{{2,4}}"
    rf"|{_B}\.? +\d{{1,2}}(?:st|nd|rd|th)?,? +\d{{4}}"
    r"|\d{4}-\d{2}-\d{2}"
    r"|\d{1,2}([/\-.])\d{1,2}\1(?:\d{4}|\d{2}))(?!\d)", re.I)


def _buat(tahun, bulan, hari):
    tahun = int(tahun) + (2000 if int(tahun) < 100 else 0)
    try:
        return date(tahun, int(bulan), int(hari))
    except ValueError:
        return None


def kandidat(s):
    """Semua tanggal yang mungkin dimaksud. Angka saja bisa dua arti: 4/12 = 4 Des atau 12 Apr."""
    m = POLA.search(s or "")
    if not m:
        return []
    t = m[0].casefold()
    huruf = re.search(_B, t)
    n = re.findall(r"\d+", t)
    if huruf:
        hasil = [_buat(n[1], BULAN[huruf[0]], n[0])]
    elif len(n[0]) == 4:
        hasil = [_buat(n[0], n[1], n[2])]
    else:
        hasil = [_buat(n[2], n[1], n[0]), _buat(n[2], n[0], n[1])]
    return sorted({d for d in hasil if d})


def urutan(uji, penguji, penyelia, acuan=None):
    """Pilih arti tiap tanggal sehingga uji <= paraf penguji <= paraf penyelia.

    Tiap argumen = daftar kandidat (boleh kosong). `acuan` = tanggal di sertifikat.
    Mengembalikan (cocok_urutan, [uji, penguji, penyelia]); yang terpilih paling berdekatan.
    """
    pilihan = list(product(uji or [None], penguji or [None], penyelia or [None]))

    def nilai(p):
        ada = [d for d in p if d]
        naik = all(a <= b for a, b in zip(ada, ada[1:]))
        rentang = sum(abs((b - a).days) for a, b in zip(ada, ada[1:]))
        jauh = abs((ada[0] - acuan).days) if acuan and ada else 0
        return (not naik, jauh if uji else 0, rentang)
    terbaik = min(pilihan, key=nilai)
    return not nilai(terbaik)[0], list(terbaik)
