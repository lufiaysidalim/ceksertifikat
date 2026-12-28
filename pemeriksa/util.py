"""Fungsi bantu: normalisasi teks, angka, dan tanggal."""
import re
from datetime import date

BULAN = ["januari", "februari", "maret", "april", "mei", "juni", "juli",
         "agustus", "september", "oktober", "november", "desember"]
NAMA_BULAN = [b.capitalize() for b in BULAN]
BULAN_EN = ["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"]


def minus(s):
    """Tanda minus/pisah panjang -> tanda hubung biasa."""
    return re.sub(r"[\u2010-\u2015\u2212\u2500\u2501\ufe58\ufe63\uff0d]", "-", s or "")


def rapi(s):
    """Rapikan spasi, tanda hubung, dan spasi sebelum koma."""
    s = re.sub(r"\s+", " ", minus(s)).strip()
    return re.sub(r" +([,;])", r"\1", s)


def kunci(s):
    """Bentuk pembanding: abaikan huruf besar/kecil dan spasi berlebih."""
    return rapi(s).casefold()


def angka(s):
    m = re.search(r"-?\d+(?:[.,]\d+)?", s or "")
    return float(m.group().replace(",", ".")) if m else None


def semua_angka(s):
    return [float(x.replace(",", ".")) for x in re.findall(r"\d+(?:[.,]\d+)?", s or "")]


def tanggal(s):
    """'04 Desember 2026', '04-Dec-26', atau '12/7/2026' (bulan/hari/tahun, gaya cerapan)."""
    s = rapi(s).casefold()
    try:
        m = re.search(r"(\d{1,2}) ([a-z]+) (\d{4})", s)
        if m and m[2] in BULAN:
            return date(int(m[3]), BULAN.index(m[2]) + 1, int(m[1]))
        m = re.search(r"(\d{1,2})-([a-z]{3})-(\d{2,4})", s)
        if m and m[2] in BULAN_EN:
            th = int(m[3]) + (2000 if len(m[3]) == 2 else 0)
            return date(th, BULAN_EN.index(m[2]) + 1, int(m[1]))
        m = re.search(r"(\d{1,2})/(\d{1,2})/(\d{4})", s)
        if m:
            return date(int(m[3]), int(m[1]), int(m[2]))
    except ValueError:
        return None
    return None


def tulis_tanggal(d):
    return f"{d.day:02d} {NAMA_BULAN[d.month - 1]} {d.year}" if d else "-"


# Nomor order 00.000-00, order khusus V00.000-00; sub order ditambah .00
ORDER = r"(?:(?<![A-Za-z])V)?\d{2}\.\d{3}-\d{2}"
SUB = ORDER + r"\.\d{2}"


# Satuan -> (besaran, nilai dalam satuan dasar)
SATUAN = {"mg": ("massa", 1e-3), "g": ("massa", 1.0), "kg": ("massa", 1e3),
          "ml": ("volume", 1.0), "l": ("volume", 1e3),
          "mm": ("panjang", 1.0), "cm": ("panjang", 10.0), "m": ("panjang", 1e3)}


def satuan_dari(teks, bawaan):
    """Satuan dalam kurung pada judul kolom/baris, mis. "Koreksi (cm)". Tanpa satuan: `bawaan`."""
    for s in re.findall(r"\(\s*([A-Za-z]{1,2})\s*\)", teks or ""):
        if SATUAN.get(s.casefold(), ("",))[0] == SATUAN[bawaan.casefold()][0]:
            return s.casefold()
    return bawaan.casefold()


def konversi(nilai, dari, ke):
    """Ubah angka dari satu satuan ke satuan lain yang sebesaran."""
    if nilai is None or dari.casefold() == ke.casefold():
        return nilai
    return nilai * SATUAN[dari.casefold()][1] / SATUAN[ke.casefold()][1]
