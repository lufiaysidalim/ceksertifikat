"""Paraf dan tanggal pengesahan di cerapan.

Paraf dianggap ADA bila di dekat nama ada gambar, coretan, atau anotasi tinta.
Keaslian dan pemilik paraf tidak bisa dinilai.
"""
import re

from .tanggal_bebas import POLA
from .util import rapi

JARAK_X, JARAK_Y = 120, 32  # satuan titik PDF, dari tepi nama ke coretan


def _anotasi(hal):
    for a in hal.annots or []:
        jenis = str((a.get("data") or {}).get("Subtype", "")).strip("/'")
        yield jenis, a


def _coretan(hal):
    """Kotak (x0, top, x1, bottom) semua benda yang bisa berupa paraf."""
    hasil = [(g["x0"], g["top"], g["x1"], g["bottom"]) for g in hal.images
             if 4 < g["width"] < 260 and 4 < g["height"] < 130]
    for c in hal.curves:
        titik = c.get("pts") or []
        miring = any(abs(a[0] - b[0]) > .5 and abs(a[1] - b[1]) > .5 for a, b in zip(titik, titik[1:]))
        lengkung = any(seg[0] in ("c", "v", "y") for seg in c.get("path") or [])
        if (miring or lengkung) and c["width"] < 260 and c["height"] < 130:  # garis tabel selalu lurus
            hasil.append((c["x0"], c["top"], c["x1"], c["bottom"]))
    hasil += [(a["x0"], a["top"], a["x1"], a["bottom"]) for j, a in _anotasi(hal) if j in ("Ink", "Stamp")]
    # paraf yang ditempel sebagai huruf bergaya tulisan tangan
    hasil += [(c["x0"], c["top"], c["x1"], c["bottom"]) for c in hal.chars
              if re.search(r"(?i)cursive|script|signature|handwrit", c.get("fontname", ""))]
    return hasil


def _baris_kata(hal):
    """Kata per baris, termasuk teks yang ditempel sebagai anotasi."""
    # urutan asli PDF: huruf yang bertumpuk (gelar dan tanggal) tidak tercampur
    kata = hal.extract_words(use_text_flow=True)
    for jenis, a in _anotasi(hal):
        if jenis == "FreeText" and a.get("contents"):
            kata.append({"text": rapi(a["contents"]), "x0": a["x0"], "x1": a["x1"],
                         "top": a["top"], "bottom": a["bottom"]})
    baris = []
    for k in sorted(kata, key=lambda k: (k["top"] + k["bottom"]) / 2):
        y = (k["top"] + k["bottom"]) / 2
        if baris and y - baris[-1][0] < 4:
            baris[-1][1].append(k)
        else:
            baris.append((y, [k]))
    return [sorted(b, key=lambda k: k["x0"]) for _, b in baris]


def _cari(baris, pola):
    """Semua kecocokan regex per baris beserta kotaknya."""
    for b in baris:
        teks, posisi = "", []
        for k in b:
            awal = len(teks) + bool(teks)
            teks += (" " if teks else "") + k["text"]
            posisi.append((awal, len(teks), k))
        for m in re.finditer(pola, teks, re.I):
            isi = [k for a, z, k in posisi if a < m.end() and z > m.start()]
            yield m[0], (min(k["x0"] for k in isi), min(k["top"] for k in isi),
                         max(k["x1"] for k in isi), max(k["bottom"] for k in isi))


def _cari_nama(baris, nama):
    """Kotak kemunculan nama yang paling bawah (bagian tanda tangan)."""
    kata = nama.split(",")[0].split()
    for n in (len(kata), min(2, len(kata)), 1):
        pola = r"\s*".join(re.escape(k) for k in kata[:n])
        temu = [kotak for _, kotak in _cari(baris, pola)]
        if temu:
            return max(temu, key=lambda k: k[1])
    return None


def _jarak(a, b):
    return (max(0, a[0] - b[2], b[0] - a[2]), max(0, a[1] - b[3], b[1] - a[3]))


