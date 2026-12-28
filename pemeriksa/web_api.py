"""Jembatan antara halaman web (worker.js) dan pemeriksaan Python. Semua balasan berupa JSON."""
import csv
import io
import json
import shutil
from datetime import datetime
from pathlib import Path

from .sorot import siapkan
from . import alat, aturan, kuhpv, riwayat
from .laporan import buat_pdf, hitung
from .proses import langkah
from .util import NAMA_BULAN
from .versi import VERSI
from .waktu import waktu_lengkap

UNGGAH = Path("/tmp/unggah")
KELUAR = Path("/tmp/keluar")
_kerja = None  # evaluasi yang sedang berjalan
_terakhir = None  # hasil terakhir, bila tidak tersimpan di riwayat
_kepala = None  # kepala kartu order evaluasi berjalan


def panggil(op, argumen):
    try:
        return json.dumps({"ok": True, "isi": OPERASI[op](**json.loads(argumen))}, ensure_ascii=False, default=str)
    except Exception as e:  # pesan kesalahan ditampilkan di halaman
        return json.dumps({"ok": False, "pesan": str(e) or type(e).__name__}, ensure_ascii=False)


# ---------------------------------------------------------------- evaluasi
def mulai(order, ko, cp, ks, sk):
    """ko/cp/ks/sk: jalur berkas yang sudah ditulis halaman web ke UNGGAH."""
    global _kerja, _kepala
    _kepala = None
    order = order.strip()
    if not (order and ko and (ks or sk)):
        raise ValueError("Wajib: nomor order, kartu order, dan konsep sertifikat atau surat keterangan.")
    dibuka = []

    def buka(jalur):
        dibuka.append(open(jalur, "rb"))
        return dibuka[-1]
    _kerja = (order, langkah(order, buka(ko), [buka(x) for x in cp], [buka(x) for x in ks],
                             [buka(x) for x in sk]), dibuka)


def maju():
    """Satu langkah. Balasan berisi rincian pekerjaan BERIKUTNYA, atau hasil bila selesai."""
    global _kerja, _terakhir, _kepala
    order, gen, dibuka = _kerja
    try:
        _, pesan, rincian = next(gen)
        _kepala = rincian.pop("kepala", _kepala)
        return {"selesai": False, "pesan": pesan, **rincian}
    except StopIteration as s:
        data, masalah = s.value
        waktu = datetime.now()
        _terakhir = {"order": order, "data": data, "masalah": masalah, "kode": "",
                     "waktu": waktu.isoformat(timespec="seconds")}
        peringatan = ""
        if data:
            try:
                _terakhir["kode"] = riwayat.simpan(order, data, masalah, waktu, kepala=_kepala)
            except OSError as e:
                peringatan = f"Laporan tidak bisa disimpan ke riwayat: {e}"
        _bersihkan()
        return {"selesai": True, "kode": _terakhir["kode"], "peringatan": peringatan}
    except Exception:
        _bersihkan()
        raise


def _bersihkan():
    global _kerja
    if _kerja:
        for f in _kerja[2]:
            f.close()
    _kerja = None
    shutil.rmtree(UNGGAH, ignore_errors=True)


def _cari_evaluasi(kode):
    for r in riwayat.daftar():
        if r["kode"] == kode:
            return r
    if _terakhir and _terakhir["kode"] == kode:
        return _terakhir
    raise ValueError("Riwayat evaluasi ini sudah tidak ada.")


def _temuan(order, data):
    return {"tampil": riwayat.temuan(order, data), "sembunyi": riwayat.tersembunyi(order, data),
            "hapus": riwayat.terhapus(order, data), "ubahan": riwayat.jumlah_ubahan(order),
            **riwayat.jumlah_jejak(order)}


