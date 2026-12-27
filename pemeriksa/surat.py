"""Konsep surat keterangan (alat rusak/batal).

Belum ada contoh surat, jadi pemeriksaannya umum: data kartu order dicari di teks surat.
Yang tidak ditemukan ditandai "perlu dicek", bukan dinyatakan salah.
"""
import re

import pdfplumber

from .util import rapi, SUB as POLA_SUB



def baca(f):
    if hasattr(f, "seek"):
        f.seek(0)
    with pdfplumber.open(f) as pdf:
        return rapi(" ".join(h.extract_text() or "" for h in pdf.pages))


def _inti(s):
    return re.sub(r"[^0-9a-z]", "", (s or "").casefold())


def periksa(sub, ko, daftar):
    """`daftar` = [(nama_file, teks)] untuk satu sub order. Mengembalikan baris laporan."""
    from .aturan import BEDA, CEK, NA, OK, _baris
    order, _, urut = sub.rpartition(".")
    alat = ko["alat"].get(int(urut)) if order == ko["order"] else None
    hasil = []
    for nama, teks in daftar:
        ket = f"{nama}: " if len(daftar) > 1 else ""
        if alat is None:
            hasil.append(_baris(36, BEDA, ko["order"], ks=nama,
                                catatan=f"{ket}sub order {sub} tidak ada di kartu order."))
            continue
        nomor = set(re.findall(POLA_SUB, teks))
        status = OK if sub in nomor else BEDA if nomor else CEK
        cat = "" if status == OK else (f"tertulis {', '.join(sorted(nomor))}" if nomor else "nomor sub order tidak ditemukan")
        hasil.append(_baris(36, status, sub, ks=", ".join(sorted(nomor)), catatan=ket + cat if cat else ""))
        isi = _inti(teks)
        nama_alat = re.sub(r" Kelas \w+| Ketelitian.*", "", alat["nama"])
        for no, nilai in ((37, ko["pemilik"]), (38, ko["alamat"]), (39, nama_alat),
                          (40, alat["merek"]), (41, alat["seri"])):
            if not _inti(nilai):
                hasil.append(_baris(no, NA, nilai))
                continue
            ada = _inti(nilai) in isi
            hasil.append(_baris(no, OK if ada else CEK, nilai, ks="ada di surat" if ada else "tidak ditemukan",
                                catatan="" if ada else f"{ket}tidak ditemukan di surat keterangan."))
        sebab = sorted({k.lower() for k in re.findall(r"\b(rusak|batal|dibatalkan|pembatalan|ditolak|tidak dapat diterbitkan|tidak memenuhi)\b", teks, re.I)})
        hasil.append(_baris(42, OK if sebab else CEK, ks=", ".join(sebab),
                            catatan="" if sebab else f"{ket}keterangan rusak/batal tidak ditemukan."))
    return hasil


def longgarkan(baris):
    """Sub order punya surat keterangan: kekurangan isi set di sertifikat bisa jadi wajar."""
    for b in baris:
        if b["no"] in (12, 25, 26) and b["status"] == "BEDA":
            b.update(status="CEK", catatan="Ada surat keterangan pada sub order ini; cocokkan alat yang "
                                           "rusak/batal. " + b["catatan"])
    return baris
