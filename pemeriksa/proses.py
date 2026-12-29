"""Alur utama: baca semua file, pasangkan per sub order, periksa."""
import os
import re

from . import riwayat
from .util import SUB as POLA_SUB, ORDER as POLA_ORDER
from . import surat
from .aturan import BEDA, nomor_ganda, periksa, periksa_cerapan, tandai_asal, validasi_ulang
from .ekstrak import baca_cerapan, baca_kartu_order, baca_sertifikat, baca_ulang



def nomor_riwayat():
    """{sub order: nomor sertifikat} dari semua evaluasi tersimpan; yang terbaru dipakai."""
    hasil = {}
    for r in riwayat.daftar():
        for sub, baris in r["data"].items():
            for b in baris:
                if b.get("no") == 28 and b.get("ks"):
                    hasil.setdefault(sub, b["ks"])
    return hasil


def jalankan(order, file_ko, files_cp, files_ks, progres=lambda bagian, pesan: None, files_sk=()):
    """Jalankan semua langkah sekaligus. Lihat `langkah`."""
    kerja = langkah(order, file_ko, files_cp, files_ks, files_sk)
    while True:
        try:
            progres(*next(kerja)[:2])
        except StopIteration as selesai:
            return selesai.value


def langkah(order, file_ko, files_cp, files_ks, files_sk=()):
    """Generator: memberi (bagian, pesan, rincian) SEBELUM tiap pekerjaan, agar layar sempat diperbarui.

    File berupa objek dengan atribut .name (path atau file unggahan).

    Mengembalikan (data, daftar_masalah_file).
    """
    order = order.strip().upper()
    if not re.fullmatch(POLA_ORDER, order):
        raise ValueError("Format nomor order harus 00.000-00 atau V00.000-00, contoh 27.001-01.")
    if not file_ko:
        raise ValueError("Kartu order wajib diunggah.")
    yield 0.0, f"Analisa data kartu order {order}", {"tahap": "kartu order", "sub": order}
    ko = baca_kartu_order(file_ko)
    masalah = []
    if not ko["alat"]:
        raise ValueError("Daftar alat di kartu order tidak terbaca.")
    if ko["order"] != order:
        raise ValueError(f"Nomor order yang diketik ({order}) tidak sama dengan kartu order ({ko['order'] or 'tidak terbaca'}).")

    dokumen = {"cp": {}, "ks": {}, "sk": {}}
    berkas = {}  # (jenis, sub order) -> file asli, untuk dibaca ulang
    antre = [("cp", f, baca_cerapan) for f in files_cp] + [("ks", f, baca_sertifikat) for f in files_ks]
    antre += [("sk", f, surat.baca) for f in files_sk]
    total = len(antre) * 2 or 1
    nomor_ke = {"cp": 0, "ks": 0, "sk": 0}
    for i, (jenis, f, baca) in enumerate(antre):
        nama = os.path.basename(f.name)
        urut = re.search(POLA_SUB, nama)
        apa = {"cp": "cerapan", "ks": "sertifikat", "sk": "surat keterangan"}[jenis]
        # hitungan per jenis dokumen: cerapan, sertifikat, dan surat dihitung masing-masing
        nomor_ke[jenis] += 1
        yield i / total, (f"Analisa data {apa} " + (f"sub order {urut[0]}" if urut else nama)), {
            "tahap": apa, "ke": nomor_ke[jenis], "dari": sum(a[0] == jenis for a in antre),
            "sub": urut[0] if urut else nama}
        try:
            isi = baca(f)
        except Exception as e:  # satu file rusak tidak menghentikan yang lain
            masalah.append(f"{nama}: gagal dibaca ({type(e).__name__})")
            continue
        # surat keterangan yang terunggah di kotak sertifikat tetap diperiksa sebagai surat
        if jenis == "ks" and "SURAT KETERANGAN" in isi["teks"] and "/KET/" in isi["teks"]:
            jenis, isi = "sk", surat.baca(f)
        if jenis == "sk":
            # satu sub order boleh punya beberapa surat; satu surat bisa menyebut beberapa sub order
            tujuan = [urut[0]] if urut else sorted(set(re.findall(POLA_SUB, isi)))
            if not tujuan:
                masalah.append(f"{nama}: nomor sub order tidak ditemukan")
            for sub in tujuan:
                dokumen["sk"].setdefault(sub, []).append((nama, isi))
            continue
        # Nama file menentukan pasangan; isi dokumen tetap diperiksa terhadapnya.
        m = re.search(POLA_SUB, nama)
        sub = m[0] if m else isi["order"]
        if not sub:
            masalah.append(f"{nama}: nomor sub order tidak ditemukan")
        elif sub in dokumen[jenis]:
            masalah.append(f"{nama}: sub order {sub} diunggah dua kali")
        else:
            dokumen[jenis][sub] = isi
            berkas[jenis, sub] = f

    subs = sorted(set(dokumen["cp"]) | set(dokumen["ks"]) | set(dokumen["sk"]))
    data = {}
    for i, sub in enumerate(subs):
        yield .5 + i / len(subs) / 4, f"Validasi antar data sub order {sub}", {
            "tahap": "validasi", "ke": i + 1, "dari": len(subs), "sub": sub}
        try:
            cp, ks, sk = dokumen["cp"].get(sub), dokumen["ks"].get(sub), dokumen["sk"].get(sub)
            if sk:
                # tanpa sertifikat: seluruh sub order rusak/batal, cukup periksa suratnya
                baris = surat.longgarkan(periksa(sub, ko, cp, ks)) if ks else []
                if not ks and cp:
                    baris = periksa_cerapan(sub, ko, cp)
                data[sub] = baris + surat.periksa(sub, ko, sk, cp)
            else:
                data[sub] = periksa(sub, ko, cp, ks)
        except Exception as e:
            masalah.append(f"{sub}: gagal diperiksa ({type(e).__name__}: {e}). Cek manual.")
    nomor_ganda(data, {s: k["no_sert"] for s, k in dokumen["ks"].items() if k.get("no_sert")},
                nomor_riwayat())
    # hanya sub order yang punya temuan merah; dokumennya dibaca sekali lagi sebelum dilaporkan
    merah = {sub: sum(b["status"] == BEDA for b in data[sub]) for sub in subs if sub in data}
    ulang = [(sub, jenis) for sub, n in merah.items() if n for jenis in ("cp", "ks") if (jenis, sub) in berkas]
    teks = {}
    if not ulang:
        yield .95, "Validasi ulang: tidak ada dokumen dengan temuan merah", {
            "tahap": "validasi ulang", "ke": 0, "dari": 0, "sub": ""}
    for i, (sub, jenis) in enumerate(ulang):
        apa = {"cp": "cerapan", "ks": "sertifikat"}[jenis]
        yield .75 + i / len(ulang) / 4, f"Validasi ulang {apa} sub order {sub}", {
            "tahap": "validasi ulang", "ke": i + 1, "dari": len(ulang), "sub": sub,
            "apa": apa, "merah": merah[sub]}
        try:
            teks.setdefault(sub, {})[jenis] = baca_ulang(berkas[jenis, sub], jenis)
        except Exception as e:
            masalah.append(f"{sub}: {apa} gagal dibaca ulang ({type(e).__name__}). Cek manual.")
    for sub in data:
        validasi_ulang(data[sub], dokumen["cp"].get(sub), teks.get(sub))
    tandai_asal(data)
    belum = [f"{ko['order']}.{n:02d}" for n in ko["alat"] if f"{ko['order']}.{n:02d}" not in data]
    if belum:
        masalah.append("Belum diperiksa (file tidak diunggah/gagal): " + ", ".join(belum))
    # kepala kartu order: disimpan bersama hasil, dipakai menu Cetak KUHPV
    kepala = {k: ko.get(k, "") for k in ("tgl_order", "pemilik", "alamat")}
    kepala["sub_ko"] = [f"{ko['order']}.{n:02d}" for n in sorted(ko["alat"])]
    yield 1.0, "Membuat dokumen laporan", {"tahap": "laporan", "kepala": kepala}
    return data, masalah