def evaluasi(kode):
    r = _cari_evaluasi(kode)
    data = riwayat.terapkan(r["order"], r["data"])
    # baris temuan diberi kunci agar catatannya bisa diubah dari tabel rinci
    data = {sub: [dict(b, kunci=riwayat.kunci_temuan(r["order"], sub, asli)) if b["status"] in riwayat.TEMUAN else b
                  for asli, b in zip(r["data"][sub], baris)] for sub, baris in data.items()}
    return {"order": r["order"], "waktu": waktu_lengkap(r["waktu"]), "masalah": r.get("masalah", []),
            "sub": [{"sub": s, "jumlah": hitung(b), "baris": siapkan(b)} for s, b in data.items()],
            **_temuan(r["order"], r["data"])}


# ---------------------------------------------------------------- daftar
def daftar_riwayat(urut):
    semua = riwayat.urutkan(riwayat.daftar(), urut, lambda r: r["order"], lambda r: r["waktu"])
    return [{"kode": r["kode"], "order": r["order"], "waktu": waktu_lengkap(r["waktu"]), "sub": list(r["data"]),
             **_temuan(r["order"], r["data"])} for r in semua]


def _per_order(orders, urut):
    hasil = []
    for order, subs in riwayat.urutkan(list(orders.items()), urut, lambda x: x[0],
                                       lambda x: max(w for _, w in x[1].values())):
        kumpul = {"tampil": [], "sembunyi": [], "hapus": []}
        for sub, (baris, _) in sorted(subs.items()):
            for k, v in _temuan(order, {sub: baris}).items():
                if k in kumpul:
                    kumpul[k] += v
        hasil.append({"order": order, "alat": len(subs), "ubahan": riwayat.jumlah_ubahan(order),
                      **riwayat.jumlah_jejak(order),
                      "waktu": waktu_lengkap(max(w for _, w in subs.values())), **kumpul})
    return hasil


def daftar_order(urut):
    return _per_order(riwayat.per_order(), urut)


def bulanan(bulan, urut):
    per_bulan = riwayat.bulan_order()
    pilihan = sorted(per_bulan, reverse=True)
    if bulan not in pilihan:
        bulan = pilihan[0] if pilihan else ""
    orders = _per_order(per_bulan.get(bulan, {}), urut)
    return {"bulan": bulan, "jumlah_order": len(orders),
            "pilihan": [{"kunci": b, "nama": f"{NAMA_BULAN[int(b[5:]) - 1]} {b[:4]}"} for b in pilihan],
            "order": [o for o in orders if o["tampil"] or o["sembunyi"] or o["hapus"]]}


def order_ganda():
    return riwayat.order_ganda()


def gabung():
    return riwayat.gabung()


def atur(temuan, aksi):
    return riwayat.atur(temuan, aksi)


def ubah_catatan(temuan, teks):
    """Balasan cukup untuk memperbarui tampilan tanpa menggambar ulang halaman."""
    gagal = riwayat.ubah_catatan(temuan, teks)
    order = temuan[0]["order"]
    return {"gagal": gagal, "ubahan": riwayat.jumlah_ubahan(order), **riwayat.jumlah_jejak(order)}


def kembalikan_awal(order=None):
    return riwayat.kembalikan_awal(order)


def geser(order, arah):
    return riwayat.geser(order, arah)


def cadangkan():
    return _tulis(f"cadangan-pemeriksa-{datetime.now():%Y-%m-%d}.json", riwayat.cadangan().encode("utf-8"))


def pulihkan(jalur, ganti):
    try:
        return riwayat.pulihkan(Path(jalur).read_text(encoding="utf-8-sig"), ganti)
    finally:
        shutil.rmtree(UNGGAH, ignore_errors=True)


def hapus_evaluasi(kode):
    riwayat.hapus(kode)


def hapus_lama(hari):
    return riwayat.hapus_lama(hari)


# ---------------------------------------------------------------- form KUHPV
def _halaman_kuhpv(order):
    subs = riwayat.per_order().get(order)
    if not subs:
        raise ValueError("Order ini tidak ada lagi di riwayat.")
    return [(sub, riwayat.temuan(order, {sub: baris})) for sub, (baris, _) in sorted(subs.items())]


