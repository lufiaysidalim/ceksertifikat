"""Membaca PDF kartu order (KO) dan konsep sertifikat (KS). Cerapan: lihat cerapan.py."""
import re
from bisect import bisect_left

import pdfplumber

from . import cerapan, paraf
from .util import rapi, SUB, minus


def _buka(f):
    if hasattr(f, "seek"):
        f.seek(0)
    return pdfplumber.open(f)


class _Terlihat:
    """PDF sertifikat tanpa catatan di luar halaman (tidak terlihat dan tidak tercetak).
    Hanya untuk sertifikat: pada cerapan, teks yang meluber sedikit dari halaman tetap dibaca."""

    def __init__(self, pdf):
        self.pages = [_tanpa_spasi_sisipan(h.filter(_di_halaman(h.width, h.height))) for h in pdf.pages]


def _tanpa_spasi_sisipan(hal):
    """Baris kosong yang menimpa huruf di baris lain membuat "Mettler" terbaca "M ettler"."""
    atas = sorted(c["top"] for c in hal.chars if c["text"].strip())

    def baris_berisi(o):
        if o.get("object_type") != "char" or o["text"].strip():
            return True
        i = bisect_left(atas, o["top"] - 1)
        if i < len(atas) and atas[i] <= o["top"] + 1:  # spasi biasa di antara kata
            return True
        return not any(abs(t - o["top"]) <= 6 for t in atas)
    return hal.filter(baris_berisi)


def _di_halaman(lebar, tinggi):
    # huruf yang mulai di luar tepi kanan adalah catatan; tepi lain diberi kelonggaran 10%
    return lambda o: o.get("object_type") != "char" or (
        o["x0"] < lebar and o["x1"] > -lebar * .1 and o["top"] < tinggi * 1.1 and o["bottom"] > -tinggi * .1)


def _tabel_dan_teks(pdf, toleransi=4):
    tabel, teks = [], []
    for hal in pdf.pages:
        tabel += hal.extract_tables()
        teks.append(hal.extract_text(y_tolerance=toleransi) or "")
    return tabel, teks


def _sebelah(tabel, label, ke=1):
    """Isi sel tidak kosong ke-n di kanan sel berlabel `label`."""
    for t in tabel:
        for baris in t:
            isi = [c for c in baris if c not in (None, "")]
            for i, c in enumerate(isi):
                if rapi(c).casefold() == label.casefold() and i + ke < len(isi):
                    return rapi(isi[i + ke])
    return ""


def _cari(pola, teks, flags=0):
    m = re.search(pola, teks, flags)
    return rapi(m[1]) if m else ""


# ---------------------------------------------------------------- kartu order
def baca_kartu_order(f):
    with _buka(f) as pdf:
        tabel, teks = _tabel_dan_teks(pdf)
    semua = "\n".join(teks)
    ko = {
        "order": _cari(r"Nomer Order\s*:\s*(V?[\d.]+-\d+)", semua),
        "tgl_order": _cari(r"Tanggal Order\s*:\s*(\d{1,2}[- ][A-Za-z]+[- ]\d{2,4}|\S+)", semua),
        "pesanan": _cari(r"No\. Pesanan\s*:\s*(\w+)", semua),
        "alat": {},
    }
    blok = _cari(r"(?s)(DATA SERTIFIKAT.*?)\(jika sertifikat", semua) and re.search(
        r"(?s)DATA SERTIFIKAT(.*?)\(jika sertifikat", semua)[1]
    if not blok or "Alamat" not in blok:
        blok = re.search(r"(?s)DATA PEMOHON(.*?)NPWP", semua)
        blok = blok[1] if blok else ""
    nama, _, alamat = blok.partition("Alamat")
    nama = nama.replace("Nama Institusi/Perusahaan", "")
    ko["pemilik"] = rapi(re.sub(r"(?m)^\s*:", "", nama))
    ko["alamat"] = rapi(alamat.strip().lstrip(":"))
    for t in tabel:
        for baris in t:
            isi = [rapi(c) for c in baris if c not in (None, "")]
            if len(isi) >= 7 and isi[0].isdigit():
                seri = [rapi(x) for x in isi[2].split(" / ")]
                seri += ["-"] * (3 - len(seri))
                ko["alat"][int(isi[0])] = {
                    "nama": isi[1], "merek": seri[0], "model": seri[1], "seri": seri[2],
                    "nominal": isi[3], "jumlah": isi[4],
                    "teknisi": isi[6:-1], "penyelia": isi[-1],
                }
    return ko


