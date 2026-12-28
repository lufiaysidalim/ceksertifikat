"""Penyajian hasil: stabilo pada bagian yang bermasalah, dan tabel hasil pengujian (cek 25 & 26).

Stabilo dihitung saat ditampilkan, dari status baris saat itu: temuan yang disembunyikan atau
dihapus (status MANUAL) otomatis tidak ditandai lagi.
"""
import re
from difflib import SequenceMatcher

TEMUAN = ("BEDA", "CEK")


# ------------------------------------------------------------- tabel hasil pengujian
def angka_teks(a):
    """Angka cerapan tanpa notasi 1.8e-05, desimal dengan koma."""
    if a is None:
        return "-"
    return (f"{a:.10f}".rstrip("0").rstrip(".") or "0").replace(".", ",")


def _pecah(jenis, label):
    """Label titik uji -> (jenis pengujian, titik)."""
    label = label.replace(" hanya di sertifikat", "")
    pola = {
        "timbangan": r"(tare|weighing|eksentrisitas|Zero|TareSet|repeatability) ?(.*)",
        "stopwatch": r"(hitung ulang koreksi|koreksi|jam|menit|sekon)? ?(.*)",
        "termometer": r"(penunjukan |koreksi )?(T\d) (.*)",
        "thermohygro": r"(?:koreksi )?(suhu|kelembapan) (.*)",
        "gelas_ukur": r"(basah|kering) (.*)",
        "bejana": r"(Volume Sebenarnya|Ketidakpastian|Nilai Skala Utama|Kepekaan Leher) (.*)",
        "mass_comparator": r"(repeatability|sensitivitas|eksentrisitas) (.*)",
        "jangka_sorong": r"(sisi tajam|sisi datar|rahang internal|kedalaman|lain) (.*)",
        "bourje": r"(Diameter besar|Diameter|Kedalaman): (.*)",
        "neraca": r"(Nilai Skala|Ketidaktetapan|Perbandingan Lengan): (.*)",
        "bath": r"(Penunjukan|Koreksi|Homogenitas|Stabilitas|Variasi): (.*)",
    }.get(jenis)
    m = re.fullmatch(pola, label) if pola else None
    if not m:
        return "", label
    if jenis == "termometer":
        return f"{(m[1] or 'koreksi ').strip().capitalize()} sensor {m[2]}", m[3]
    nama, titik = m[1] or "koreksi", m[2]
    if jenis == "timbangan":
        nama = {"TareSet": "Tare Setting"}.get(nama, nama[:1].upper() + nama[1:])
        titik = titik or "repeatability"
    elif jenis == "thermohygro":
        nama = f"Koreksi {nama}"
    elif jenis == "gelas_ukur":
        nama = f"Pengujian {nama}"
    elif jenis == "jangka_sorong":
        nama = "Pemeriksaan lain" if nama == "lain" else nama.capitalize()
    elif jenis == "bejana":
        nama = "Volume Sebenarnya" if nama == "Ketidakpastian" else nama
    else:
        nama = nama[:1].upper() + nama[1:]
    return nama, titik


def tabel_hasil(jenis, titik, nilai_status, kelas=None):
    """Satukan titik 25 (hasil) dan 26 (ketidakpastian) menjadi baris tabel."""
    baris = {}
    for tipe, label, a, b in titik:
        kelompok, nama = _pecah(jenis, label)
        if jenis == "timbangan" and tipe == "U":
            nama += " naik"  # satu ketidakpastian untuk pasangan naik/turun
        r = baris.setdefault((kelompok, nama), {
            "kelompok": kelompok, "titik": nama, "kelas_cp": "", "kelas_ks": "",
            "cp": "-", "ks": "-", "u_cp": "-", "u_ks": "-", "s": "", "s_u": "", "s_kelas": ""})
        awalan = "" if tipe == "N" else "u_"
        r[awalan + "cp"], r[awalan + "ks"] = angka_teks(a), str(b).replace("±", "").strip() if b else "-"
        r["s" if tipe == "N" else "s_u"] = nilai_status(a, b)
        if kelas and label in kelas:
            r["kelas_cp"], r["kelas_ks"] = kelas[label]
            if all(kelas[label]) and kelas[label][0] != kelas[label][1]:
                r["s_kelas"] = "BEDA"
    return _waktu(list(baris.values())) if jenis == "stopwatch" else list(baris.values())