def _tanggal_label(tanggal, label):
    """Tanggal di kanan label (sebaris) atau tepat di bawahnya."""
    lx0, ltop, lx1, lbawah = label
    kanan = [(t[1][0] - lx1, t[0]) for t in tanggal
             if abs(t[1][1] - ltop) < 6 and -2 <= t[1][0] - lx1 < 90]
    bawah = [(t[1][1] - lbawah, t[0]) for t in tanggal
             if 0 <= t[1][1] - lbawah < 45 and t[1][0] < lx1 + 25 and t[1][2] > lx0 - 25]
    return min(kanan or bawah, default=(0, ""))[1]


def baca(pdf, penguji, penyelia):
    """Satu entri per halaman yang memuat blok pengesahan.

    {"hal": n, "orang": [{"peran", "nama", "ketemu", "paraf", "tanggal"}]}
    """
    orang = [("penguji", n) for n in penguji if n and n.strip()] + ([("penyelia", penyelia)] if penyelia else [])
    hasil = []
    for nomor, hal in enumerate(pdf.pages, 1):
        baris = _baris_kata(hal)
        posisi = [(peran, nama, _cari_nama(baris, nama)) for peran, nama in orang]
        if not any(p for peran, _, p in posisi if peran == "penyelia"):
            continue
        # tiap coretan hanya milik nama terdekat
        punya, milik = set(), []
        for c in _coretan(hal):
            dekat = []
            for i, (_, _, p) in enumerate(posisi):
                if p:
                    dx, dy = _jarak(c, p)
                    if dx <= JARAK_X and dy <= JARAK_Y:
                        # baris rapat: yang menentukan jarak titik tengah tegak
                        dekat.append((dx + 3 * abs(c[1] + c[3] - p[1] - p[3]) / 2, i))
            if dekat:
                punya.add(min(dekat)[1])
                milik.append((c, min(dekat)[1]))

        # paraf kecil di bawah nama bisa terhitung milik nama sebelahnya yang parafnya besar
        for i, (_, _, p) in enumerate(posisi):
            if not p or i in punya:
                continue
            for n, (c, j) in enumerate(milik):
                if (_jarak(c, p) == (0, 0) and p[0] - 5 <= (c[0] + c[2]) / 2 <= p[2] + 15
                        and sum(x == j for _, x in milik) > 1):
                    milik[n] = (c, i)
                    punya.add(i)
                    break

        # tabel berkolom "Paraf": coretan di kolom itu pada baris nama, walau jauh dari nama
        kolom = [k for b in baris for k in b if k["text"] == "Paraf"]
        for i, (_, _, p) in enumerate(posisi):
            if not p or i in punya:
                continue
            kanan = [k for k in kolom if k["x0"] > p[0] and 0 < p[1] - k["top"] < 60]
            if kanan:
                k = min(kanan, key=lambda k: k["x0"])
                tengah, y = (k["x0"] + k["x1"]) / 2, (p[1] + p[3]) / 2
                if any(abs((c[0] + c[2]) / 2 - tengah) < 45 and c[1] - 8 < y < c[3] + 8 for c in _coretan(hal)):
                    punya.add(i)

        tanggal = list(_cari(baris, POLA.pattern))
        label = {peran: max((k for _, k in _cari(baris, pola)), key=lambda k: k[1], default=None)
                 for peran, pola in (("penguji", r"(tanggal|tgl\.?) *(unggah|upload)"),
                                     ("penyelia", r"(tanggal|tgl\.?) *penyelia(an)?"))}
        entri = []
        for i, (peran, nama, p) in enumerate(posisi):
            tgl = ""
            if p and label[peran]:
                tgl = _tanggal_label(tanggal, label[peran])
            elif p:  # tabel berkolom "Tanggal": sebaris di kanan nama
                sebaris = [(t[1][0], t[0]) for t in tanggal
                           if abs((t[1][1] + t[1][3]) / 2 - (p[1] + p[3]) / 2) < 14 and t[1][0] > p[0]]
                tgl = min(sebaris, default=(0, ""))[1]
            entri.append({"peran": peran, "nama": nama, "ketemu": bool(p), "paraf": i in punya, "tanggal": tgl})
        hasil.append({"hal": nomor, "orang": entri})
    return hasil
