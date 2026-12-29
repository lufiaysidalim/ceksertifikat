"""Templat cerapan: jangka sorong, bourje, neraca, anak timbangan bidur, calibration bath."""
import re

from .cerapan import _bersih, _cari, _dasar, _no, _panjang_umum
from .util import angka, konversi, rapi

N, U = "N", "U"


def _teks_alir(hal):
    """Teks menurut urutan asli PDF: tulisan yang bertumpuk tidak tercampur."""
    return "\n".join(h.extract_text(use_text_flow=True) or "" for h in hal)


def _sel(tabel):
    """Baris tabel sertifikat tanpa baris baru di dalam sel."""
    return [[rapi(c) for c in b] for b in tabel]


def _kg(gram):
    return f"{gram / 1000:g} kg" if gram >= 1000 else f"{gram:g} g"


# ------------------------------------------------------------- jangka sorong
BAGIAN = (("KEBENARAN MUKA UKUR RAHANG EKSTERNAL SISI TAJAM", "sisi tajam"),
          ("KEBENARAN MUKA UKUR RAHANG EKSTERNAL SISI DATAR", "sisi datar"),
          ("KEBENARAN MUKA UKUR RAHANG INTERNAL", "rahang internal"),
          ("KEBENARAN JARUM DEPTH", "kedalaman"), ("TIDAK DILAKUKAN", None))
LAIN = (("kesejajaran", r"(?m)^10mm \d+[.,]\d+mm (\d+[.,]\d+)mm", "Kesejajaran"),
        ("ujung pisau", r"(?m)^5mm \d+[.,]\d+mm (\d+[.,]\d+)mm", "Ujung Pisau"),
        ("bertingkat", r"(?m)^20mm 20[.,]00mm (\d+[.,]\d+)mm", "Bertingkat"))


def _petugas_bahan(cp, teks):
    telusur = re.search(r"Telusuran : (.*)(?:\n.*?(2\. PT[^\n]*))?", teks)
    if telusur:
        cp["telusur"] = rapi(" ".join(filter(None, telusur.groups())))


def baca_jangka_sorong(hal, tabel, teks):
    cp = _panjang_umum(teks, "Jangka Sorong (Caliper)")
    jenis = _cari(r"SUML/Jenis : Jangka Sorong \(Caliper\) / (\w+)", teks)
    if jenis:
        cp["model"] = f"{jenis} / {cp['model']}"
    cp["nominal"] = _cari(r"Kapasitas/Resolusi : (.*?) Suhu", teks)
    standar = _cari(r"Standar Utama : (.*)", teks)
    metode = re.findall(r"SNSU PK\.P-02:\d{4}|Instruksi Kerja Nomor IK\.04-\d\d", teks)
    cp.update(standar=standar, standar_id=re.findall(r"\d{7}", standar), metode=" ".join(metode))
    _petugas_bahan(cp, teks)
    hasil, u, bagian = {}, {}, None
    for baris in teks.splitlines():
        for judul, nama in BAGIAN:
            if judul in baris:
                bagian = nama
        if not bagian:
            continue
        for m in re.finditer(r"(\d+)mm (?:\d+[.,]\d+ ){4}\d+[.,]\d+mm \d+[.,]\d+mm \d+[.,]\d+mm "
                             r"(-?\d+[.,]\d+)mm", baris):
            hasil[(bagian, int(m[1]))] = _no(m[2])
        m = re.search(r"(?<![\d.,-])(0[.,]0[1-9]\d)mm$", baris)  # ketidakpastian: sel gabungan
        if m and not re.match(r"(5|10|20)mm \d", baris):
            u[bagian] = _no(m[1])
    lain = {k: _cari(p, teks) for k, p, _ in LAIN}
    cp.update(hasil=hasil, u=u, lain={k: _no(v) for k, v in lain.items() if v})
    return cp


