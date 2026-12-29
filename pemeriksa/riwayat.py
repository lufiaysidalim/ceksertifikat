"""Riwayat evaluasi di komputer sendiri (folder laporan/). Dokumen asli tidak disimpan.

Sembunyikan/hapus temuan dicatat di SATU berkas (tindakan.json) dan diterapkan saat
data dibaca, sehingga semua menu selalu sama.
"""
import hashlib
import json
import os
import re
from contextlib import contextmanager
from datetime import datetime, timedelta
from pathlib import Path

from .laporan import buat_pdf, pdf_rekap
from .util import NAMA_BULAN

# versi web mengarahkan data ke penyimpanan browser lewat PEMERIKSA_DATA
FOLDER = Path(os.environ.get("PEMERIKSA_DATA") or Path(__file__).resolve().parent.parent / "laporan")
TEMUAN = ("BEDA", "CEK")
# Versi web tidak menyimpan PDF (dibuat saat diunduh), agar setiap perubahan cepat.
TULIS_PDF = True


def _berkas_tindakan():
    return FOLDER / "tindakan.json"


def tindakan():
    try:
        return json.loads(_berkas_tindakan().read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def _tulis_json(berkas, isi):
    """Tulis lewat berkas sementara agar tidak rusak bila terputus."""
    FOLDER.mkdir(exist_ok=True)
    sementara = berkas.with_suffix(".tmp")
    sementara.write_text(json.dumps(isi, ensure_ascii=False, indent=1), encoding="utf-8")
    sementara.replace(berkas)


def _tulis_tindakan(isi):
    _tulis_json(_berkas_tindakan(), isi)


def _berkas_catatan():
    return FOLDER / "catatan.json"


def catatan_ubahan():
    """{kunci temuan: {"teks": catatan pengganti, ...}}"""
    try:
        return json.loads(_berkas_catatan().read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def ubah_catatan(daftar_temuan, teks):
    """Ganti narasi catatan temuan. teks kosong = kembali ke catatan asli."""
    teks = str(teks or "").strip()
    orders = {t["order"] for t in daftar_temuan}
    with _merekam(orders):
        isi = catatan_ubahan()
        for t in daftar_temuan:
            if not teks or teks == str(t.get("asli", t["catatan"])).strip():
                isi.pop(t["kunci"], None)
            else:
                isi[t["kunci"]] = {"teks": teks, "order": t["order"], "sub": t["sub"],
                                   "waktu": datetime.now().isoformat(timespec="seconds")}
        _tulis_json(_berkas_catatan(), isi)
    return perbarui_pdf(orders)


def _dengan_catatan(b, kunci, ubahan):
    """Baris/temuan dengan catatan pengganti; catatan bawaan disimpan di "asli"."""
    if kunci not in ubahan:
        return b
    return dict(b, catatan=ubahan[kunci]["teks"], asli=b["catatan"])


# ---------------------------------------------------------------- kembali ke pemeriksaan awal
def jumlah_ubahan(order=None):
    """Banyaknya temuan yang diubah manual (disembunyikan, dihapus, atau catatannya diganti)."""
    return len({k for isi in (tindakan(), catatan_ubahan()) for k, v in isi.items()
                if order is None or v.get("order") == order})


def kembalikan_awal(order=None):
    """Buang semua ubahan manual satu order (None = semua order). Hasil pemeriksaan asli tidak pernah diubah."""
    orders = {v.get("order") for isi in (tindakan(), catatan_ubahan()) for v in isi.values()
              if order is None or v.get("order") == order}
    with _merekam(orders):
        for o in orders:
            _pasang(o, {"tindakan": {}, "catatan": {}})
    return perbarui_pdf(orders) if orders else []


# ---------------------------------------------------------------- mundur / maju
BATAS_JEJAK = 50  # langkah yang diingat per order
_ISI = {"tindakan": (tindakan, _berkas_tindakan), "catatan": (lambda: catatan_ubahan(), lambda: _berkas_catatan())}


def _berkas_jejak():
    return FOLDER / "jejak.json"


def jejak():
    try:
        return json.loads(_berkas_jejak().read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def _keadaan(order):
    """Ubahan manual satu order saat ini."""
    return {nama: {k: v for k, v in baca().items() if v.get("order") == order}
            for nama, (baca, _) in _ISI.items()}


def _pasang(order, keadaan):
    for nama, (baca, berkas) in _ISI.items():
        lain = {k: v for k, v in baca().items() if v.get("order") != order}
        _tulis_json(berkas(), {**lain, **keadaan[nama]})


def _inti(keadaan):
    """Tanpa jam: menyembunyikan yang sudah tersembunyi bukan perubahan."""
    return {nama: {k: (v.get("aksi"), v.get("teks")) for k, v in isi.items()} for nama, isi in keadaan.items()}


@contextmanager
def _merekam(orders):
    """Catat keadaan sebelum perubahan, agar bisa dimundurkan."""
    sebelum = {o: _keadaan(o) for o in orders}
    yield
    isi = jejak()
    for o, lama in sebelum.items():
        if _inti(lama) != _inti(_keadaan(o)):
            satu = isi.setdefault(o, {"mundur": [], "maju": []})
            satu["mundur"] = (satu["mundur"] + [lama])[-BATAS_JEJAK:]
            satu["maju"] = []  # perubahan baru menghapus cabang "setelahnya"
    _tulis_json(_berkas_jejak(), isi)


def jumlah_jejak(order):
    satu = jejak().get(order, {})
    return {arah: len(satu.get(arah, [])) for arah in ("mundur", "maju")}


def geser(order, arah):
    """arah "mundur" = simpanan sebelumnya, "maju" = simpanan setelahnya."""
    isi = jejak()
    satu = isi.get(order, {})
    if not satu.get(arah):
        return []
    sekarang = _keadaan(order)
    _pasang(order, satu[arah].pop())
    satu["maju" if arah == "mundur" else "mundur"].append(sekarang)
    _tulis_json(_berkas_jejak(), isi)
    return perbarui_pdf({order})


# ---------------------------------------------------------------- cadangkan dan pulihkan
PENANDA = "pemeriksa-sertifikat"


def cadangan():
    """Semua riwayat, temuan tersembunyi/terhapus, dan catatan, sebagai satu teks JSON."""
    evaluasi = {r["kode"]: {k: v for k, v in r.items() if k != "kode"} for r in daftar()}
    return json.dumps({"aplikasi": PENANDA, "dibuat": datetime.now().isoformat(timespec="seconds"),
                       "evaluasi": evaluasi, "tindakan": tindakan(), "catatan": catatan_ubahan()},
                      ensure_ascii=False)


def pulihkan(teks, ganti=False):
    """ganti=False: digabung dengan data yang ada (tidak ada yang hilang).
    ganti=True: data sekarang dibuang, diganti isi cadangan. Mengembalikan jumlah evaluasi di cadangan."""
    # seluruh berkas diperiksa dulu, baru menulis
    try:
        isi = json.loads(teks)
        assert isi["aplikasi"] == PENANDA
        evaluasi, aksi, ubahan = isi["evaluasi"], isi["tindakan"], isi["catatan"]
        for kode, r in evaluasi.items():
            assert re.fullmatch(r"[0-9A-Za-z.-]+_[0-9A-Za-z._-]+", kode)
            assert isinstance(r["data"], dict) and r["order"] and datetime.fromisoformat(r["waktu"])
        assert all(isinstance(v, dict) for v in [*aksi.values(), *ubahan.values()])
    except (ValueError, KeyError, TypeError, AttributeError, AssertionError):
        raise ValueError("Ini bukan file cadangan Pemeriksa Sertifikat, atau filenya rusak. "
                         "Data yang ada tidak diubah.") from None
    FOLDER.mkdir(exist_ok=True)
    if ganti:
        for r in daftar():
            hapus(r["kode"], perbarui=False)
    for kode, r in evaluasi.items():
        _tulis_json(FOLDER / f"{kode}.json", r)
    _tulis_tindakan(aksi if ganti else {**tindakan(), **aksi})
    _tulis_json(_berkas_catatan(), ubahan if ganti else {**catatan_ubahan(), **ubahan})
    _berkas_jejak().unlink(missing_ok=True)  # langkah mundur/maju lama tidak cocok lagi
    perbarui_pdf()
    return len(evaluasi)


def kunci_temuan(order, sub, b):
    """Temuan yang sama persis = kunci sama. Bila nilainya berubah, muncul lagi."""
    bahan = [order, sub] + [str(b.get(k, "-")) for k in ("no", "status", "catatan", "ko", "cp", "ks")]
    return hashlib.sha1("\x1f".join(bahan).encode()).hexdigest()


def atur(daftar_temuan, aksi):
    """aksi: 'sembunyi', 'hapus', 'permanen' (hapus permanen), atau None (tampilkan/kembalikan).

    Temuan = hasil temuan()/tersembunyi()/terhapus()."""
    orders = {t["order"] for t in daftar_temuan}
    with _merekam(orders):
        isi = tindakan()
        for t in daftar_temuan:
            if aksi is None:
                isi.pop(t["kunci"], None)
            else:
                isi[t["kunci"]] = {"aksi": aksi, "order": t["order"], "sub": t["sub"],
                                   "waktu": datetime.now().isoformat(timespec="seconds")}
        _tulis_tindakan(isi)
    return perbarui_pdf(orders)


def terapkan(order, data):
    """Salinan data; temuan yang disembunyikan/dihapus berstatus MANUAL, catatan yang diubah diganti."""
    t, ubahan = tindakan(), catatan_ubahan()

    def satu(sub, b):
        if b["status"] not in TEMUAN:
            return b
        kunci = kunci_temuan(order, sub, b)
        if kunci in t:
            return dict(b, status="MANUAL", catatan="Sudah dicek manual.")
        return _dengan_catatan(b, kunci, ubahan)
    return {sub: [satu(sub, b) for b in baris] for sub, baris in data.items()}


def _temuan_mentah(order, data):
    ubahan = catatan_ubahan()
    for sub, baris in data.items():
        for b in baris:
            if b["status"] in TEMUAN:
                kunci = kunci_temuan(order, sub, b)
                yield _dengan_catatan({"order": order, "sub": sub, "no": b["no"], "poin": b["poin"],
                                       "status": b["status"], "asal": b.get("asal", ""),
                                       "catatan": b["catatan"], "kunci": kunci}, kunci, ubahan)


def temuan(order, data):
    """Temuan yang masih tampil."""
    t = tindakan()
    return [x for x in _temuan_mentah(order, data) if x["kunci"] not in t]


def _bertindakan(order, data, aksi):
    t = tindakan()
    return [x for x in _temuan_mentah(order, data) if t.get(x["kunci"], {}).get("aksi") == aksi]


def tersembunyi(order, data):
    """Temuan yang disembunyikan (tetap di tabel, abu-abu)."""
    return _bertindakan(order, data, "sembunyi")


def terhapus(order, data):
    """Temuan yang dihapus tetapi masih bisa dikembalikan. Yang dihapus permanen tidak termasuk."""
    return _bertindakan(order, data, "hapus")


def simpan(order, data, masalah, waktu=None, perbarui=True, kepala=None):
    FOLDER.mkdir(exist_ok=True)
    waktu = waktu or datetime.now()
    kode = f"{waktu:%Y%m%d-%H%M%S-%f}_{re.sub(r'[^0-9A-Za-z.-]', '_', order)}"
    isi = {"order": order, "waktu": waktu.isoformat(timespec="seconds"), "masalah": masalah, "data": data}
    if kepala:
        isi["kepala"] = kepala
    (FOLDER / f"{kode}.json").write_text(json.dumps(isi, ensure_ascii=False, default=str), encoding="utf-8")
    if perbarui:
        perbarui_pdf({order})
    return kode


def daftar():
    """Semua evaluasi, yang terbaru di atas. File rusak dilewati."""
    hasil = []
    for f in sorted(FOLDER.glob("*_*.json"), reverse=True):
        try:
            r = json.loads(f.read_text(encoding="utf-8"))
            if "data" not in r:  # riwayat versi sebelumnya: hanya ringkasan temuan
                r["data"] = {sub: isi["temuan"] for sub, isi in r["sub"].items()}
            r["order"], r["waktu"]
        except (OSError, ValueError, KeyError, TypeError):
            continue
        r["kode"] = f.stem
        hasil.append(r)
    return hasil


def pdf(r):
    """Laporan PDF dari riwayat, mengikuti temuan yang sedang disembunyikan."""
    return buat_pdf(r["order"], terapkan(r["order"], r["data"]), r.get("masalah", []), r["waktu"])


def per_order(evaluasi=None):
    """{order: {sub: (baris, waktu)}} dengan hasil terbaru tiap sub order."""
    gabung = {}
    for r in reversed(daftar() if evaluasi is None else evaluasi):
        for sub, baris in r["data"].items():
            gabung.setdefault(r["order"], {})[sub] = (baris, r["waktu"])
    return gabung


BELUM = "Belum diperiksa (file tidak diunggah/gagal): "


def bulan_order(semua=None):
    """{'2026-12': {order: {sub: (baris, waktu)}}}. Satu order hanya masuk SATU bulan:
    bulan pemeriksaan terakhirnya, dengan hasil terbaru semua sub order."""
    hasil = {}
    for order, subs in (per_order() if semua is None else semua).items():
        hasil.setdefault(max(w for _, w in subs.values())[:7], {})[order] = subs
    return hasil


def order_ganda():
    """Nomor order yang punya lebih dari satu evaluasi di riwayat."""
    nomor = [r["order"] for r in daftar()]
    return sorted({o for o in nomor if nomor.count(o) > 1})


def gabung():
    """Satukan semua evaluasi bernomor order sama; per sub order hanya hasil terbaru yang disimpan."""
    ganda = order_ganda()
    for order in ganda:
        lama = [r for r in daftar() if r["order"] == order]  # terbaru di depan
        subs = per_order(lama)[order]
        data = {sub: subs[sub][0] for sub in sorted(subs)}
        belum, masalah = set(), []
        for r in lama:
            for m in r.get("masalah", []):
                if m.startswith(BELUM):
                    belum.update(m[len(BELUM):].split(", "))
        masalah = [m for m in lama[0].get("masalah", []) if not m.startswith(BELUM)]
        if belum - set(data):
            masalah.append(BELUM + ", ".join(sorted(belum - set(data))))
        # tulis gabungan dulu, baru hapus yang lama
        baru = simpan(order, data, masalah, datetime.fromisoformat(lama[0]["waktu"]), perbarui=False,
                      kepala=next((r["kepala"] for r in lama if r.get("kepala")), None))
        for r in lama:
            if r["kode"] != baru:
                hapus(r["kode"], perbarui=False)
    if ganda:
        perbarui_pdf(set(ganda))
    return ganda


URUTAN = ["Tanggal terbaru", "Tanggal terlama", "Nomor order kecil → besar", "Nomor order besar → kecil"]


def urutkan(item, pilihan, order, waktu):
    """Urutkan daftar; `order` dan `waktu` adalah fungsi pengambil nilai."""
    if pilihan.startswith("Tanggal"):
        return sorted(item, key=waktu, reverse=pilihan == URUTAN[0])
    return sorted(item, key=order, reverse=pilihan == URUTAN[3])


# ---------------------------------------------------------------- berkas PDF di folder laporan/
NAMA_REKAP = "rekaplaporanorder.pdf"


def nama_order(order):
    return f"laporanorder{re.sub(r'[^0-9A-Za-z.-]', '_', order)}.pdf"


def nama_bulan(bulan):
    """'2026-02' -> 'lapbul02februari2026'."""
    tahun, angka = bulan.split("-")
    return f"lapbul{angka}{NAMA_BULAN[int(angka) - 1].lower()}{tahun}"


def _temuan_per_sub(order, subs):
    """[(sub, waktu, temuan yang tampil)] dari {sub: (baris, waktu)}."""
    return [(sub, w, temuan(order, {sub: baris})) for sub, (baris, w) in sorted(subs.items())]


def pdf_order(order, subs, evaluasi):
    """Laporan satu order: hasil terbaru semua sub order yang pernah dievaluasi."""
    data = terapkan(order, {sub: baris for sub, (baris, _) in sorted(subs.items())})
    masalah = next((r.get("masalah", []) for r in evaluasi if r["order"] == order), [])
    # "belum diperiksa" dari satu unggahan tidak berlaku lagi bila sub lain sudah dievaluasi
    masalah = [m for m in masalah if not m.startswith("Belum diperiksa")]
    return buat_pdf(order, data, masalah, max(w for _, w in subs.values()))


def pdf_rekaporder():
    ringkasan, orders = [], []
    for order, subs in sorted(per_order().items()):
        per_sub = _temuan_per_sub(order, subs)
        semua = [t for _, _, daftar_t in per_sub for t in daftar_t]
        ringkasan.append((order, len(subs), sum(t["status"] == "BEDA" for t in semua),
                          sum(t["status"] == "CEK" for t in semua)))
        orders.append((order, per_sub))
    return pdf_rekap("Rekap Laporan Order", orders, ringkasan)


def pdf_bulan(bulan):
    """Laporan bulanan: hanya order yang masih punya temuan, menurut waktu evaluasi."""
    orders = bulan_order().get(bulan, {})
    isi = [(order, _temuan_per_sub(order, subs)) for order, subs in sorted(orders.items())]
    isi = [(order, per_sub) for order, per_sub in isi if any(t for _, _, t in per_sub)]
    judul = f"Laporan Bulanan Evaluasi - {NAMA_BULAN[int(bulan[5:]) - 1]} {bulan[:4]}"
    return pdf_rekap(judul, isi)


def perbarui_pdf(orders=None):
    """Tulis ulang PDF agar sama dengan riwayat. `orders` = hanya order itu yang berubah.

    Mengembalikan nama berkas yang gagal ditulis (biasanya sedang dibuka di program lain).
    """
    if not TULIS_PDF:  # sisa PDF simpanan versi lama dibuang
        for f in FOLDER.glob("*.pdf"):
            f.unlink(missing_ok=True)
        return []
    evaluasi = daftar()
    semua = per_order(evaluasi)
    bulan = set(bulan_order(semua))
    tugas = {nama_order(o): (lambda o=o: pdf_order(o, semua[o], evaluasi))
             for o in semua if orders is None or o in orders or not (FOLDER / nama_order(o)).exists()}
    if semua:
        tugas[NAMA_REKAP] = pdf_rekaporder
    for b in bulan:
        tugas[f"{nama_bulan(b)}.pdf"] = lambda b=b: pdf_bulan(b)
    # buang PDF yang riwayatnya sudah dihapus
    berlaku = {nama_order(o) for o in semua} | {f"{nama_bulan(b)}.pdf" for b in bulan}
    berlaku |= {NAMA_REKAP} if semua else set()
    gagal = []
    for f in FOLDER.glob("*.pdf"):
        if f.name.startswith(("laporanorder", "lapbul", "rekaplaporan")) and f.name not in berlaku:
            try:
                f.unlink()
            except OSError:
                gagal.append(f.name)
    for nama, buat in tugas.items():
        try:
            (FOLDER / nama).write_bytes(buat())
        except OSError:
            gagal.append(nama)
    return gagal


def kepala_order(order):
    """Data kartu order dari evaluasi terbaru. Riwayat lama: diambil dari kolom kartu order (poin 2, 4, 5)."""
    milik = [r for r in daftar() if r["order"] == order]  # terbaru di depan
    for r in milik:
        if r.get("kepala"):
            return dict(r["kepala"])
    hasil = {"tgl_order": "", "pemilik": "", "alamat": "", "sub_ko": []}
    for r in milik:
        for baris in r["data"].values():
            for b in baris:
                kunci_ko = {2: "tgl_order", 4: "pemilik", 5: "alamat"}.get(b["no"])
                if kunci_ko and not hasil[kunci_ko] and b.get("ko", "-") != "-":
                    hasil[kunci_ko] = b["ko"]
    return hasil


def hapus(kode, perbarui=True):
    order = next((r["order"] for r in daftar() if r["kode"] == kode), None)
    for akhiran in (".pdf", ".json"):
        (FOLDER / f"{kode}{akhiran}").unlink(missing_ok=True)
    if perbarui:
        perbarui_pdf({order})


def hapus_lama(hari):
    """Hapus riwayat yang lebih tua dari `hari` hari (0 = semua). Mengembalikan jumlahnya."""
    batas = datetime.now() - timedelta(days=hari)
    lama = [r["kode"] for r in daftar() if hari == 0 or datetime.fromisoformat(r["waktu"]) < batas]
    for kode in lama:
        hapus(kode, perbarui=False)
    if lama:
        perbarui_pdf()
    return len(lama)