# ---------------------------------------------------------------- cerapan
def baca_cerapan(f):
    with _buka(f) as pdf:
        hasil = cerapan.baca(pdf)
        if hasil["jenis"]:
            hasil["pengesahan"] = paraf.baca(pdf, hasil["teknisi"], hasil["penyelia"])
        return hasil


def baca_ulang(f, jenis):
    """Pembacaan kedua untuk validasi ulang: teks menurut urutan asli PDF, tanpa tulisan tersembunyi."""
    if hasattr(f, "seek"):
        f.seek(0)
    with _buka(f) as pdf:
        hal = [cerapan._bersih(h) for h in pdf.pages] if jenis == "cp" else _Terlihat(pdf).pages
        return "\n".join(h.extract_text(use_text_flow=True) or "" for h in hal)


# ---------------------------------------------------------------- sertifikat
def _di_kanan_atas(g, hal):
    """Logo KAN: gambar yang titik tengahnya di kanan atas halaman 1.

    Daerahnya sengaja longgar (separuh kanan, 45% teratas) karena posisi logo bisa bergeser.
    Gambar yang sangat kecil atau selebar halaman diabaikan.
    """
    tengah_x, tengah_y = (g["x0"] + g["x1"]) / 2, (g["top"] + g["bottom"]) / 2
    return (tengah_x > hal.width * .5 and tengah_y < hal.height * .45
            and hal.width * .05 < g["width"] < hal.width * .4)