def banding_jangka_sorong(cp, ks):
    if not cp["hasil"]:
        return []
    baris_ks, lain, kolom, sisa_u = {}, {}, [], {}
    for t in ks["tabel"]:
        t = _sel(t)
        for b in t:
            if b and b[0].startswith("Penunjukan"):
                kepala = " ".join(b)
                kolom = ["sisi tajam", "sisi datar"] + (["rahang internal"] if "Internal" in kepala else []) \
                    + (["kedalaman"] if "Kedalaman" in kepala else [])
            elif b and re.fullmatch(r"\d+", b[0]) and kolom:
                for i, nama in enumerate(kolom):
                    if 2 * i + 2 < len(b):
                        if b[2 * i + 2]:
                            sisa_u[nama] = b[2 * i + 2].replace(" ", "")
                        baris_ks[(nama, int(b[0]))] = (b[2 * i + 1], sisa_u.get(nama))
            elif len(b) >= 2 and b[0].startswith("Pengukuran "):
                for k, _, _ in LAIN:
                    if k in b[0].casefold():
                        lain[k] = b[1]
    titik = []
    for (bagian, n), v in cp["hasil"].items():
        k, uk = baris_ks.pop((bagian, n), (None, None))
        label = f"{bagian} {n} mm"
        titik += [(N, label, v, k), (U, label, cp["u"].get(bagian), uk)]
    titik += [(N, f"{b} {n} mm", None, k) for (b, n), (k, _) in baris_ks.items()]
    for k, _, nama in LAIN:
        if k in cp["lain"] or k in lain:
            titik.append((N, f"lain {nama}", cp["lain"].get(k), lain.get(k)))
    return titik


# ------------------------------------------------------------- bourje
def baca_bourje(hal, tabel, teks):
    cp = _panjang_umum(teks, "Bourje")
    standar = _cari(r"Standar Utama : (.*)", teks)
    ident = re.search(r"Jumlah Alat : (.*?) / (\S+) / (\d+) unit", teks)
    kapasitas = _cari(r"Kapasitas/Tebal Skala : (.*?) / Tebal", teks).replace("-", "-")
    nomor = _cari(r"Metode : .*?Nomor (\S+)", teks)
    kerja = _cari(r"(Instruksi Kerja Nomor IK\.04-\d\d)", teks)
    cp.update(standar=standar, standar_id=re.findall(r"\d{6,}", standar), metode=f"{nomor} {kerja}",
              telusur=_cari(r"Telusuran : (.*)", teks))
    if ident:
        cp.update(model=ident[1], seri=ident[2], nominal=f"{kapasitas} ({ident[3]} unit)")
    hasil, u, jenis = {}, None, "Takaran"
    for t in tabel:
        for b in t:
            baris = " ".join(rapi(c) for c in b if c)
            baris = re.sub(r"(\d) mm\b", r"\1mm", baris)
            if re.search(r"\b\d+L \d+mm \d+mm", baris):
                jenis = "Diameter"
            m = re.search(r"(?<!\w)(\d+(?:cL|dL|L)) (?=\d+mm)", baris)
            if not m:
                continue
            kolom = baris[m.end():].split("OK")[:-1]
            for i, isi in enumerate(kolom[:1 if jenis == "Diameter" else 2]):
                nilai = [_no(x) for x in re.findall(r"(\d+(?:[.,]\d+)?)(?:mm)?(?=\s|$)", isi)][1:]  # tanpa nominal
                panjang = [x for x in nilai if x >= 2]
                kecil = [x for x in nilai if x < 2]
                if not panjang:
                    continue
                if len(kecil) > 1:
                    u = kecil[-1]
                bagian = "Diameter besar" if jenis == "Diameter" else ("Kedalaman" if i else "Diameter")
                hasil[(bagian, m[1])] = panjang[-1]
    cp.update(hasil=hasil, u=u, jumlah_titik=len({k for _, k in hasil}),
              baris_ok=len(re.findall(r"\bOK\b", _teks_alir(hal))), unit=int(ident[3]) if ident else 0)
    return cp


def banding_bourje(cp, ks):
    if not cp["hasil"]:
        return []
    baris_ks = {}
    for t in ks["tabel"]:
        u, besar = {}, False
        for b in _sel(t):
            if b and b[0].startswith("Alat Ukur Diameter"):
                besar = True
            m = re.fullmatch(r"(\d+) ?(cL|dL|L)", b[0]) if b else None
            if not m:
                continue
            kapasitas = m[1] + m[2]
            for nama, i in ((("Diameter besar", 1),) if besar else (("Diameter", 1), ("Kedalaman", 5))):
                if i + 2 < len(b):
                    u[i] = b[i + 2] or u.get(i)
                    baris_ks[(nama, kapasitas)] = (b[i + 1], u.get(i))
    cp["jumlah_ks"] = len({k for _, k in baris_ks})
    titik = []
    for (bagian, kap), v in cp["hasil"].items():
        k, uk = baris_ks.pop((bagian, kap), (None, None))
        label = f"{bagian}: {kap}"
        titik += [(N, label, v, k), (U, label, cp["u"], uk)]
    titik += [(N, f"{b}: {kap}", None, k) for (b, kap), (k, _) in baris_ks.items()]
    return titik