def data_kuhpv(order):
    halaman = _halaman_kuhpv(order)
    kepala = riwayat.kepala_order(order)
    sudah = {sub for sub, _ in halaman}
    kepala["tgl_order"] = kuhpv.tulis_hari(kepala.get("tgl_order"))
    return {"kepala": kepala, "belum": [s for s in kepala.pop("sub_ko", []) if s not in sudah],
            "halaman": [{"sub": sub, "tidak": [kode for kode, _, kena in kuhpv.jawaban(t) if kena],
                         "ragu": sum(x["status"] == "CEK" for x in t)} for sub, t in halaman]}


def cetak_kuhpv(order, kepala, isian):
    nama = f"kuhpv{riwayat.nama_order(order)[len('laporanorder'):]}"
    return _tulis(nama, kuhpv.buat_pdf(kepala, _halaman_kuhpv(order), isian))


# ---------------------------------------------------------------- unduhan
def _tulis(nama, isi):
    KELUAR.mkdir(parents=True, exist_ok=True)
    (KELUAR / nama).write_bytes(isi)
    return {"jalur": str(KELUAR / nama), "nama": nama}


def pdf(jenis, kunci=""):
    if jenis == "evaluasi":
        r = _cari_evaluasi(kunci)
        data = riwayat.terapkan(r["order"], r["data"])
        return _tulis(riwayat.nama_order(r["order"]), buat_pdf(r["order"], data, r.get("masalah", []), r["waktu"]))
    if jenis == "order":
        return _tulis(riwayat.nama_order(kunci),
                      riwayat.pdf_order(kunci, riwayat.per_order()[kunci], riwayat.daftar()))
    if jenis == "rekap":
        return _tulis(riwayat.NAMA_REKAP, riwayat.pdf_rekaporder())
    return _tulis(f"{riwayat.nama_bulan(kunci)}.pdf", riwayat.pdf_bulan(kunci))


def csv_temuan(jenis, kunci=""):
    """CSV untuk Excel: semua order, atau satu bulan."""
    if jenis == "bulan":
        orders, nama = bulanan(kunci, riwayat.URUTAN[2])["order"], riwayat.nama_bulan(kunci)
    else:
        orders, nama = daftar_order(riwayat.URUTAN[2]), "rekaplaporanorder"
    teks = io.StringIO()
    tulis = csv.writer(teks, delimiter=";")
    tulis.writerow(["Order", "Sub order", "Hasil", "Poin", "Catatan"])
    for o in orders:
        for t in o["tampil"]:
            tulis.writerow([t["order"], t["sub"], {"BEDA": "Tidak cocok", "CEK": "Ragu-ragu"}[t["status"]],
                            f"{t['no']}. {t['poin']}", t["catatan"]])
    return _tulis(f"{nama}.csv", teks.getvalue().encode("utf-8-sig"))


# ---------------------------------------------------------------- pengaturan
def info():
    berkas = [f for f in riwayat.FOLDER.glob("*") if f.is_file()]
    return {"versi": VERSI, "urutan": riwayat.URUTAN, "poin": aturan.NAMA_POIN, "evaluasi": len(riwayat.daftar()), "ubahan": riwayat.jumlah_ubahan(),
            "ukuran_mb": round(sum(f.stat().st_size for f in berkas if f.suffix != ".pdf") / 1e6, 2)}


def baca_alat():
    return alat.daftar()


OPERASI = {f.__name__: f for f in (
    mulai, maju, evaluasi, order_ganda, gabung, daftar_riwayat, daftar_order, bulanan, atur, ubah_catatan, kembalikan_awal, geser, cadangkan, pulihkan, hapus_evaluasi, hapus_lama, pdf,
    csv_temuan, info, baca_alat, data_kuhpv, cetak_kuhpv)}
