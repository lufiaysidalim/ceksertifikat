"""Tanpa tampilan web:  python cli.py 26.168-14 FOLDER_PDF [keluaran.pdf]"""
import re
import sys
from pathlib import Path

from pemeriksa.laporan import buat_pdf
from pemeriksa.proses import POLA_SUB, jalankan

order, folder = sys.argv[1:3]
keluar = sys.argv[3] if len(sys.argv) > 3 else f"laporanorder{order}.pdf"
pdfs = sorted(Path(folder).glob("*.pdf"))


def buka(daftar):
    return [open(p, "rb") for p in daftar]


ks = [p for p in pdfs if "Sertifikat" in p.name]
cp = [p for p in pdfs if re.search(POLA_SUB, p.name) and f"{order}." in p.name and p not in ks and "Keterangan" not in p.name]
ko = [p for p in pdfs if order in p.name and f"{order}." not in p.name]
if not ko:
    sys.exit("Kartu order tidak ditemukan di folder.")
sk = [p for p in pdfs if "Keterangan" in p.name]
data, masalah = jalankan(order, open(ko[0], "rb"), buka(cp), buka(ks), lambda b, m: print(m), buka(sk))
Path(keluar).write_bytes(buat_pdf(order, data, masalah))
for sub, baris in data.items():
    for b in baris:
        if b["status"] in ("BEDA", "CEK"):
            print(sub, b["status"], b["no"], b["poin"], "-", b["catatan"])
print(*masalah, sep="\n")