# ------------------------------------------------------------- neraca
def baca_neraca(hal, tabel, teks):
    alir = _teks_alir(hal)
    nama = re.findall(r"NAMA DAN PARAF\n(.+)", alir)
    standar = _cari(r"(Kelas [EFM]\d \(NS: [\d, ]+\))", alir)
    kapasitas = angka(_cari(r"Kapasitas (\d+) g", teks))
    hasil = {("Nilai Skala", m[0]): (_no(m[1]), _no(m[2])) for m in re.findall(
        r"(?m)^\d (\d+) [\d.]+ ([\d.]+) ?± ?([\d.]+) [\d.]+ (?:PASS|FAIL)", teks)}
    tetap = re.search(r"(?m)^(\d{3,}) (\d+(?:\.\d+)?)$", teks)
    if tetap:
        hasil[("Ketidaktetapan", tetap[1])] = (_no(tetap[2]), None)
    lengan = _cari(r"(-?\d+\.\d+) x 10-6 <", teks)
    if lengan and kapasitas:
        u = _cari(r"± (\d+\.\d+) x 10-6", teks)
        hasil[("Perbandingan Lengan", f"{kapasitas:g}")] = (_no(lengan), _no(u) if u else None)
    return _dasar(
        teks, nama="Neraca", merek=_cari(r"Merk (.*)", teks), model=None, seri=_cari(r"No\. Seri (\S+)", teks),
        kelas=_cari(r"(?m)Kelas ([A-Z])$", teks), nominal=_kg(kapasitas) if kapasitas else "",
        tanggal=_cari(r"Tanggal Verifikasi (\d+ \w+ \d{4})", teks),
        lokasi=_cari(r"(?m)^Lokasi (?!No\. Seri)(.*?) No\. Seri", teks),
        suhu=_cari(r"Suhu Ruangan.*?\( ([\d.,]+ ?± ?[\d.,]+)", teks),
        lembap=_cari(r"Kelemba[bp]an.*?\( ([\d.,]+ ?± ?[\d.,]+)", teks),
        standar=standar, standar_id=re.findall(r"\d{5,}", standar), standar_kelas=_cari(r"Kelas ([EFM]\d)", standar),
        metode=_cari(r"Metode (Kep.*)", teks), telusur="",
        teknisi=nama[:1], penyelia=nama[1] if len(nama) > 1 else "", hasil=hasil)


def banding_neraca(cp, ks):
    if not cp["hasil"]:
        return []
    baris_ks, jenis = {}, ""
    for t in ks["tabel"]:
        for b in _sel(t):
            if len(b) == 6 and re.match(r"\d", b[2]):
                jenis = b[1] or jenis
                baris_ks[(jenis, b[2])] = (b[3], b[4])
    titik = []
    for (nama, muatan), (v, u) in cp["hasil"].items():
        k, uk = baris_ks.pop((nama, muatan), (None, None))
        if nama == "Perbandingan Lengan" and k:
            k = re.sub(r"^\d\s+(?=-?\d+[.,])", "", k)  # nomor lengan ikut di sel yang sama
        label = f"{nama}: {muatan} g"
        titik.append((N, label, v, k))
        if u is not None:
            titik.append((U, label, u, uk.lstrip("± ") if uk else None))
    titik += [(N, f"{a}: {m} g", None, k) for (a, m), (k, _) in baris_ks.items()]
    return titik


