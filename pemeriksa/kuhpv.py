"""Form KUHPV (Kaji Ulang Hasil Pekerjaan Verifikasi): satu halaman A4 per sub order.

TIDAK dicentang bila poin itu masih punya temuan (yang disembunyikan/dihapus tidak dihitung).
"""
import io
from pathlib import Path
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.pdfbase.pdfmetrics import stringWidth
from reportlab.pdfgen.canvas import Canvas
from reportlab.platypus import Frame, KeepInFrame, Paragraph, Table, TableStyle

from .util import tanggal, tulis_tanggal

KOP = str(Path(__file__).with_name("kop_kuhpv.jpg"))
FORM = "Form No. MOT-02.06.CFM.02.SOP.01.IK.10 /F.03 (PKTN.4.2) rev.0"

# (kode, perihal, nomor poin pemeriksaan aplikasi)
PERIHAL = [
    ("1", "Apakah nomor sertifikat telah sesuai dengan aturan penomoran sertifikat?", (28, 45)),
    ("2", "Apakah nomor order pada cerapan telah sesuai dengan bukti pesanan dan sertifikat?", (1, 2, 3, 37)),
    ("3", "Apakah penggunaan logo KAN telah sesuai?", (30,)),
    ("4", "Apakah data identitas alat pada bukti pesanan, cerapan dan sertifikat telah sesuai?",
     (6, 7, 8, 9, 10, 11, 12, 13, 14, 38, 39, 40, 42)),
    ("5", "Apakah data pemilik alat pada bukti pesanan dan sertifikat telah sesuai?", (4, 5)),
    ("6", "Apakah metode, standar dan telusuran pada sertifikat telah sesuai dengan alat/standar "
          "yang diverifikasi?", (22, 23, 24, 36)),
    ("7a", "tanggal verifikasi antara cerapan dan sertifikat telah sesuai?", (17, 29, 35)),
    ("7b", "nama petugas, antara cerapan dan sertifikat telah sesuai?", (15, 16, 33, 34)),
    ("7c", "lokasi, antara cerapan dan sertifikat telah sesuai?", (18,)),
    ("7d", "kondisi ruangan, antara cerapan dan sertifikat telah sesuai dengan aturan berlaku?", (19, 20)),
    ("7e", "yang dilaporkan pada sertifikat telah sesuai dengan cerapan (misal penulisan: massa "
           "konvensional, ketidakpastian)", (21, 25, 26, 27, 31, 32, 41, 43, 44, 46, 47)),
    ("7f", "yang dilaporkan telah sesuai dengan Batas Kesalahan yang Diijinkan (MPE) dan perhitungan "
           "ketidakpastian yang dilaporkan tidak lebih kecil dari Calibration and Measurement "
           "Capability (CMC)?", ()),
]


def jawaban(temuan):
    """[(kode, teks perihal, temuan poin itu)]. Poin yang tidak terpetakan masuk 7e."""
    terpetakan = {n for _, _, poin in PERIHAL for n in poin}
    hasil = []
    for kode, teks, poin in PERIHAL:
        kena = [t for t in temuan if t["no"] in poin or (kode == "7e" and t["no"] not in terpetakan)]
        hasil.append((kode, teks, kena))
    return hasil


def keterangan(temuan):
    baris = []
    for t in temuan:
        catatan = " ".join(str(t["catatan"]).split())
        if len(catatan) > 400:
            catatan = catatan[:400] + " ... (lengkapnya di laporan pemeriksaan)"
        baris.append(f"{t['poin']}: {catatan}" if catatan else t["poin"])
    return baris


def tulis_hari(teks):
    """'2026-12-18' atau tanggal di dokumen -> '18 Desember 2026'."""
    teks = str(teks or "").strip()
    bagian = teks.split("-")
    if len(bagian) == 3 and len(bagian[0]) == 4 and all(b.isdigit() for b in bagian):
        teks = f"{int(bagian[1])}/{int(bagian[2])}/{bagian[0]}"
    d = tanggal(teks)
    return tulis_tanggal(d) if d else teks


def _gaya(ukuran=9, tebal=False, tengah=False, naik=1.2):
    return ParagraphStyle(f"g{ukuran}{tebal}{tengah}", fontName="Helvetica-Bold" if tebal else "Helvetica",
                          fontSize=ukuran, leading=ukuran * naik, alignment=1 if tengah else 0)


def _p(teks, **gaya):
    return Paragraph(escape(str(teks)), _gaya(**gaya))


def _isian(c, x, y, teks, lebar, font="Helvetica", ukuran=10):
    """Tulis teks, dibungkus bila panjang, lalu garis putus sampai batas kanan. Mengembalikan y berikutnya."""
    baris = [""]
    for kata in teks.split() or [""]:
        calon = f"{baris[-1]} {kata}".strip()
        if baris[-1] and stringWidth(calon, font, ukuran) > lebar:
            baris.append(kata)
        else:
            baris[-1] = calon
    c.setFont(font, ukuran)
    for i, isi in enumerate(baris):
        c.drawString(x, y - i * ukuran * 1.25, isi)
    akhir = x + stringWidth(baris[-1] + " ", font, ukuran)
    n = int((x + lebar - akhir) / stringWidth("-", "Helvetica", 10))
    c.setFont("Helvetica", 10)
    c.drawString(akhir, y - (len(baris) - 1) * ukuran * 1.25, "-" * max(n, 0))
    return y - len(baris) * ukuran * 1.25