def _waktu(baris):
    """Stopwatch: jam, menit, sekon adalah satu penunjukan, ditulis jam:menit:sekon."""
    waktu, lain = {}, []
    for r in baris:
        if r["kelompok"] in ("Jam", "Menit", "Sekon"):
            waktu.setdefault(r["titik"], []).append(r)
        else:
            lain.append(r)
    gabung = []
    for bagian in waktu.values():
        r = dict(bagian[0], kelompok="Penunjukan alat")
        for k in ("cp", "ks"):
            r[k] = "-" if all(x[k] == "-" for x in bagian) else ":".join(
                "0" + x[k] if len(x[k].partition(",")[0]) == 1 and x[k] != "-" else x[k] for x in bagian)
        r["s"] = next((v for v in ("BEDA", "CEK") if any(x["s"] == v for x in bagian)), "")
        gabung.append(r)
    return gabung + lain


def susunan(tabel, sisi):
    """Tabel untuk satu sisi ("cp"/"ks"): [(judul kelompok, kepala, [[(teks, status)]])]."""
    ada_kelas = any(r["kelas_cp"] or r["kelas_ks"] for r in tabel)
    kelompok = {}
    for r in tabel:
        if r[sisi] != "-" or r["u_" + sisi] != "-":
            kelompok.setdefault(r["kelompok"], []).append(r)
    hasil = []
    for nama, daftar in kelompok.items():
        if ada_kelas:
            kepala = ["Kelas", "Massa Nominal", "Massa Konvensional", "Ketidakpastian"]
        else:
            kepala = ["Titik pengujian", "Hasil pengujian", "Ketidakpastian"]
        isi = []
        for r in daftar:
            sel = [(r["titik"], ""), (r[sisi], r["s"]), (r["u_" + sisi], r["s_u"])]
            if ada_kelas:
                sel.insert(0, (r["kelas_" + sisi] or "-", r["s_kelas"]))
            isi.append(sel)
        hasil.append((nama, kepala, isi))
    return hasil


# ------------------------------------------------------------- stabilo teks
def _kata(teks):
    return [(m[0].casefold(), m.start(), m.end()) for m in re.finditer(r"\w+", teks)]


def _beda(teks, acuan):
    a, b = _kata(teks), _kata(acuan)
    cocok = SequenceMatcher(None, [x[0] for x in a], [x[0] for x in b], autojunk=False)
    return [(a[i][1], a[j - 1][2]) for op, i, j, _, _ in cocok.get_opcodes() if op in ("replace", "delete")]


def _disebut(baris):
    """Potongan yang sudah disebut di catatan (ejaan, nomor seri standar, metode, paraf)."""
    no, catatan = baris["no"], baris["catatan"]
    if no in (22, 23):
        sisi = {"ks": "tidak ada di cerapan: ", "cp": "tidak (?:ada|disebut) di sertifikat: "}
        return {k: [x.strip() for m in re.findall(p + r"([^;]+)", catatan) for x in m.split(",")]
                for k, p in sisi.items()}
    return {}


def _metode(baris, isi):
    catatan, ks = baris["catatan"], isi.get("ks", "")
    pola = []
    if "tanda kutip" in catatan:
        pola.append('["“”]')
    if "tanda baca berlebih" in catatan:
        pola.append(r"”\s*,(?=\s*(?:\d\.|$))|,\s*,|\.\.")
    pola += [rf"\b{re.escape(x)} {re.escape(x)}\b" for x in re.findall(r"kata ganda '([^']+)'", catatan)]
    pola += [re.escape(x) for x in re.findall(r"→ '([^']+)'", catatan)]
    hasil = {"ks": [(m.start(), m.end()) for x in pola for m in re.finditer(x, ks, re.I)]}
    for k, daftar in _disebut(baris).items():
        hasil.setdefault(k, []).extend((m.start(), m.end()) for x in daftar if x
                                       for m in re.finditer(re.escape(x), isi.get(k, ""), re.I))
    return {k: v for k, v in hasil.items() if v}