# ------------------------------------------------------------- anak timbangan bidur
def baca_bidur(hal, tabel, teks):
    hasil = [(int(s), _no(m)) for s, m in re.findall(
        r"(?<![\d.,])(\d{1,4}) \d{4,5}[.,]\d+ (\d{4,5}[.,]\d+) (?:PASS|FAIL)", teks)]
    standar = _cari(r"AT Standar (Kelas .*?\))", teks)
    massa = angka(_cari(r"Massa Nominal (\d+) g", teks))
    u = _cari(r"± (\d+[.,]\d+)", teks)
    ganda = sorted({s for s, _ in hasil if sum(x == s for x, _ in hasil) > 1})
    # "No. Seri 1-50": nomor dalam rentang yang tidak muncul di tabel
    rentang = re.search(r"No\. Seri (\d+)\s*-\s*(\d+)", teks)
    ada = {s for s, _ in hasil}
    hilang = [n for n in range(int(rentang[1]), int(rentang[2]) + 1) if n not in ada] \
        if rentang and ada else []
    teknisi = _cari(r"TEKNISI ?(.*?) PENYELIA", teks)
    penyelia = _cari(r"\d\d/\d\d/\d{4} (.*?) \d\d/\d\d/\d{4}", teks)
    if not (teknisi and penyelia):
        # nama terpotong tepi kolom: urutan teks asli PDF masih menyimpannya utuh, satu nama per baris
        asli = hal[0].extract_text(use_text_flow=True) or ""
        pola = r"(?m)^([A-Z][a-z]+(?: [A-Z][a-z]+)+, [A-Z]\.[\w.]*(?:, ?M\.\w+\.)?) *$"
        bawah = asli.partition("PENYELIA\n")[2]
        penyelia = penyelia or _cari(pola, bawah)
        teknisi = teknisi or next((x for x in re.findall(pola, asli) if x != penyelia), "")
    return _dasar(
        teks, nama="Anak Timbangan", merek=_cari(r"Merek (.*)", teks), model=None,
        seri=_cari(r"No\. Seri (\S+)", teks), kelas=_cari(r"Kelas/MPE (\w+) /", teks),
        nominal=_kg(massa) if massa else "", tanggal=_cari(r"Tanggal (\d\d/\d\d/\d{4})", teks),
        lokasi=_cari(r"Lokasi (Balai.*)", teks), suhu=_cari(r"Suhu Ruangan ([\d.,]+ - [\d.,]+)", teks),
        lembap=_cari(r"Kelemba[bp]an ([\d.,]+ - [\d.,]+)", teks), standar=standar,
        standar_id=re.findall(r"\d{5,}", standar), standar_kelas=_cari(r"Kelas ([EFM]\d)", standar),
        metode=_cari(r"Metode (Kep.*)", teks) + " " + _cari(r"(OIML.*)", teks),
        telusur=_cari(r"Ketelusuran (.*)", teks),
        teknisi=[teknisi], penyelia=penyelia,
        hasil=hasil, u=_no(u) if u else None, jumlah_titik=len(hasil), seri_ganda=ganda, seri_hilang=hilang)


def banding_bidur(cp, ks):
    if not cp["hasil"]:
        return []
    baris_ks = {}
    for t in ks["tabel"]:
        for b in _sel(t):
            for i in range(0, len(b) - 3, 4):  # No, No. Seri, Massa Konvensional, Ketidakpastian
                if re.fullmatch(r"\d+", b[i + 1]) and re.match(r"\d", b[i + 2]):
                    baris_ks.setdefault(int(b[i + 1]), []).append((b[i + 2], b[i + 3]))
    titik, ke = [], {}
    for seri, v in sorted(cp["hasil"], key=lambda x: x[0]):
        ke[seri] = ke.get(seri, 0) + 1
        daftar = baris_ks.get(seri) or []
        k, uk = daftar.pop(0) if daftar else (None, None)
        label = f"No. Seri {seri}" + (f" (ke-{ke[seri]})" if ke[seri] > 1 else "")
        titik += [(N, label, v, k), (U, label, cp["u"], uk.lstrip("± ") if uk else None)]
    titik += [(N, f"No. Seri {s} hanya di sertifikat", None, k) for s, d in baris_ks.items() for k, _ in d]
    return titik


# ------------------------------------------------------------- low / high temperature calibration bath
BARIS_BATH = (("Penunjukan", r"Penunjukan Thermobath \(°C\)", "Penunjukan alat"),
              ("Koreksi", r"Koreksi Thermobath", "Koreksi"),
              ("Homogenitas", r"Homogenitas di Suhu Setting \(°C\)", "Homogenitas"),
              ("Stabilitas", r"Stabilitas di Suhu Setting \(°C\)", "Stabilitas"),
              ("Variasi", r"Variasi Keseluruhan di Suhu Setting \(°C\)", "Variasi"))


