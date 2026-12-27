"""Data buatan: cerapan tiruan dengan dan tanpa paraf."""
import io
from datetime import date

import pdfplumber
from reportlab.pdfgen import canvas

from pemeriksa import paraf
from pemeriksa.aturan import _pengesahan
from pemeriksa.tanggal_bebas import kandidat, urutan


def cerapan(paraf_penyelia):
    b = io.BytesIO()
    c = canvas.Canvas(b, pagesize=(600, 800))
    c.drawString(50, 120, "Teknisi Budi Santoso, S.T.")
    c.drawString(350, 120, "08 Desember 2026")
    c.drawString(50, 80, "Penyelia Siti Aminah, S.Si.")
    c.drawString(350, 80, "10 Desember 2026")
    for y, ada in ((115, True), (75, paraf_penyelia)):
        if ada:
            c.bezier(230, y, 250, y + 25, 260, y - 5, 290, y + 12)
    c.save()
    return pdfplumber.open(b)


def test_paraf_dan_urutan():
    for ada in (True, False):
        with cerapan(ada) as pdf:
            blok = paraf.baca(pdf, ["Budi Santoso, S.T."], "Siti Aminah, S.Si.")
        hasil = _pengesahan({"tanggal": "07/12/2026", "pengesahan": blok}, date(2026, 12, 7))
        assert [h["status"] for h in hasil] == ["OK", "OK" if ada else "BEDA", "OK"]


def test_tanggal():
    d = date(2026, 12, 4)
    for s in ("04 Desember 2026", "4 December 2026", "December 4, 2026", "04-Dec-26", "4-Des-26", "2026-12-04"):
        assert kandidat(s) == [d], s
    assert d in kandidat("4/12/2026") and d in kandidat("12/4/2026")
    assert urutan(kandidat("1/12/2026"), kandidat("4/12/2026"), kandidat("7/12/2026"))[0]
    assert not urutan(kandidat("08 Desember 2026"), kandidat("10 Desember 2026"), kandidat("09 Desember 2026"))[0]