def _tabel(temuan, kosong_7f):
    rows = [[_p(x, tebal=True, tengah=True) for x in ("No.", "Perihal", "", "YA", "TIDAK", "KETERANGAN")]]
    gaya = [("GRID", (0, 0), (-1, -1), .6, colors.black), ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ("SPAN", (1, 0), (2, 0)), ("TOPPADDING", (0, 0), (-1, -1), 1),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 3), ("LEFTPADDING", (0, 0), (-1, -1), 5),
            ("RIGHTPADDING", (0, 0), (-1, -1), 4)]
    centang = lambda: _p("√", ukuran=11, tengah=True)
    for kode, teks, kena in jawaban(temuan):
        if kode == "7a":
            rows.append([_p("7."), _p("Apakah data verifikasi:"), "", "", "", ""])
            i = len(rows) - 1
            gaya.append(("SPAN", (1, i), (2, i)))
            awal7 = i
        ya = tidak = ""
        if kena:
            tidak = centang()
        elif not (kode == "7f" and kosong_7f):
            ya = centang()
        ket = [_p(k, ukuran=7.5) for k in keterangan(kena)] or ""
        i = len(rows)
        if kode.startswith("7"):
            rows.append(["", _p(kode[1] + "."), _p(teks), ya, tidak, ket])
        else:
            rows.append([_p(kode + "."), _p(teks), "", ya, tidak, ket])
            gaya.append(("SPAN", (1, i), (2, i)))
    gaya += [("SPAN", (0, awal7), (0, len(rows) - 1))]
    t = Table(rows, colWidths=[27, 22, 172, 41, 38, 177])
    t.setStyle(TableStyle(gaya))
    return t


def buat_pdf(kepala, halaman, isian):
    """kepala: tgl_order, pemilik, alamat. halaman: [(sub, temuan yang tampil)].
    isian: tgl_periksa, nama, nip, tgl_ketua, ketua, nip_ketua, kosong_7f."""
    keluar = io.BytesIO()
    lebar_hal, tinggi_hal = A4
    c = Canvas(keluar, pagesize=A4)
    c.setTitle("KUHPV " + (halaman[0][0].rsplit(".", 1)[0] if halaman else ""))
    kiri, kanan = 50, 539
    for sub, temuan in halaman:
        c.drawImage(KOP, 30, tinggi_hal - 103, width=535, height=103)
        c.setLineWidth(.8)
        atas = tinggi_hal - 111
        c.setFont("Helvetica-Bold", 11)
        c.drawCentredString((kiri + kanan) / 2, atas - 11, "KAJI ULANG")
        c.setFont("Helvetica-Bold", 10)
        c.drawCentredString((kiri + kanan) / 2, atas - 24, "HASIL PEKERJAAN VERIFIKASI")
        c.line(kiri, atas - 29, kanan, atas - 29)

        y = atas - 50
        c.setFont("Helvetica", 10)
        c.drawString(55, y, "Nomor Order")
        _isian(c, 130, y, f": {sub}", 176)
        c.setFont("Helvetica", 10)
        c.drawString(314, y, "Tanggal")
        y = _isian(c, 366, y, f": {tulis_hari(kepala.get('tgl_order'))}", 168) - 11
        c.setFont("Helvetica", 10)
        c.drawString(55, y, "Nama Instansi")
        c.drawString(130, y, ":")
        y = _isian(c, 137, y - 1, str(kepala.get("pemilik", "")).upper(), 397, "Helvetica-Bold", 9) - 2
        c.setFont("Helvetica", 10)
        c.drawString(55, y, "Alamat")
        c.drawString(130, y, ":")
        y = _isian(c, 137, y - 1, str(kepala.get("alamat", "")), 397, "Helvetica", 8.5)

        # tabel perihal; diperkecil bila keterangannya sangat banyak
        atas_tabel, dasar_tabel = y - 4, 205
        isi = KeepInFrame(477, atas_tabel - dasar_tabel, [_tabel(temuan, isian.get("kosong_7f"))], mode="shrink")
        Frame(55.5, dasar_tabel, 477.5, atas_tabel - dasar_tabel, 0, 0, 0, 0).addFromList([isi], c)

        dasar, garis, tengah = 66, 190, 309
        c.line(kiri, garis, kanan, garis)
        c.line(tengah, garis, tengah, dasar)
        c.rect(kiri, dasar, kanan - kiri, atas - dasar)
        kolom = ((55, 120, ("", "Diperiksa oleh", f"Tanggal {tulis_hari(isian['tgl_periksa'])}"),
                  isian["nama"], isian["nip"]),
                 (315, 374, ("Mengetahui,", "Ketua Tim Bimbingan Mutu", f"Tanggal {tulis_hari(isian['tgl_ketua'])}"),
                  isian["ketua"], isian["nip_ketua"]))
        for x, x_isi, judul, nama, nip in kolom:
            c.setFont("Helvetica", 10)
            for i, teks in enumerate(judul):
                c.drawString(x, garis - 10 - i * 13, teks)
            for i, (label, teks) in enumerate((("Nama", nama), ("NIP", nip))):
                y_nama = 84 - i * 13
                c.setFont("Helvetica", 10)
                c.drawString(x, y_nama, label)
                batas = (tengah if x < tengah else kanan) - x_isi - 3
                ukuran = min(10, 10 * batas / max(stringWidth(f": {teks}", "Helvetica", 10), 1))
                c.setFont("Helvetica", ukuran)
                c.drawString(x_isi, y_nama, f": {teks}")
        c.setFont("Helvetica-Oblique", 9)
        c.drawRightString(kanan, 45, FORM)
        c.showPage()
    c.save()
    return keluar.getvalue()
