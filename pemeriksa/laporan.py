"""Laporan PDF: halaman kesimpulan, lalu tiap sub order mulai di halaman baru."""
import io
from xml.sax.saxutils import escape

from .sorot import siapkan, susunan
from .versi import VERSI
from .waktu import waktu_lengkap
from reportlab.graphics.shapes import Drawing, PolyLine
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import KeepInFrame, PageBreak, Paragraph, SimpleDocTemplate, Table, TableStyle

def gambar_tanda(status):
    """Centang hijau / silang merah digambar sebagai garis (tidak bergantung font)."""
    d = Drawing(12, 10)
    if status in ("OK", "MANUAL"):
        d.add(PolyLine([1, 5, 4, 2, 11, 9], strokeColor=colors.HexColor("#1a7f37"), strokeWidth=2))
    else:
        for titik in ([2, 1, 10, 9], [2, 9, 10, 1]):
            d.add(PolyLine(titik, strokeColor=colors.HexColor("#e8710a" if status == "LAIN" else "#c62828"), strokeWidth=2))
    return d


STABILO = {"BEDA": "#ff9d96", "LAIN": "#ffb45c", "CEK": "#ffe45c"}
WARNA_LATAR = {"BEDA": colors.HexColor("#fdecea"), "LAIN": colors.HexColor("#ffe7cc"),
               "CEK": colors.HexColor("#fff6d6")}


def rupa(b):
    """Status untuk penanda: temuan merah di luar sertifikat berwarna oranye."""
    return "LAIN" if b["status"] == "BEDA" and b.get("asal") == "lain" else b["status"]


def hitung(baris):
    return {s: sum(b["status"] == s for b in baris) for s in ("OK", "BEDA", "CEK", "NA", "MANUAL")}