def _rentang(baris):
    isi = {k: str(baris[k]) for k in ("ko", "cp", "ks") if str(baris[k]) not in ("", "-")}
    penuh = {k: [(0, len(v))] for k, v in isi.items()}
    if baris["no"] in (33, 34) and "cp" in isi:
        kurang = [(m.start(), m.end()) for m in re.finditer(r"[^;\s][^;]*: tidak[^;]*", isi["cp"])]
        return {"cp": kurang} if kurang else penuh
    if baris["no"] == 32:  # nilainya memang daftar kata yang dipermasalahkan
        return penuh
    if baris["no"] == 23:  # susunan kalimat memang beda: tandai hanya yang disebut di catatan
        return _metode(baris, isi) or penuh
    if baris["no"] == 9 and "keterangan jenis" in baris["catatan"]:
        kata = {k: [(m.start(), m.end()) for m in re.finditer(r"(?i)\b(digital|analog|vernier|dial)\b", v)]
                for k, v in isi.items()}
        return kata if any(kata.values()) else penuh
    sebut = {k: [(m.start(), m.end()) for x in daftar if x for m in re.finditer(re.escape(x), isi.get(k, ""), re.I)]
             for k, daftar in _disebut(baris).items()}
    if any(sebut.values()):
        return sebut
    golongan = {}
    for k, v in isi.items():
        golongan.setdefault(tuple(x[0] for x in _kata(v)), []).append(k)
    if len(golongan) < 2:  # satu sumber saja, atau semua sama: nilainya sendiri yang dipermasalahkan
        return penuh
    urut = sorted(golongan.values(), key=len, reverse=True)
    if len(urut[0]) > len(urut[1]):  # mayoritas dianggap benar
        acuan = isi[urut[0][0]]
        hasil = {k: _beda(isi[k], acuan) for g in urut[1:] for k in g}
    else:
        hasil = {k: _beda(v, next(isi[j] for g in urut for j in g if k not in g)) for k, v in isi.items()}
    return hasil if any(hasil.values()) else penuh


def potong(teks, rentang):
    """[(potongan, disorot)] menurut daftar rentang (awal, akhir)."""
    hasil, akhir = [], 0
    for a, z in sorted(rentang):
        if a < akhir:
            continue
        if a > akhir:
            hasil.append((teks[akhir:a], False))
        hasil.append((teks[a:z], True))
        akhir = z
    if akhir < len(teks) or not hasil:
        hasil.append((teks[akhir:], False))
    return hasil


def siapkan(baris):
    """Salinan baris satu sub order dengan "sorot" dan "tabel" sesuai status saat ini."""
    hasil = [dict(b) for b in baris]
    status = {b["no"]: b["status"] for b in hasil}
    for b in hasil:
        if b["no"] in (25, 26, 43, 44):
            if b.get("tabel"):
                utama = 25 if b["no"] < 30 else 43  # tabel disimpan di baris hasil pengujian
                b["tabel"] = [dict(r, s=r["s"] if status.get(utama) in TEMUAN else "",
                                   s_kelas=r["s_kelas"] if status.get(utama) in TEMUAN else "",
                                   s_u=r["s_u"] if status.get(utama + 1) in TEMUAN else "") for r in b["tabel"]]
                b["sisi_cp"], b["sisi_ks"] = susunan(b["tabel"], "cp"), susunan(b["tabel"], "ks")
        elif b["status"] in TEMUAN:
            b["sorot"] = {k: potong(str(b[k]), r) for k, r in _rentang(dict(b, catatan=b.get("asli", b["catatan"]))).items() if r}
    return hasil
