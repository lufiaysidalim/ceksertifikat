"""Data buatan."""
import io

from reportlab.pdfgen import canvas

from pemeriksa import surat
from pemeriksa.proses import jalankan  # noqa: F401  (impor harus tetap jalan)

KO = {"order": "26.001-01", "pemilik": "UPTD Contoh", "alamat": "Jl. Contoh No. 1",
      "alat": {1: {"nama": "Anak Timbangan Kelas F2", "merek": "ABC", "seri": "-"}}}


def pdf(*baris):
    b = io.BytesIO()
    c = canvas.Canvas(b)
    for i, t in enumerate(baris):
        c.drawString(50, 800 - 20 * i, t)
    c.save()
    return b


def test_surat():
    teks = surat.baca(pdf("SURAT KETERANGAN 26.001-01.01", "UPTD CONTOH, Jl. Contoh No. 1",
                          "Anak Timbangan ABC dinyatakan rusak"))
    status = {h["no"]: h["status"] for h in surat.periksa("26.001-01.01", KO, [("a.pdf", teks)])}
    assert status == {36: "OK", 37: "OK", 38: "OK", 39: "OK", 40: "OK", 41: "NA", 42: "OK"}
    salah = surat.periksa("26.001-01.01", KO, [("a.pdf", "26.001-01.09")])
    assert salah[0]["status"] == "BEDA" and {h["status"] for h in salah[1:]} == {"CEK", "NA"}
    assert surat.longgarkan([{"no": 25, "status": "BEDA", "catatan": ""}])[0]["status"] == "CEK"