def baca_bath(hal, tabel, teks):
    alir = _teks_alir(hal)
    tiga = r" (-?[\d.,]+) (-?[\d.,]+) (-?[\d.,]+)"
    def baris(pola):
        m = re.search(rf"(?m)^{pola}{tiga}", teks)
        return list(m.groups()[-3:]) if m else [None] * 3
    titik_set = [x for x in baris("Setting Suhu") if x]
    hasil = {nama: [_no(x) if x else None for x in baris(pola)] for nama, pola, _ in BARIS_BATH}
    u95 = baris(r"U95 \(.*?\(°C\)\)")
    rentang = re.search(r"(-?\d+) ?[–-] ?(\d+) (\d+[.,]\d+) ?\(°C\)", teks)
    seri = re.findall(r"NS\.(\d+)", alir)
    petugas = re.search(r"(?m)^(.+?) \d\d/\d\d/\d{4} (.+?) \d\d/\d\d/\d{4}$", teks)
    faktor = re.search(rf"(?m)^k \(faktor cakupan\){tiga}", teks)
    kunci_seri = list(dict.fromkeys(seri))
    # judul form tertulis "LOW" juga untuk bath suhu tinggi: ditentukan dari batas atas rentang
    tinggi = rentang and int(rentang[2]) >= 200
    nama = f"{'High' if tinggi else 'Low'} Temperature Calibration Bath"
    return _dasar(
        teks, nama=nama, merek=_cari(r"Merek / Buatan (.*?) Tanggal", teks),
        model=_cari(r"Model / Tipe (.*?) Berlaku", teks), seri=_cari(r"No\. Seri / Identitas (\S+)", teks),
        nominal=f"{rentang[1]} oC - {rentang[2]} oC / {rentang[3].replace('.', ',')} oC" if rentang else "",
        tanggal=_cari(r"Tanggal Verifikasi (\d+ \w+ \d{4})", teks), lokasi=_cari(r"Lokasi (Lab.*?(?:Regional II|Yogyakarta))", teks),
        suhu=_cari(r"Suhu ruangan.*?([\d.,]+ ?± ?[\d.,]+)", teks),
        lembap=_cari(r"Kelemba[bp]an.*?([\d.,]+ ?± ?[\d.,]+)", teks),
        standar="PRT Fluke 1524, " + ", ".join(f"NS.{s}" for s in kunci_seri), standar_id=kunci_seri,
        metode=_cari(r"(ASTM E ?2488)", alir),
        telusur=_cari(r"(Balai Pengelolaan Standar Ukuran Metrologi Legal Direktorat Metrologi)", alir),
        teknisi=[rapi(petugas[1])] if petugas else [], penyelia=rapi(petugas[2]) if petugas else "",
        titik_set=titik_set, hasil=hasil, u=[_no(x) if x else None for x in u95],
        k={str(round(_no(x))) for x in faktor.groups()} if faktor else {"2"})


def banding_bath(cp, ks):
    if not cp["titik_set"]:
        return []
    baris_ks, setpoint = {}, []
    for t in ks["tabel"]:
        for b in _sel(t):
            if b and b[0].startswith("Set Point"):
                setpoint = b[1:]
            elif b:
                for nama, _, awalan in BARIS_BATH + (("Ketidakpastian", "", "Ketidakpastian"),):
                    if b[0].startswith(awalan):
                        baris_ks[nama] = b[1:]
    titik = []
    for i, set_cp in enumerate(cp["titik_set"]):
        j = next((j for j, s in enumerate(setpoint) if abs(angka(s) - _no(set_cp)) < .5), None)
        ambil = lambda nama: (baris_ks[nama][j] if j is not None and j < len(baris_ks.get(nama, [])) else None)
        suhu = f"{_no(set_cp):g} °C"
        for nama, _, _ in BARIS_BATH:
            titik.append((N, f"{nama}: {suhu}", cp["hasil"][nama][i], ambil(nama)))
        u = ambil("Ketidakpastian")
        titik.append((U, f"Koreksi: {suhu}", cp["u"][i], u.lstrip("± ") if u else None))
    return titik


TAMBAHAN = {
    "jangka_sorong": ((r"SUML/Jenis : Jangka Sorong",), baca_jangka_sorong, banding_jangka_sorong, "mm"),
    "bourje": ((r"SUML/Jenis : Bourje",), baca_bourje, banding_bourje, "mm"),
    "bidur": (("ANAK TIMBANGAN", r"(?m)^BIDUR"), baca_bidur, banding_bidur, "g"),
    "neraca": (("NERACA", "KETIDAKTETAPAN", "PERBANDINGAN LENGAN"), baca_neraca, banding_neraca, "g"),
    "bath": ((r"CALIBRATION BATH|TERMOBATH", "Setting Suhu"), baca_bath, banding_bath, "°C"),
}