def buat_pdf(order, data, masalah, waktu=None):
    gaya = getSampleStyleSheet()
    kecil = gaya["BodyText"].clone("kecil", fontSize=6.5, leading=7.5)
    p = lambda s: Paragraph(escape(str(s)).replace("\n", "<br/>"), kecil)

    def tanda(status):
        if status in ("OK", "BEDA", "LAIN", "MANUAL"):
            return gambar_tanda(status)
        return p({"CEK": "CEK", "NA": "-"}[status])

    mungil = gaya["BodyText"].clone("mungil", fontSize=5.5, leading=6.3)

    def stabilo(potongan, status, g=kecil):
        return Paragraph("".join(
            f'<font backColor="{STABILO[status]}">{escape(t)}</font>' if kena and status in STABILO else escape(t)
            for t, kena in potongan), g)

    def tabel_uji(data_tabel, sisi):
        """Tabel kecil di dalam sel Cerapan/Sertifikat (cek 25 & 26)."""
        isi_sel, gayanya = [], [("GRID", (0, 0), (-1, -1), .3, colors.grey), ("VALIGN", (0, 0), (-1, -1), "TOP"),
                                ("BACKGROUND", (0, 0), (-1, -1), colors.white),
                                ("LEFTPADDING", (0, 0), (-1, -1), 1.5), ("RIGHTPADDING", (0, 0), (-1, -1), 1.5),
                                ("TOPPADDING", (0, 0), (-1, -1), 0), ("BOTTOMPADDING", (0, 0), (-1, -1), 1)]
        kelompok = susunan(data_tabel, sisi)
        if not kelompok:
            return p("-")
        n = len(kelompok[0][1])
        for nama, kepala, baris_uji in kelompok:
            if nama:
                i = len(isi_sel)
                isi_sel.append([Paragraph(f"<b>{escape(nama)}</b>", mungil)] + [""] * (n - 1))
                gayanya.append(("SPAN", (0, i), (-1, i)))
            i = len(isi_sel)
            isi_sel.append([Paragraph(f"<b>{escape(k)}</b>", mungil) for k in kepala])
            gayanya.append(("BACKGROUND", (0, i), (-1, i), colors.HexColor("#eef2f8")))
            for r in baris_uji:
                i = len(isi_sel)
                isi_sel.append([Paragraph(escape(t), mungil) for t, _ in r])
                gayanya += [("BACKGROUND", (j, i), (j, i), colors.HexColor(STABILO[s]))
                            for j, (_, s) in enumerate(r) if s in STABILO]
        lebar = [9, 16, 19, 16] if n == 4 else [22, 20, 18]
        t = Table(isi_sel, colWidths=[w * mm for w in lebar])
        t.setStyle(TableStyle(gayanya))
        return t

    def tabel(isi, lebar, status=(), tambahan=()):
        t = Table(isi, colWidths=[w * mm for w in lebar], repeatRows=1, splitInRow=1)
        gayanya = [("GRID", (0, 0), (-1, -1), .4, colors.grey), ("VALIGN", (0, 0), (-1, -1), "TOP"),
                   ("TOPPADDING", (0, 0), (-1, -1), 1), ("BOTTOMPADDING", (0, 0), (-1, -1), 2),
                   ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#dbe5f1"))]
        gayanya += [("BACKGROUND", (0, i), (-1, i), WARNA_LATAR[s])
                    for i, s in enumerate(status, 1) if s in WARNA_LATAR]
        t.setStyle(TableStyle(gayanya + list(tambahan)))
        return t

    isi = [Paragraph(f"Hasil Pemeriksaan Order {escape(order)}", gaya["Title"])]
    if waktu:
        isi.append(Paragraph(f"Diperiksa: {waktu_lengkap(waktu)} dengan aplikasi {VERSI}", gaya["BodyText"]))
    n_manual = sum(hitung(b)["MANUAL"] for b in data.values())
    if n_manual:
        isi.append(p(f"{n_manual} temuan disembunyikan/dihapus setelah dicek manual."))
    ringkas = [[p(x) for x in ("Sub order", "Sesuai", "Tidak sesuai", "Perlu dicek", "Kesimpulan")]]
    status_sub = []
    for sub, baris in data.items():
        n = hitung(baris)
        s = "BEDA" if n["BEDA"] else "CEK" if n["CEK"] else "OK"
        status_sub.append(s)
        ringkas.append([p(sub), p(n["OK"]), p(n["BEDA"]), p(n["CEK"]),
                        p({"BEDA": "TIDAK SESUAI", "CEK": "PERLU DICEK", "OK": "SESUAI"}[s])])
    isi.append(tabel(ringkas, (45, 25, 30, 30, 60), status_sub))
    temuan = [(sub, b) for sub, baris in data.items() for b in baris
              if b["status"] in ("BEDA", "CEK")]
    isi.append(Paragraph("Daftar temuan", gaya["Heading2"]))
    if temuan:
        rows = [[p(x) for x in ("Sub order", "Poin", "", "Catatan")]]
        rows += [[p(sub), p(f"{b['no']}. {b['poin']}"), tanda(rupa(b)), p(b["catatan"])] for sub, b in temuan]
        isi.append(tabel(rows, (30, 45, 12, 180), [rupa(b) for _, b in temuan]))
    else:
        isi.append(p("Tidak ada temuan."))
    for m in masalah:
        isi.append(p("Perhatian: " + m))

    for sub, baris in data.items():
        isi.append(PageBreak())
        judul = Paragraph(f"Sub order {escape(sub)}", gaya["Heading2"])
        rows = [[p(x) for x in ("No", "Poin", "", "Kartu order", "Cerapan", "Sertifikat / SK", "Catatan")]]
        def ringkas_teks(b, v):
            # Teks panjang yang sudah sesuai dipotong agar muat satu lembar.
            v = str(v)
            if b["no"] in (25, 26) and len(v) > 420:
                v = v[:420] + f" ... (total {v.count(';') + 1} titik)"
            return p(v[:110] + " ..." if b["no"] == 23 and b["status"] == "OK" and len(v) > 110 else v)

        gabung, data_uji = [], None
        for b in siapkan(baris):
            sel = {k: stabilo(b["sorot"][k], rupa(b)) if k in b.get("sorot", {}) else ringkas_teks(b, b[k])
                   for k in ("ko", "cp", "ks")}
            if b["no"] in (25, 43) and b.get("tabel"):
                data_uji = b["tabel"]
                sel["cp"], sel["ks"] = tabel_uji(data_uji, "cp"), tabel_uji(data_uji, "ks")
            elif b["no"] in (26, 44) and data_uji:  # satu sel dengan baris hasil pengujian
                i = len(rows)
                gabung += [("SPAN", (4, i - 1), (4, i)), ("SPAN", (5, i - 1), (5, i)),
                           ("BACKGROUND", (4, i - 1), (5, i), colors.white)]
                sel["cp"] = sel["ks"] = ""
                data_uji = None
            rows.append([p(b["no"]), p(b["poin"]), tanda(rupa(b)), sel["ko"], sel["cp"], sel["ks"],
                         p(b["catatan"])])
        lembar = [judul, tabel(rows, (8, 27, 10, 45, 62, 62, 53), [rupa(b) for b in baris], gabung)]
        # satu sub order = satu lembar (diperkecil bila isinya banyak)
        isi.append(KeepInFrame(272 * mm, 196 * mm, lembar, mode="shrink"))

    keluar = io.BytesIO()
    SimpleDocTemplate(keluar, pagesize=landscape(A4), leftMargin=12 * mm, rightMargin=12 * mm,
                      topMargin=5 * mm, bottomMargin=5 * mm,
                      title=f"Pemeriksaan {order}").build(isi)
    return keluar.getvalue()


def pdf_rekap(judul, orders, ringkasan=()):
    """orders: [(order, [(sub, waktu_evaluasi, temuan)])]. ringkasan: [(order, alat, beda, cek)]."""
    gaya = getSampleStyleSheet()
    kecil = gaya["BodyText"].clone("kecil", fontSize=7, leading=8.5)
    p = lambda s: Paragraph(escape(str(s)), kecil)
    isi = [Paragraph(escape(judul), gaya["Title"])]
    if ringkasan:
        atas = [[p(x) for x in ("Nomor order", "Jumlah alat", "Tidak cocok", "Ragu-ragu")]]
        atas += [[p(x) for x in baris] for baris in ringkasan]
        t = Table(atas, colWidths=[w * mm for w in (50, 30, 30, 30)], repeatRows=1)
        t.setStyle(TableStyle([("GRID", (0, 0), (-1, -1), .4, colors.grey),
                               ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#dbe5f1"))]))
        isi += [t, Paragraph("Daftar temuan", gaya["Heading2"])]
    rows = [[p(x) for x in ("Order / sub order", "Dievaluasi", "Poin", "Hasil", "Catatan")]]
    for _, subs in orders:
        for sub, waktu, temuan in subs:
            rows += [[p(sub), p(waktu_lengkap(waktu)), p(f"{t['no']}. {t['poin']}"),
                      Paragraph({"BEDA": '<font color="#c62828">Tidak cocok</font>',
                                 "LAIN": '<font color="#e8710a">Tidak cocok</font>',
                                 "CEK": "Ragu-ragu"}[rupa(t)], kecil), p(t["catatan"])] for t in temuan]
    if len(rows) == 1:
        isi.append(p("Tidak ada temuan."))
    else:
        t = Table(rows, colWidths=[w * mm for w in (30, 55, 45, 22, 120)], repeatRows=1, splitInRow=1)
        t.setStyle(TableStyle([("GRID", (0, 0), (-1, -1), .4, colors.grey), ("VALIGN", (0, 0), (-1, -1), "TOP"),
                               ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#dbe5f1"))]))
        isi.append(t)
    keluar = io.BytesIO()
    SimpleDocTemplate(keluar, pagesize=landscape(A4), leftMargin=12 * mm, rightMargin=12 * mm,
                      topMargin=8 * mm, bottomMargin=8 * mm, title=judul).build(isi)
    return keluar.getvalue()