def baca_sertifikat(f):
    with _buka(f) as asli:
        pdf = _Terlihat(asli)
        # toleransi lebih besar agar angka subskrip (F2) tetap satu baris
        tabel, teks = _tabel_dan_teks(pdf, 5)
        h1 = pdf.pages[0]
        logo_kan = any(_di_kanan_atas(g, h1) for g in h1.images)
        merah = []
        for n, hal in enumerate(pdf.pages, 1):
            huruf = "".join(c["text"] for c in hal.chars if _merah(c["non_stroking_color"]))
            if huruf.strip() and not re.search(r"PKTN|NOMOR", huruf):
                merah.append(f"hal {n}: {huruf.strip()[:60]}")
        # untuk cek ejaan: huruf tebal tiruan yang tercetak dobel cukup dibaca sekali
        teks_eja = "\n".join(h.dedupe_chars().extract_text(x_tolerance=2) or "" for h in pdf.pages)
    p1, p2 = teks[0], "\n".join(teks[1:])

    def isian(*label):
        for l in label:
            v = _cari(rf"(?m)^{l}\s*:\s*(.*)$", p1)
            if v:
                return v
        return ""

    def kondisi(label):
        m = re.search(rf"{label}\s*:\s*(?:\((.*?)\)|(ambient))", p2)
        return rapi(m[1] or m[2]) if m else ""

    pemilik = re.search(r"(?s)\nPemilik\s*:(.*?)\n(?:Berlaku sampai|Sertifikat ini)", p1)
    pemilik = re.sub(r"(?m)^\s*User\b", "", pemilik[1]) if pemilik else ""
    nama, pisah, alamat = re.sub(r"\n\s*(?=(?:Jln?\b|Jalan |Kantor |Komplek |Kompleks |Gedung |Perumahan |Dusun |Desa ))", "\x00", pemilik, count=1).partition("\x00")
    bahan, _, koef = (isian(r"Bahan / Koefisien Muai"), "", "")
    if bahan:
        bahan, _, koef = re.sub(r"\s*/\s*(?:°|o ?)C$", "", bahan).rpartition("/")
    nominal = isian("Massa Nominal", r"Kapasitas ?/ ?Daya [Bb]aca")
    if not nominal:  # thermohygro: "Rentang Ukur/ Daya Baca : - / 0,1 oC", baris berikutnya untuk %RH
        m = re.search(r"(?m)^Rentang Ukur ?/ ?Daya [Bb]aca\s*:\s*(.*)$(?:\n.*?(- ?/ ?[\d.,]+ ?% ?RH))?", p1)
        nominal = rapi(" ".join(filter(None, m.groups()))) if m else ""
    if not nominal:
        nominal = " / ".join(filter(None, (isian("Kapasitas", "Rentang Ukur"), isian("Daya [Bb]aca"))))
    rentang = re.search(r"Rentang Ukur/ ?Daya Baca\s*:\s*(.*)\n(?:Range / Readability )?(.*%RH)", p1)
    if not nominal and rentang:
        nominal = re.sub(r"\boC\b", "°C", f"{rapi(rentang[1])} {rapi(rentang[2])}")
    ks = {
        "no_sert": _cari(r"NOMOR\s+(\S*/PKTN\S+)", p1),
        "no_sert_h2": _cari(r"NOMOR\s+(\S*/PKTN\S+)", p2),
        "order": _cari(rf"({SUB})", p1) or re.sub(r"\s", "", _cari(r"(\d\d\.\d{3} ?- ?\d\d ?\. ?\d\d)", p1)),
        "pesanan": _cari(r"\b([A-E]\d{3})\s*/", p1),
        "tgl_order": _cari(r"(?s)Order Number\s*\n?\s*(\d{2} \w+ \d{4})", p1),
        "nama": isian("Nama Alat"), "merek": isian("Merek"), "model": isian("Model / Tipe") or "-",
        "seri": minus(isian("No\\. Seri")), "nominal": nominal,
        "kelas": isian("Kelas / Suhu Acuan", "Kelas").split("/")[0].replace(" ", ""),
        "bahan": rapi(bahan) or isian("Bahan"), "koef": rapi(koef),
        "pemilik": rapi(nama), "alamat": rapi(alamat),
        "berlaku": isian("Berlaku sampai"),
        "tgl_ttd": _cari(r"Bantul,\s*(\d{1,2} \w+ \d{4})", p1),
        "metode": _cari(r"(?s)Metode\s*:(.*?)\n-?\s*Standar\b", p2),
        "standar": _cari(r"(?s)\n-?\s*Standar\s*:(.*?)\n-?\s*Telusuran", p2),
        "telusur": _cari(r"(?s)Telusuran\s*:(.*?)DATA VERIFIKASI", p2),
        "tanggal": _cari(r"Tanggal (?:Verifikasi|Pengujian)\s*:\s*(.*)", p2),
        "teknisi": _cari(r"Petugas (?:Verifikasi|Teknisi)\s*:\s*(.*)", p2),
        "lokasi": _cari(r"Lokasi\s*:\s*(.*)", p2),
        "suhu": kondisi("Suhu"), "lembap": kondisi("Kelemba[pb]an"),
        "k": _cari(r"faktor cakupan k\s*=\s*(\d+)", p2),
        "logo_kan": logo_kan, "merah": merah, "tabel": tabel, "teks": p1 + "\n" + p2, "teks_eja": teks_eja,
    }
    return ks


def _merah(warna):
    if not isinstance(warna, (tuple, list)):
        return False
    if len(warna) == 3:
        return warna[0] > .6 and warna[1] < .35 and warna[2] < .35
    if len(warna) == 4:
        return warna[0] < .3 and warna[1] > .6 and warna[2] > .6 and warna[3] < .4
    return False
