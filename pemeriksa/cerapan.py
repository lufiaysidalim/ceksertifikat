"""Templat cerapan per jenis alat.

Setiap jenis punya dua fungsi:
  baca(pdf)          -> data cerapan
  banding(cp, ks)    -> daftar titik (jenis "N"=nilai / "U"=ketidakpastian, label, angka cerapan, teks sertifikat)
Untuk menambah jenis alat: tulis dua fungsi itu, lalu daftarkan di JENIS.
"""
import re

from .util import angka, rapi, konversi, satuan_dari, SUB


def _putih(warna):
    if not isinstance(warna, (tuple, list)) or not warna:
        return False
    return all(x <= .01 for x in warna) if len(warna) == 4 else all(x >= .99 for x in warna)


def _bersih(hal):
    """Buang huruf putih (tersembunyi) dan huruf yang diputar (label vertikal)."""
    return hal.filter(lambda o: o.get("object_type") != "char"
                      or (o["upright"] and not _putih(o["non_stroking_color"])))


def _cari(pola, teks, flags=0, ke=1):
    m = re.search(pola, teks, flags)
    return rapi(m[ke]) if m else ""


def _no(s):
    """Angka dari teks cerapan (koma atau titik desimal)."""
    return angka(str(s))


def _potongan(hal):
    """Potongan tulisan menurut urutan asli PDF. Isian yang meluber ke sel tetangga tetap utuh,
    tidak tercampur huruf sel itu. Hasil: [(halaman, atas, x0, x1, teks)]."""
    hasil = []
    for n, h in enumerate(hal):
        buf, lalu = "", None
        for c in h.chars + [None]:
            sambung = c and lalu and abs(c["top"] - lalu["top"]) < 1.5 and -1.5 < c["x0"] - lalu["x1"] < 2.5
            if not sambung:
                if buf.strip():
                    hasil.append((n, awal["top"], awal["x0"], lalu["x1"], rapi(buf)))
                buf, awal = "", c
            if c:
                buf, lalu = buf + c["text"], c
    return hasil


LABEL = re.compile(r"(?i)^(AT Standar|Standar|Metode|Referensi|Merek|No\. Seri|Lokasi|Ketelusuran|Waktu|Tanggal|"
                   r"Massa|Kelas|Bahan|Thermohygro)\b")


def _isian(potongan, label):
    """Isi di kanan label pada baris yang sama; None bila label tidak ditemukan, "" bila kosong."""
    for n, atas, x0, x1, t in potongan:
        m = re.match(label, t)
        if not m:
            continue
        sisa = t[m.end():].strip(" :")
        if sisa:
            return sisa
        kanan = sorted((p for p in potongan if p[0] == n and abs(p[1] - atas) < 4 and x0 + 5 < p[2] < x1 + 130),
                       key=lambda p: p[2])
        if kanan and not LABEL.match(kanan[0][4]):
            return kanan[0][4]
        # isian panjang yang rata tengah: mulai di kiri label dan menimpanya
        timpa = [p[4] for p in potongan if p[0] == n and abs(p[1] - atas) < 4 and p[2] <= x0 + 5 < x1 < p[3]
                 and p[4] != t and not LABEL.match(p[4]) and not re.search(r"\d{4}$", p[4])]
        return timpa[0] if timpa else ""
    return None


NAMA_BERGELAR = re.compile(r"(?:[A-Z][\w'.]*)(?: [A-Z][\w'.]*)*, ?(?:[SA]\.\w[\w.]*)(?:, ?M\.\w[\w.]*)?")


def _petugas(potongan):
    """(teknisi, penyelia) dari blok tanda tangan: nama bergelar di kiri/kanan kata "PENYELIA"."""
    teknisi, penyelia = [], []
    for n in sorted({p[0] for p in potongan}):
        hal = [p for p in potongan if p[0] == n]
        batas = next((p for p in hal if p[4].startswith("PENYELIA")), None)
        if not batas:
            continue
        for p in sorted(hal, key=lambda p: (p[1], p[2])):
            if p[1] > batas[1] - 40:
                for nama in NAMA_BERGELAR.findall(p[4]):
                    daftar = teknisi if p[2] < batas[2] - 5 else penyelia
                    if nama not in daftar:
                        daftar.append(nama)
    return teknisi, penyelia


def _dasar(teks, **isi):
    data = {"kelas": "", "bahan": "", "koef": "", "model": "-", "seri": "-", "standar": "",
            "standar_id": [], "metode": "", "telusur": "", "teknisi": [], "penyelia": "",
            "tanggal": "", "lokasi": "", "suhu": "", "lembap": "", "k": {"2"}, "nominal": "",
            "jumlah_titik": None, "teks": teks}
    data.update(isi)
    return data


# ------------------------------------------------------------- anak timbangan
def baca_anak_timbangan(hal, tabel, teks):
    sel = {}
    butir, hasil, petugas = {}, [], {"TEKNISI": [], "PENYELIA": []}
    for t in tabel:
        for baris in t:
            isi = [rapi(c) for c in baris if c not in (None, "")]
            for a, b in zip(isi, isi[1:]):
                sel.setdefault(a.casefold(), b)
            for c in isi:
                if re.match(r"[1-9]\. ", c) and (c[0] not in butir or len(c) < len(butir[c[0]])):
                    butir[c[0]] = c
            if "TEKNISI" in isi:
                peran = None
                for c in isi:
                    if c.upper() in ("NAMA DAN PARAF", "TANGGAL"):
                        continue
                    if c in petugas:
                        peran = c
                    elif peran and not re.search(r"\d", c):
                        petugas[peran].append(c)
            # baris perhitungan: nominal, ..., MCt, BKD, Kelas, status, ..., k, U95, status
            kls = next((i for i, c in enumerate(isi) if re.fullmatch(r"[EFM]\d", c)), None)
            if kls and len(isi) > 8 and isi[-1] in ("PASS", "FAIL") and isi[kls + 1] in ("PASS", "FAIL"):
                n = isi[0]
                # MCt, BKD, Kelas; form lama tanpa BKD: ..., status (NEG), MCt, Kelas
                mct = isi[kls - 2] if _no(isi[kls - 2]) is not None else isi[kls - 1]
                hasil.append({"nominal": _no(n), "bintang": "*" in n, "nilai": _no(mct),
                              "kode": _cari(r"\d ?\*? ?([A-Z])$", n),
                              "u": _no(isi[-2]) / 1000, "k": isi[-3], "kelas": isi[kls]})
    if not petugas["TEKNISI"]:  # sebagian form: nama ada di baris di bawah judul kolom
        m = re.search(r"TEKNISI PENYELIA\s*\n(.+?) \d{2} \w+ \d{4} (.+?) \d{2} \w+ \d{4}", teks)
        if m:
            petugas = {"TEKNISI": [rapi(m[1])], "PENYELIA": [rapi(m[2])]}
    standar = re.findall(r"([EF]\d|M\d)\s*\(NS:\s*([\w.\-, ]*\d)\)", teks)
    std = f"{standar[-1][0]} (NS: {standar[-1][1]})" if standar else ""
    g = lambda label: sel.get(label.casefold(), "")
    # isian kosong: sel di kanannya adalah judul kolom lain, bukan isinya
    isian = lambda label: "-" if g(label).casefold() in ("standar", "metode", "referensi") else g(label)
    metode = " ".join(butir[i] for i in sorted(butir)) or " ".join(dict.fromkeys(re.findall(
        r"Keputusan Dirjen PKTN No\. \d+ Tahun \d{4}|OIML R ?111-1 \(\d{4}\)", teks)))
    return _dasar(
        teks, nama="Anak Timbangan", kelas=g("Kelas"), merek=isian("Merek"), seri=isian("No. Seri"),
        nominal=g("Massa Nominal"), bahan=g("Bahan"), tanggal=g("Tanggal Verifikasi"),
        lokasi=g("Lokasi") or _cari(r"Lokasi (Lab.*?Regional I+)\b", teks)
        or _cari(r"Lokasi (.+?) Merek\b", teks),
        suhu=_cari(r"Suhu Ruangan.*?\( ?([\d.,]+ ?± ?[\d.,]+) ?\)", teks),
        lembap=_cari(r"Kelemba[pb]an.*?\( ?([\d.,]+ ?± ?[\d.,]+) ?\)", teks),
        standar=std, standar_id=[x.strip() for x in standar[-1][1].split(",") if x.strip()] if standar else [],
        standar_kelas=standar[-1][0] if standar else "",
        metode=metode, telusur=_cari(r"Ketelusuran (.*)", teks),
        teknisi=petugas["TEKNISI"], penyelia=" / ".join(petugas["PENYELIA"]),
        hasil=hasil, k={r["k"] for r in hasil}, jumlah_titik=len(hasil))


def _satukan_kolom(t):
    """Judul kolom gabungan: isinya bisa bergeser ke sel kosong di sebelah judul."""
    if None not in t[0]:
        return t
    awal = [i for i, c in enumerate(t[0]) if c is not None]
    return [[t[0][i] for i in awal]] + [
        [" ".join(c for c in baris[i:j] if c) for i, j in zip(awal, awal[1:] + [len(baris)])] for baris in t[1:]]


def banding_anak_timbangan(cp, ks):
    baris_ks = {}  # (nominal, bintang) -> semua keping dengan nominal itu
    for t in ks["tabel"]:
        t = _satukan_kolom(t)
        judul = [rapi(c) for c in t[0]]
        kolom = [(i, satuan_dari(c, "g")) for i, c in enumerate(judul) if "Nominal" in c]
        sebelum = lambda nama, i: max((j for j, x in enumerate(judul[:i]) if x == nama), default=None)
        for baris in t[1:]:
            isi = [rapi(c) for c in baris]
            for i, satuan in kolom:
                b = isi[i:i + 3]  # nominal, massa konvensional, ketidakpastian
                if len(b) == 3 and re.match(r"\d", b[0]):
                    j, k = sebelum("Kelas", i), sebelum("Kode", i)
                    baris_ks.setdefault((round(konversi(angka(b[0]), satuan, "g"), 9), "*" in b[0]), []).append(
                        {"nilai": b[1], "u": b[2], "satuan": satuan,
                         "kelas": isi[j].replace(" ", "") if j is not None else "",
                         "kode": isi[k] if k is not None else ""})

    # pasangkan: kode yang sama dulu, sisanya yang angkanya paling dekat
    pasangan, kunci_dari = {}, lambda r: (round(r["nominal"], 9), r["bintang"])
    for i, r in enumerate(cp["hasil"]):
        sisa = baris_ks.get(kunci_dari(r), [])
        x = next((x for x in sisa if r.get("kode") and x["kode"] == r["kode"]), None)
        if x:
            sisa.remove(x)
            pasangan[i] = x

    def jarak(x, r):
        z = angka(x["nilai"])
        return abs(konversi(z, x["satuan"], "g") - r["nilai"]) if z is not None and r["nilai"] is not None else 9e9
    for i, r in enumerate(cp["hasil"]):
        sisa = baris_ks.get(kunci_dari(r), [])
        if i not in pasangan and sisa:
            pasangan[i] = sisa.pop(sisa.index(min(sisa, key=lambda x: jarak(x, r))))

    titik, kelas = [], {}
    banyak = [kunci_dari(r) for r in cp["hasil"]]

    def nama(n, bintang, satuan, kode):
        ganda = f" ({kode})" if kode and banyak.count((round(n, 9), bintang)) > 1 else ""
        return f"{konversi(n, 'g', satuan):g}{'*' if bintang else ''} {satuan}{ganda}"
    kosong = {"nilai": None, "u": None, "satuan": "g", "kelas": "", "kode": ""}
    for i, r in enumerate(cp["hasil"]):
        x = pasangan.get(i, kosong)
        label = nama(r["nominal"], r["bintang"], x["satuan"], r.get("kode") or x["kode"])
        kelas[label] = (r.get("kelas", ""), x["kelas"])
        titik.append(("N", label, konversi(r["nilai"], "g", x["satuan"]), x["nilai"]))
        titik.append(("U", label, konversi(r["u"], "g", x["satuan"]), x["u"]))
    for (n, b), sisa in baris_ks.items():
        for x in sisa:
            label = nama(n, b, x["satuan"], x["kode"])
            kelas[label] = ("", x["kelas"])
            titik.append(("N", label, None, x["nilai"]))
    cp["kelas_titik"] = kelas
    return titik


# ------------------------------------------------------------- stopwatch
def baca_stopwatch(hal, tabel, teks):
    sel, hasil, mentah, rentang = {}, [], {}, None
    for t in tabel:
        for baris in t:
            isi = [rapi(c) for c in baris if c not in (None, "")]
            for a, b in zip(isi, isi[1:]):
                sel.setdefault(a.casefold(), b)
            if len(isi) == 5 and isi[0].isdigit() and ":" in isi[1]:
                std, uut = ([x.strip() for x in s.split(":")] for s in isi[1:3])
                hasil.append({"rentang": isi[0], "uut": uut, "koreksi": isi[3], "u": isi[4]})
            elif len(isi) in (8, 9) and all(re.fullmatch(r"-?[\d.]+", x) for x in isi):
                if len(isi) == 9:
                    rentang, isi = isi[0], isi[1:]
                mentah.setdefault(rentang, []).append((float(isi[2]), float(isi[5]), float(isi[6])))
    g = lambda label: sel.get(label.casefold(), "")
    std = [g("Merek / Buatan"), _cari(r"(?s)SPESIFIKASI STANDAR.*?Model / Tipe (\S+)", teks),
           _cari(r"(?s)SPESIFIKASI STANDAR.*?Nomer Seri (\S+)", teks)]
    return _dasar(
        teks, nama="Stopwatch", merek=g("Merek"), model=g("Model / Tipe"), seri=g("Nomer Seri"),
        nominal=g("Kap / Resolusi"), tanggal=_cari(r"Tanggal (\d{2} \w+ \d{4})", teks),
        lokasi=_cari(r"Lokasi (Lab.*)", teks),
        suhu=_cari(r"\(\s*([\d.,]+ ?± ?[\d.,]+)\s*\) °C", teks), lembap=_cari(r"\(\s*([\d.,]+ ?± ?[\d.,]+)\s*\) %", teks),
        standar="Merek {}, Tipe {}, Nomor Seri {}".format(*std), standar_id=std,
        metode=_cari(r"(?s)Dokumen Acuan(.*?)Prosedur", teks), telusur=_cari(r"Ketertelusuran (.*)", teks),
        teknisi=[_cari(r"Teknisi (.*?) \d{2} \w+ \d{4}", teks)],
        penyelia=_cari(r"Penyelia (.*?) \d{2} \w+ \d{4}", teks),
        hasil=hasil, mentah=mentah, jumlah_titik=None)


def banding_stopwatch(cp, ks):
    baris_ks = [[rapi(c) for c in b if c not in (None, "")] for t in ks["tabel"] for b in t]
    baris_ks = {b[0]: b for b in baris_ks if len(b) == 6 and b[0].isdigit()}
    titik = []
    for r in cp["hasil"]:
        label = f"{r['rentang']} s"
        b = baris_ks.get(r["rentang"], [None] * 6)
        for nama, x, y in zip(("jam", "menit", "sekon"), r["uut"], b[1:4]):
            titik.append(("N", f"{nama} {label}", _no(x), y))
        titik.append(("N", f"koreksi {label}", _no(r["koreksi"]), b[4]))
        titik.append(("U", label, _no(r["u"]), b[5]))
        data = cp["mentah"].get(r["rentang"])
        if data:  # hitung ulang: standar - alat + koreksi standar
            hitung = sum(s - u + k for s, u, k in data) / len(data)
            if abs(hitung - _no(r["koreksi"])) > .00101:
                titik.append(("N", f"hitung ulang koreksi {label}", hitung, r["koreksi"]))
    return titik


# ------------------------------------------------------------- termometer digital
def baca_termometer_gelas(hal, tabel, teks):
    """Tabel koreksi masih diperiksa manual."""
    tek = re.search(r"Tgl\. Penyeliaan\s*\n(.+?) \d{2} \w+ \d{4} (.+?)(?: \d{2} \w+ \d{4})?\s*(?:\n|$)", teks)
    return _dasar(
        teks, nama="Termometer Gelas", merek=_cari(r"Merek / buatan (.*?) / ", teks),
        model=re.sub(r"( ?/ ?-)+$", "", _cari(r"Model / tipe (.*?) Berlaku", teks)) or _cari(r"Model / tipe (.*?) / ", teks),
        seri=_cari(r"No\. Seri / Identitas (.+?) Lokasi", teks),
        nominal=_cari(r"daya baca (-?\d+ - \d+ °C [\d.,]+ °C)", teks),
        tanggal=_cari(r"Tanggal Kalibrasi (\d+ \w+ \d{4})", teks), lokasi=_cari(r"Lokasi (Lab.*?) Standar", teks),
        suhu=_cari(r"Suhu ruangan.*?([\d.,]+ ?± ?[\d.,]+)", teks), lembap=_cari(r"Kelemba[bp]an.*?([\d.,]+ ?± ?[\d.,]+)", teks),
        standar="; ".join(filter(None, (_cari(r"Standar (PRT.*?Sensor \w+)", teks), _cari(r"(Sensor: Fluke.*?NS\.\d+)", teks)))),
        standar_id=re.findall(r"NS\.(\d+)", teks)[:2],
        metode=" ".join(filter(None, (_cari(r"Metode (OIML.*?)(?: Thermobath|\n)", teks),
                                      _cari(r"(OIML R ?133.*?edisi \d{4})", teks)))),
        telusur=_cari(r"Telusuran (.*)", teks),
        teknisi=[rapi(tek[1])] if tek else [], penyelia=rapi(tek[2]) if tek else "", hasil=[])


def banding_termometer_gelas(cp, ks):
    return []


def baca_termometer(hal, tabel, teks):
    sensor = []
    for h in hal:
        t = h.extract_text().partition("RESUME")[2]
        baris = [re.findall(r"-?\d+,\d+", _cari(p, t)) for p in (
            r"Penunjukan Alat \(°C\) (.*)", r"Koreksi \(°C\) (.*)", r"Ketidakpastian \(°C\) (.*)")]
        n = len(baris[0])
        sensor.append([tuple(x) for x in zip(*(b[:n] for b in baris))])
    seri = re.findall(r"NS\.(\d+)", teks)
    tek = re.search(r"Tgl\. Penyeliaan\s*\n(.+?) (?:\d{2} \w+ \d{4}|\d{2}-\d{2}-\d{4}) (.+?) (?:\d{2} \w+ \d{4}|\d{2}-\d{2}-\d{4})", teks)
    tek = tek or re.search(r"(?m)^(.+?) \d{2} \w+ \d{4} (.+?) #+", teks)  # tanggal penyelia tertulis ####
    tek = tek or re.search(r"(?m)^([A-Z][^\n\d]*?) \d{1,2} [A-Z]\w+ \d{4} ([A-Z][^\n\d]*?) \d{1,2} [A-Z]\w+ \d{4}$", teks)
    nama = [tek[1], tek[2]] if tek else []
    if not tek:  # keterangan panjang memisahkan teknisi dan penyelia ke baris masing-masing
        nama = [m for m, _ in re.findall(r"(?m)^([A-Z][^\n\d]*?, ?[A-Z][.,][^\n\d]*?) (\d{1,2} [A-Z]\w+ \d{4})$", teks)][:2]
    return _dasar(
        teks, nama="Termometer Digital", merek=_cari(r"Merek / buatan (.*?) / ", teks),
        model=_cari(r"Model / tipe (.*?) / ", teks), seri=_cari(r"No\. Seri / Identitas (.+?) Lokasi", teks),
        nominal=" / ".join(filter(None, (_cari(r"daya baca (.*?°C) ", teks), _cari(r"daya baca .*?°C (\S+ °C)", teks)))),
        tanggal=_cari(r"Tanggal Verifikasi (\d+ \w+ \d{4})", teks), lokasi=_cari(r"Lokasi (Lab.*?) Standar", teks),
        suhu=_cari(r"Suhu ruangan.*?([\d.,]+ ?± ?[\d.,]+)", teks), lembap=_cari(r"Kelemba[bp]an.*?([\d.,]+ ?± ?[\d.,]+)", teks),
        standar=_cari(r"Standar (PRT.*?Sensor \w+)", teks) + "; " + _cari(r"(Sensor: Fluke.*?NS\.\d+)", teks),
        standar_id=seri[:2], metode=_cari(r"Metode (OIML.*)", teks), telusur=_cari(r"Telusuran (.*)", teks),
        teknisi=[rapi(nama[0])] if nama else [], penyelia=rapi(nama[1]) if len(nama) > 1 else "", hasil=sensor)


def banding_termometer(cp, ks):
    sensor_ks = [[[rapi(c) for c in b] for b in t if len(b) == 3 and re.match(r"-?\d", rapi(b[0]))]
                 for t in ks["tabel"]]
    baris_ks = [b for t in sensor_ks for b in t]
    titik, i = [], 0
    for s, sensor in enumerate(cp["hasil"], 1):
        for p, koreksi, u in sensor:
            b = baris_ks[i] if i < len(baris_ks) else [None] * 3
            i += 1
            label = f"T{s} {p} °C"
            titik += [("N", f"penunjukan {label}", _no(p), b[0]), ("N", f"koreksi {label}", _no(koreksi), b[1]),
                      ("U", label, _no(u), b[2])]
    titik += [("N", "baris lebih di sertifikat", None, b[0]) for b in baris_ks[i:]]
    return titik


# ------------------------------------------------------------- thermohygrometer
def baca_thermohygro(hal, tabel, teks):
    # baris tengah tiap titik memuat hasil: ... Ch_s tS tA Ch | ... Ct_s tS tA Ct
    tengah = re.findall(r"(?m)^(?:[\d.,]+ ){4}-?[\d.,]+ [\d.,]+ ([\d.,]+) (-?[\d.,]+) "
                        r"(?:[\d.,]+ ){4}-?[\d.,]+ [\d.,]+ ([\d.,]+) (-?[\d.,]+)$", teks)
    bagian = teks.partition("KETIDAKPASTIAN HYGROMETER")[2]
    rh, _, suhu = bagian.partition("KETIDAKPASTIAN SUHU")
    u = [dict(re.findall(r"(?m)^(\d+)(?:[.,]\d+)? \d[.,]\d{3} .* (\d+[.,]\d+)$", t)) for t in (suhu, rh)]
    utuh = lambda v: re.split(r"[.,]", v)[0]
    hasil = [[(t, kt, u[0].get(utuh(t))) for _, _, t, kt in tengah],
             [(h, kh, u[1].get(utuh(h))) for h, kh, _, _ in tengah]]
    petugas = re.search(r"(?m)^(.+?) \d{1,2} \w+ \d{4} (.+?)(?: \d{1,2} \w+ \d{4})?$",
                        teks.partition("Tgl. Penyeliaan")[2])
    dayabaca = [_cari(rf"(?m){awal} : (\S+ / \S+)", teks) for awal in ("daya baca T", "^H")]
    standar = " ".join((_cari(r"Standar (Digital .*)", teks), _cari(r"(Rotronic .*)", teks)))
    return _dasar(
        teks, nama="Thermohygrometer", merek=_cari(r"Merek / buatan (.*?) Tanggal", teks),
        model=_cari(r"Model / tipe (.*?) Berlaku", teks), seri=_cari(r"No\. Seri (\S+) Lokasi", teks),
        nominal=f"{dayabaca[0]} °C {dayabaca[1]} %RH", tanggal=_cari(r"Tanggal Verifikasi (\d+ \w+ \d{4})", teks),
        lokasi=_cari(r"Lokasi (.*?) Standar", teks), suhu=_cari(r"([\d.,]+ ?± ?[\d.,]+) °C", teks),
        lembap=_cari(r"([\d.,]+ ?± ?[\d.,]+) %", teks), standar=standar, standar_tanpa_seri=True,
        metode=" ".join((_cari(r"Metode (NPL.*)", teks), _cari(r"(of Humidity\S*)", teks))),
        telusur=_cari(r"Telusuran (.*)", teks), teknisi=[rapi(petugas[1])] if petugas else [],
        penyelia=rapi(petugas[2]) if petugas else "", hasil=hasil)


def banding_thermohygro(cp, ks):
    if not all(cp["hasil"]):
        return []
    baris = [[rapi(c) for c in b] for t in ks["tabel"] for b in t]
    baris = [b for b in baris if len(b) == 6 and re.match(r"-?\d", b[0])]
    titik = []
    for kolom, (besaran, satuan) in enumerate((("suhu", "°C"), ("kelembapan", "%"))):
        sisa = {_no(b[kolom * 3]): b[kolom * 3 + 1:kolom * 3 + 3] for b in baris}
        for p, koreksi, u in cp["hasil"][kolom]:
            k, uk = sisa.pop(_no(p), (None, None))
            label = f"{besaran} {p} {satuan}"
            titik += [("N", f"koreksi {label}", _no(koreksi), k),
                      ("U", label, _no(u) if u else None, uk.lstrip("± ") if uk else None)]
        titik += [("N", f"{besaran} {n:g} {satuan} hanya di sertifikat", None, k) for n, (k, _) in sisa.items()]
    return titik


# ------------------------------------------------------------- gelas ukur / labu ukur
def baca_gelas_ukur(hal, tabel, teks):
    atas, _, bawah = teks.partition("Perhitungan Ketidakpastian")
    hasil = {}
    for bagian, t in zip(("basah", "kering"), atas.split("\nKERING")):
        rata = re.findall(r"(?m)^(\d+) [\d.,]+ [\d.,]+ .* \d+[.,]\d{6} (\d+[.,]\d+)$", t)
        hasil[bagian] = [[n, v, None] for n, v in rata]
    for bagian, t in zip(("basah", "kering"), bawah.split("\nKERING")):
        # U95 di baris "Ci": "Uc 0,15 1,4 MEMENUHI" (tulisan "TIDAK MEMENUHI" bisa bertumpuk)
        u95 = re.findall(r"(?m)^\d+ Ci .*Uc [\d.,]+ (\d+[.,]\d+) (?=ME|TIDAK)", t)
        if len(u95) != len(hasil.get(bagian, [])):
            u95 = re.findall(r"(\d+[.,]\d+) MEMENUHI", t)
        for baris, u in zip(hasil.get(bagian, []), u95):
            baris[2] = u
    seri = re.findall(r"No\. Seri (\S+)", _cari(r"(?s)Data Standar yang Digunakan(.*?)Metod[ea]", teks))
    return _dasar(
        teks, nama="Labu Ukur" if re.search(r"(?m)^Labu Ukur\b", teks) else "Gelas Ukur", merek=_cari(r"Merek (.*?) No\. Seri", teks),
        model=_cari(r"Model / Tipe (.*?) Vol\. Nominal", teks), seri=_cari(r"No\. Seri (\S+) Bahan", teks),
        bahan=_cari(r"Bahan (.*)", teks), koef=_cari(r"Koef\. Muai (\d[\d.,]*(?:E-?\d+)?)", teks),
        kelas=_cari(r"Kelas (\w+) Daya baca", teks), nominal=_cari(r"Vol\. Nominal (\d+ mL)", teks),
        tanggal=_cari(r"Tanggal (\d+ \w+ \d{4}) Suhu", teks), lokasi=_cari(r"Lokasi (.*?) Kelemba[bp]an", teks),
        suhu=_cari(r"Suhu \(\s*([\d.,]+ ?± ?[\d.,]+)", teks), lembap=_cari(r"Kelemba[bp]an \(\s*([\d.,]+ ?± ?[\d.,]+)", teks),
        standar=f"Timbangan No. Seri {seri[0]}; Termometer No. Seri {seri[1]}" if len(seri) > 1 else "",
        standar_id=seri[:2], metode=_cari(r"(?s)\nMetod[ea]\n(.*?)\nTelusuran", teks),
        telusur=_cari(r"\nTelusuran\n(.*)", teks),
        teknisi=[_cari(r"Teknisi (.*?) \d{2} \w+ \d{4}", teks)],
        penyelia=_cari(r"Penyelia (.+?)(?: \d{2} \w+ \d{4})?(?:\n|$)", teks), hasil=hasil)


def banding_gelas_ukur(cp, ks):
    baris_ks, bagian, satuan = {}, "basah", ["ml", "ml", "ml"]
    for t in ks["tabel"]:
        for b in t:
            isi = [rapi(c) for c in b if c not in (None, "")]
            if isi and isi[0].startswith("Pengujian "):
                bagian = isi[0].split()[1].casefold()
            elif len(isi) in (4, 5) and isi[0].startswith("Volume"):
                satuan = [satuan_dari(x, "ml") for x in isi[:3]]
            elif len(isi) in (4, 5) and re.match(r"\d", isi[0]):
                nominal = round(konversi(angka(isi[0]), satuan[0], "ml"), 6)
                baris_ks[(bagian, nominal)] = (isi[1], isi[2], satuan[1], satuan[2])
    # tabel cerapan/sertifikat tidak terbaca atau tidak berpasangan: cek manual, jangan menebak
    if not any((bag, float(n)) in baris_ks for bag, daftar in cp["hasil"].items() for n, _, _ in daftar):
        return []
    titik = []
    for bag, daftar in cp["hasil"].items():
        for n, v, u in daftar:
            nilai, uk, sn, su = baris_ks.pop((bag, float(n)), (None, None, "ml", "ml"))
            titik += [("N", f"{bag} {n} mL", konversi(_no(v), "ml", sn), nilai),
                      ("U", f"{bag} {n} mL", konversi(_no(u), "ml", su) if u else None, uk)]
    titik += [("N", f"{k[0]} {k[1]:g} mL", None, v[0]) for k, v in baris_ks.items()]
    return titik


# ------------------------------------------------------------- mass comparator
def baca_mass_comparator(hal, tabel, teks):
    ulang, eks = {}, {}
    for h in hal:
        t = h.extract_text()
        muatan = re.findall(r"(?m)^L \(g\) ([\d.* ]+)$", t)
        sd = re.findall(r"Standar Deviasi \S+ (.*)", t)
        peka = re.findall(r"Sensitivitas Resiprokal (.*)", t)
        for m, s, p in zip(muatan, sd, peka):
            for x, y, z in zip(m.split(), s.split(), p.split()):
                ulang[float(x.rstrip("*")), "*" * x.count("*")] = (y, z)
        e = re.search(r"(?m)^L (\d+) g[\s\S]*?u ?E ± ([\d.]+)", t)
        if e:
            eks[float(e[1])] = e[2]
    petugas = re.search(r"(?m)^\d+/\d+/\d{4} (.*?) (?:\d+/\d+/\d{4}|\d{1,2} [A-Z][a-z]+\.? \d{4}) ?(.*)$", teks)
    std = _cari(r"AT Standar (.*?\))", teks)
    kap, baca = _cari(r"Kapasitas ([\d.]+ g)", teks), _cari(r"Daya Baca ([\d.]+ g)", teks)
    return _dasar(
        teks, nama="Mass Comparator", merek=_cari(r" Merek (.*)", teks), model=_cari(r"Model/Tipe (.*)", teks),
        seri=_cari(r"Nomor Seri (\S+)", teks), nominal=f"{kap} / {baca}",
        tanggal=_cari(r"Tanggal (\d+/\d+/\d{4})", teks), lokasi=_cari(r"Lokasi (.*?) Model/Tipe", teks),
        suhu=_cari(r"Suhu Ruangan.*?\( ([\d.,]+ ?± ?[\d.,]+)", teks),
        lembap=_cari(r"Kelembapan.*?\( ([\d.,]+ ?± ?[\d.,]+)", teks),
        standar=std, standar_id=re.findall(r"\d{5,}", std), standar_kelas=_cari(r"Kelas (\w+)", std),
        metode=_cari(r" Metode (.*)", teks),
        telusur=_cari(r"Ketertelusuran (.*)", teks) + " " + _cari(r"(Legal Regional II.*)", teks),
        teknisi=[rapi(petugas[1])] if petugas else [], penyelia=rapi(petugas[2]) if petugas else "",
        hasil={"ulang": ulang, "eks": eks})


def banding_mass_comparator(cp, ks):
    titik, lihat = [], {}
    for t in ks["tabel"]:
        for b in t:
            isi = [rapi(c) for c in b]
            if len(isi) == 4 and re.match(r"\d", isi[0]):
                lihat[angka(isi[0].rstrip("* ")), "*" * isi[0].count("*")] = isi
                m = re.search(r"± ?([\d,]+) Pada muatan: ?(\d+) g", isi[2])
                if m:
                    u = cp["hasil"]["eks"].get(float(m[2]))
                    titik.append(("U", f"eksentrisitas {m[2]} g", _no(u) if u else None, m[1]))
    urut = lambda x: (x[0][0], x[0][1])
    for (m, bintang), (sd, peka) in sorted(cp["hasil"]["ulang"].items(), key=urut):
        b = lihat.pop((m, bintang), [None] * 4)
        titik += [("N", f"repeatability {m:g}{bintang} g", _no(sd), b[1]),
                  ("N", f"sensitivitas {m:g}{bintang} g", _no(peka), b[3])]
    titik += [("N", f"muatan {m:g}{bintang} g hanya di sertifikat", None, b[1]) for (m, bintang), b in lihat.items()]
    return titik


# ------------------------------------------------------------- timbangan elektronik
def _baris_uji_timbangan(pola, teks):
    """(muatan, kesalahan naik, turun, U95) per baris. Satu baris teks bisa diawali angka tabel di
    sebelah kirinya, jadi yang dipakai adalah susunan yang penunjukannya mendekati muatan."""
    hasil = []
    for baris in teks.splitlines():
        for awal in re.finditer(r"(?<![\d.,])\d", baris):
            m = re.compile(pola).match(baris, awal.start())
            if not m:
                continue
            muatan, *baca = [angka(x) for x in m.groups()[:3]]
            if all(x is not None and abs(x - muatan) <= max(2, muatan * .01) for x in baca):
                hasil.append((m[1], m[4], m[5], m[6]))
                break
    return hasil


def _eksentrisitas(hal):
    """(posisi, kesalahan) dibaca dari kolom "Kesalahan Penunjukan" tabel eksentrisitas."""
    for h in hal:
        kata = h.extract_words(y_tolerance=4)
        judul = next((w for w in kata if w["text"] == "EKSENTRISITAS"), None)
        kol = judul and next((w for w in kata if w["text"] == "Kesalahan" and 0 < w["top"] - judul["top"] < 40
                              and w["x0"] < h.width / 3), None)
        if not kol:
            continue
        akhir = next((w["top"] for w in kata if w["text"] == "REPEATABILITY" and w["top"] > judul["top"]), h.height)
        kiri = h.crop((0, judul["top"], kol["x0"] + 60, min(akhir, judul["top"] + 130)), strict=False)
        hasil = []
        for baris in kiri.extract_text_lines(y_tolerance=3):
            isi = kiri.crop((0, max(baris["top"] - .5, judul["top"]), kol["x0"] + 60, baris["bottom"] + .5),
                            strict=False).extract_words()
            if (len(isi) >= 3 and re.fullmatch(r"[1-5]", isi[0]["text"]) and isi[0]["x0"] < kol["x0"] / 2
                    and isi[-1]["x0"] > kol["x0"] + 8 and re.fullmatch(r"-?\d+[.,]\d+", isi[-1]["text"])):
                hasil.append((isi[0]["text"], isi[-1]["text"]))
        return hasil
    return []


def baca_timbangan(hal, tabel, teks):
    # baris uji: muatan, penunjukan naik/turun, [imbuh naik/turun], kesalahan naik/turun, repeatability ... ± U95.
    # Desimal bisa titik atau koma; timbangan kelas I/II tidak memakai imbuh.
    pola = (r"(?<![\d.,])(\d+(?:[.,]\d+)?) ([\d.,]+) ([\d.,]+)(?: [\d.,]+ [\d.,]+)??"
            r" (-?\d+[.,]\d{1,6}) (-?\d+[.,]\d{1,6}) \d[.,]\d{7} [^\n]*?± ?([\d.,]+)")
    sebelum, _, sesudah = teks.partition("TARE I ")
    hasil = {"Weighing": _baris_uji_timbangan(pola, sebelum), "Tare": _baris_uji_timbangan(pola, sesudah)}
    bagian = teks.partition("EKSENTRISITAS")[2].partition("TARE WEIGHING")[0]
    koma = re.findall(r"(?m)^([1-5]) (?:\d+(?:,\d+)? ){1,2}0,\d{1,3} (-?\d+,\d{2,4}) ", bagian)
    hasil["Eccentricity"] = re.findall(r"(?m)^([1-5]) (?:[\d.]+ ){1,2}0\.\d{3} (-?\d\.\d{3}) ", bagian) or \
        (koma if len(koma) >= 3 else []) or \
        re.findall(r"(?m)^([1-5]) (?:[\d.,]+ ){1,3}?(-?\d+\.\d\d|-?\d+,\d{4})(?= |$)", bagian)
    # posisi kolom lebih tepat daripada urutan teks: tabel di sebelahnya tidak ikut terbaca
    kolom = _eksentrisitas(hal)
    if len(kolom) >= 3:
        hasil["Eccentricity"] = kolom
    hasil["Zero"], hasil["TareSet"] = _nol_tare(teks)
    ulang = teks.partition("REPEATABILITY")[2].partition("ACCURACY")[0]
    hasil["Repeat"] = _cari(r"(?m)^\d{3,}(?: \d{3,}(?:[.,]\d+)? -?[\d.,]+)? (0[.,]\d{1,6})(?= XXX|$)", ulang)
    std = _cari(r"Standar AT (.*?\)|[^\n]*?\d{6,}(?:, ?\d{6,})*)", teks)
    tgl = r"(?:\d{1,2}[/.-]\d{1,2}[/.-]\d{4}|\d{1,2} \w+ \d{4})"
    tek = re.search(rf"TEKNISI PENYELIA[^\n]*\n(.+?) {tgl} (.+?)(?: {tgl})?[ ,]*(?:\n|$)", teks) \
        or re.search(r"(?m)^(.+?) \d{2} \w+ \d{4} (.+?) \d{2} \w+ \d{4}[ ,]*$", teks)
    return _dasar(
        teks, nama="Timbangan Elektronik", merek=_cari(r"Merek (.*?) Imbuh", teks),
        model=_cari(r"Model/Tipe (.*?) No\. Seri", teks), seri=_cari(r"No\. Seri (\S+)", teks),
        kelas=_cari(r"(?m)Kelas (I+V?) PERHITUNGAN", teks) or _cari(r"KELAS ?= ?(I+V?)\b", teks),
        nominal=_cari(r"Kapasitas (\d+) g", teks) + " g / " + _cari(r"Daya Baca / e ([\d.,]+ g)", teks),
        tanggal=_cari(r"Tanggal Kalibrasi (\S+)", teks), lokasi=_cari(r"Lokasi (.*?) Model/Tipe", teks),
        suhu=_cari(r"Suhu Ruangan.*?\( ([\d.,]+ ?± ?[\d.,]+)", teks),
        lembap=_cari(r"Kelembapan.*?\( ([\d.,]+ ?± ?[\d.,]+)", teks),
        standar=std, standar_id=re.findall(r"\d{5,}", std), standar_kelas=_cari(r"Kelas (\w+)", std),
        metode=_cari(r"Metode (OIML.*)", teks) + " " + _cari(r"(Kep Dirjen.*)", teks),
        telusur=_cari(r"Ketelusuran (.*)", teks),
        teknisi=[rapi(tek[1])] if tek else [], penyelia=re.sub(r"\s+(?:\d{1,2} )?(?:Januari|Februari|Maret|April|Mei|Juni|Juli|Agustus|September|Oktober|"
                        r"November|Desember) \d{4}.*$", "", rapi(tek[2])).strip(" ,") if tek else "", hasil=hasil)


def _nol_tare(teks):
    """(muatan, kesalahan) zero setting dan tare setting; None bila tidak diuji."""
    m = re.search(r"(?m)^(\d+) [\d.]+ [\d.]+ 0\.1 0\.1 [\d.]+ (-?[\d.]+) (\d+) [\d.]+ [\d.]+ 0\.1 0\.1 [\d.]+ (-?[\d.]+)", teks)
    if m:
        return (m[1], m[2]), (m[3], m[4])
    for baris in teks.partition("ACCURACY ZERO SETTING")[2].splitlines():
        isi = baris.split()
        # zero setting tidak diuji ("XXXXX") tetapi tare setting di baris yang sama terisi
        tanda = [i for i, x in enumerate(isi) if x.startswith("XXX")]
        if tanda and tanda[0] == 0 and len(isi) - tanda[-1] - 1 >= 5:
            sisa = isi[tanda[-1] + 1:]
            if all(re.fullmatch(r"-?\d+(?:[.,]\d+)?", x) for x in sisa):
                return None, (sisa[0], sisa[-1])
        kosong = 0
        while isi and isi[0].startswith("XXX"):
            isi, kosong = isi[1:], kosong + 1
        if len(isi) < 5 or not all(re.fullmatch(r"-?\d+(?:[.,]\d+)?", x) for x in isi):
            continue
        if kosong:
            return None, (isi[0], isi[-1])
        if len(isi) >= 12:  # dua blok dalam satu baris: zero 7 angka, sisanya tare
            return (isi[0], isi[6]), (isi[7], isi[-1])
    return None, None


def banding_timbangan(cp, ks):
    h, titik, jenis, ks_baris = cp["hasil"], [], None, {}
    satuan = "g"
    g = lambda x: konversi(_no(x), "g", satuan)  # angka cerapan (g) ke satuan sertifikat
    for t in ks["tabel"]:
        for b in t:
            isi = [rapi(c) for c in b]
            if any("Muatan" in c for c in isi):
                satuan = satuan_dari(" ".join(c for c in isi if "Muatan" in c), "g")
            if len(isi) != 8:
                continue
            jenis = isi[1].split(" Tipe")[0] or jenis
            kunci = next((v for k, v in (("Tare Weighing", "Tare"), ("Weighing", "Weighing"),
                                        ("Eccentricity", "Eccentricity"), ("Zero", "Zero"),
                                        ("Tare Setting", "TareSet"), ("Repeatability", "Repeat"))
                          if k in (jenis or "")), None)
            if isi[0] == "No." or not kunci:
                continue
            ks_baris.setdefault(kunci, []).append(isi)
    for nama, label in (("Tare", "tare"), ("Weighing", "weighing")):
        sisa = list(ks_baris.get(nama, []))
        for muatan, naik, turun, u in h[nama]:
            b = next((x for x in sisa if angka(x[3]) is not None and abs(angka(x[3]) - g(muatan)) < 1e-9), None)
            if b:
                sisa.remove(b)
            judul = f"{label} {muatan} g"
            if not b:
                sama = lambda a, z: angka(a) is not None and _no(z) is not None and abs(angka(a) - g(z)) < 1e-9
                lain = [x for x in sisa if sama(x[4], naik) and sama(x[5], turun)
                        and not any(angka(x[3]) is not None and abs(angka(x[3]) - g(r[0])) < 1e-9 for r in h[nama])]
                if len(lain) == 1:
                    b = lain[0]
                    sisa.remove(b)
                    titik.append(("N", judul + " muatan uji", g(muatan), b[3]))
            b = b or [None] * 8
            titik += [("N", judul + " naik", g(naik), b[4]), ("N", judul + " turun", g(turun), b[5]),
                      ("U", judul, g(u), b[6])]
        titik += [("N", f"{label} {x[3]} g hanya di sertifikat", None, x[4]) for x in sisa]
    eks = {x[2]: x for x in ks_baris.get("Eccentricity", [])}
    for pos, nilai in h["Eccentricity"]:
        titik.append(("N", f"eksentrisitas posisi {pos}", g(nilai), eks.get(pos, [None] * 8)[4]))
    ada = {pos for pos, _ in h["Eccentricity"]}
    titik += [("N", f"eksentrisitas posisi {p} hanya di sertifikat", None, x[4]) for p, x in eks.items() if p not in ada]
    for nama in ("Zero", "TareSet"):
        if h[nama]:
            b = ks_baris.get(nama, [[None] * 8])[0]
            titik.append(("N", f"{nama} muatan", g(h[nama][0]), b[3]))
            titik.append(("N", f"{nama} kesalahan", g(h[nama][1]), b[4]))
    b = ks_baris.get("Repeat", [[None] * 8])[0]
    titik.append(("N", "repeatability", g(_no(h["Repeat"])) if h["Repeat"] else None, b[6]))
    return titik


# ------------------------------------------------------------- tongkat duga & salib ukur
def _panjang_umum(teks, nama):
    petugas = re.search(r"Nama & Paraf ?(.*?) Nama & Paraf ?(.*)", teks)
    metode = re.findall(r"Kep Dirjen[^\n]*|JIS B \d+[^\n]*|Instruksi Kerja Nomor IK[^\n]*", teks)
    std = _cari(r"Standar Utama : (.*)", teks)
    return _dasar(
        teks, nama=nama, merek=_cari(r"Merek/Buatan : (.*?) /", teks),
        model=_cari(r"Tipe/No\. Seri : (.*?) / ", teks), seri=_cari(r"Tipe/No\. Seri : .*? / (.+?) Thermohygro", teks) or _cari(r"Tipe/No\. Seri : .*? / (\S+)", teks),
        bahan=_cari(r"Koef\. muai : (.*?) / [\d.,]+", teks), koef=_cari(r"Koef\. muai : .*? / ([\d.,]+)", teks),
        tanggal=_cari(r"Tanggal Verifikasi : (\d+ \w+ \d{4})", teks), lokasi=_cari(r"Lokasi : (Lab.*?Regional II)", teks),
        suhu=_cari(r"Suhu : .*?\( ([\d.,]+ ?± ?[\d.,]+)", teks), lembap=_cari(r"Kelemba[bp]an : .*?\( ([\d.,]+ ?± ?[\d.,]+)", teks),
        standar=std, standar_id=re.findall(r"\d{3}-\d{2}", std), metode=" ".join(metode),
        telusur=_cari(r"Telusuran : (.*)", teks),
        teknisi=[rapi(petugas[1])] if petugas else [], penyelia=rapi(petugas[2]) if petugas else "")


def _jenis_suml(teks):
    """Isi "SUML/Jenis" menentukan nama alat: satu form dipakai beberapa jenis alat."""
    return _cari(r"SUML/Jenis : (.*?)(?: / | Tanggal|\n)", teks)


def baca_tongkat(hal, tabel, teks):
    # form yang sama: tongkat ukur, komparator sidang, mistar baja
    cp = _panjang_umum(teks, _jenis_suml(teks) or "Tongkat Ukur")
    kap = _cari(r"Bagian ?: (.*?) Suhu", teks).split(" / ")
    cp["nominal"] = " / ".join(kap[:2])
    cp["hasil"] = re.findall(r"(?m)^(\d+)mm 0?\d*~ \d+ \+ .* (-?\d+\.\d\d)mm (?:mm )?maksimal", teks)
    cp["u_set"] = set(re.findall(r"(?m)^(\d\.\d\d)$", teks))
    return cp


def baca_salib(hal, tabel, teks):
    cp = _panjang_umum(teks, _jenis_suml(teks) or "Salib Ukur")  # juga bourje
    cp["nominal"] = _cari(r"Tebal Skala : (\d+ mm)", teks)
    kata = hal[0].extract_words(extra_attrs=["non_stroking_color", "size"])
    cp["hasil"], cp["u_set"] = [], set()
    for w in kata:
        if not re.fullmatch(r"-?\d\.\d\d", w["text"]) or w["x0"] < hal[0].width * .6:
            continue
        kiri = [x["text"] for x in kata if abs(x["top"] - w["top"]) < 3 and x["x0"] < w["x0"]
                and x["x0"] > hal[0].width * .55 and re.fullmatch(r"\d{3,4}", x["text"])]
        if kiri:
            cp["hasil"].append((kiri[0], w["text"]))
        else:
            cp["u_set"].add(w["text"])
    return cp


def banding_interval(cp, ks):
    if not cp["hasil"]:
        return []  # tabel tidak terbaca: minta periksa manual, jangan menebak
    lihat = {}
    for t in ks["tabel"]:
        judul, u_kolom = [], {}
        for b in t:
            isi = [rapi(c) for c in b]
            if any("Koreksi" in c for c in isi):
                judul, u_kolom = isi, {}
                continue
            for i, sel in enumerate(isi[:-1]):
                m = re.match(r"0 ?- ?([\d.,]+)", sel)
                if not m:
                    continue
                kepala = lambda j: judul[j] if j < len(judul) else ""
                satuan = satuan_dari(kepala(i), satuan_dari(m.string.replace(m[0], "(", 1) + ")", "mm"))
                sk = satuan_dari(kepala(i + 1), satuan)
                su = satuan_dari(kepala(i + 2), sk)
                if i + 2 < len(isi) and isi[i + 2]:
                    u_kolom[i] = isi[i + 2]  # sel gabungan: berlaku untuk baris di bawahnya
                nominal = round(konversi(angka(m[1]), satuan, "mm"), 6)
                lihat[nominal] = (isi[i + 1], u_kolom.get(i), sk, su)
    titik = []
    for nominal, koreksi in cp["hasil"]:
        k, u, sk, su = lihat.pop(round(float(nominal), 6), (None, None, "mm", "mm"))
        label = f"0 - {nominal} mm"
        titik.append(("N", label, konversi(float(koreksi), "mm", sk), k))
        calon = [konversi(_no(x), "mm", su) for x in cp["u_set"]]
        cocok = next((x for x in calon if u and abs(x - _no(u.replace("±", "").strip())) < 1e-9), None)
        titik.append(("U", label, cocok if cocok is not None else (min(calon) if calon else None), u))
    titik += [("N", f"0 - {n:g} mm hanya di sertifikat", None, v[0]) for n, v in lihat.items()]
    return titik


# ------------------------------------------------------------- bejana ukur
BARIS_BEJANA = ("Volume Sebenarnya", "Ketidakpastian", "Nilai Skala Utama", "Kepekaan Leher")


def baca_bejana(hal, tabel, teks):
    bawah = teks.partition("HASIL VERIFIKASI\nSuhu Dasar")[2] or teks.rpartition("HASIL VERIFIKASI")[2]
    hasil = {}
    for nama in BARIS_BEJANA:
        m = re.search(rf"(?m)^{nama}(.*?)((?: \d+[.,]\d+){{4}})$", bawah)
        nilai = m[2].split() if m else []
        if m and "(L)" in m[1]:  # form volumetrik menulis liter; sertifikat memakai mL
            nilai = [f"{float(x.replace(',', '.')) * 1000:.0f}" for x in nilai]
        hasil[nama] = nilai
    standar = _cari(r"(?s)Data Standar yang Digunakan(.*?)Metod[ea] dan", teks)
    seri = re.findall(r"No\. Seri : (\S+)", standar) + re.findall(r"(?m)^No\. Seri : (\d{8})", teks)
    if "VOLUMETRIK" in teks:  # tata letak dua kolom: ambil nomor alat standar langsung dari polanya
        seri = [x for x in re.findall(r"\bATM \d+|\bI\.\d{5}\b|(?<![\d.,-])\b(?!44690|44695|44698)\d{7}\b", teks)]
    seri = [x for x in dict.fromkeys(seri) if x != "-"]
    return _dasar(
        teks, nama="Bejana Ukur", merek=_cari(r"Merek / Buatan : (.*?) Suhu Acuan", teks),
        model=_cari(r"Model / Tipe : (.*?) Bahan", teks), seri=_cari(r"No\. Seri : (.*?) Koefisien", teks),
        bahan=_cari(r"Bahan : (.*)", teks), koef=_cari(r"Koefisien Muai Kubik : (\S+)", teks),
        kelas=_cari(r"Kelas : (\w+)", teks),
        nominal=_cari(r"Volume Nominal : (\d+ L)", teks) + " / " + _cari(r"Skala Terkecil : (\d+(?:[.,]\d+)? [Mm][Ll])", teks),
        tanggal=_cari(r"Tanggal Verifikasi : (\d+ \w+ \d{4})", teks), lokasi=_cari(r"Lokasi : (.*)", teks),
        suhu=_cari(r"Suhu \( ([\d.,]+ ?± ?[\d.,]+)", teks), lembap=_cari(r"Kelemba[bp]an \( ([\d.,]+ ?± ?[\d.,]+)", teks),
        standar="No. Seri " + ", ".join(seri), standar_id=seri,
        metode=_cari(r"(?s)Metod[ea] : (.*?)\nTelusuran", teks), telusur=_cari(r"Telusuran : (.*)", teks),
        teknisi=[_cari(r"(?m)^Teknisi 1 (.+?, ?[A-Z][.,][\w.]*)(?= \d| Tidak|$)", teks)],
        # ambil penulisan terlengkap: di sebagian halaman gelarnya bertumpuk dengan tanggal
        penyelia=max(re.findall(r"(?m)^Penyelia (.+?, ?[A-Z]\.[\w.]*(?:, ?M\.(?:Kom|Eng|Sc|Si|Cs|T|M)\.)?)", teks), key=len, default="")
        or _cari(r"(?m)^([A-Z][a-z]+(?: [A-Z][a-z]+)+, S\.[A-Z]\.)", teks)
        or _cari(r"(?m)^(?:Penyelia )?(.+?, A\.Md)\.?[\d. ]*[A-Za-z]+ \d{4}", teks), hasil=hasil)


def banding_bejana(cp, ks):
    lihat, kolom, satuan = {}, [], {}
    for t in ks["tabel"]:
        for b in t:
            isi = [rapi(c) for c in b if c not in (None, "")]
            if isi and isi[0].startswith("Suhu Dasar"):
                kolom = isi[1:]
            for nama in BARIS_BEJANA:
                if isi and isi[0].casefold().startswith(nama.casefold()):
                    lihat[nama] = isi[1:]
                    satuan[nama] = satuan_dari(isi[0], "ml")
    titik = []
    for nama, nilai in cp["hasil"].items():
        ks_nilai = lihat.get(nama, [])
        for i, suhu in enumerate(kolom or ["28", "20", "15,6", "15"]):
            titik.append(("U" if nama == "Ketidakpastian" else "N", f"{nama} {suhu} °C",
                          konversi(_no(nilai[i]), "ml", satuan.get(nama, "ml")) if i < len(nilai) else None,
                          ks_nilai[i] if i < len(ks_nilai) else None))
    return titik


# Urutan penting: penanda yang lebih khusus didahulukan.
JENIS = {
    "anak_timbangan": (("DATA PENIMBANGAN", "ANAK TIMBANGAN"), baca_anak_timbangan, banding_anak_timbangan, "g"),
    "stopwatch": (("STOPWATCH", "DATA PENGUJIAN"), baca_stopwatch, banding_stopwatch, "s"),
    "termometer": (("TERMOMETER DIGITAL", "RESUME"), baca_termometer, banding_termometer, "°C"),
    "termometer_gelas": (("TERMOMETER GELAS", "CERAPAN"), baca_termometer_gelas, banding_termometer_gelas, "°C"),
    "gelas_ukur": (("(?:Gelas|Labu) Ukur", "Data Volumetrik"), baca_gelas_ukur, banding_gelas_ukur, "mL"),
    "thermohygro": (("THERMOHYGROMETER", "HASIL KALIBRASI"), baca_thermohygro, banding_thermohygro, "°C"),
    "mass_comparator": (("COMPARATOR", "KETIDAKTETAPAN"), baca_mass_comparator, banding_mass_comparator, "g"),
    "timbangan": (("TIMBANGAN ELEKTRONIK", "WEIGHING TEST"), baca_timbangan, banding_timbangan, "g"),
    "tongkat": ((r"(?i)SUML/Jenis : (?:(?!Tanggal)[^\n])*?(tongkat|komparator|mistar)",), baca_tongkat, banding_interval, "mm"),
    "salib": ((r"(?i)SUML/Jenis : (?:(?!Tanggal)[^\n])*?salib",), baca_salib, banding_interval, "mm"),
    "bejana": (("BEJANA UKUR", "HASIL VERIFIKASI"), baca_bejana, banding_bejana, "mL"),
}


def _versi(pdf):
    """Nomor versi form ("ver 26.07.16" / "rev.26.07.02"). Huruf dibaca sesuai urutan asli
    karena pada sebagian cerapan tulisannya diputar tegak."""
    versi = set()
    for h in pdf.pages:
        teks = "".join(c["text"] for c in h.chars if not _putih(c["non_stroking_color"]))
        versi.update(re.findall(r"(?i)(?:ver|rev)[ .:]*(\d\d\.\d\d\.\d\d)", teks))
    return sorted(versi)


def _terisi(jenis, hasil):
    """Hitungan baris terisi, terpisah dari pembaca utama. Bila lebih banyak daripada yang terbaca,
    ada baris (mis. baris tambahan di bagian bawah) yang tidak ikut diperiksa."""
    teks = hasil.get("teks", "")
    if jenis == "anak_timbangan":
        isi = re.findall(r"(?m)^\d+(?:[.,]\d+)? ?\*? ?[A-Z]? +\S*[A-Za-z]\S*(?: \d+[.,]\d+){4,}", teks)
        # form lama tanpa kolom komparator: empat penimbangan, selisih, buoyancy, status
        isi += re.findall(r"(?m)^\d+(?:[.,]\d+)? ?\*? ?[A-Z]?(?: \d+[.,]\d+){6} (?:NEG|POS)\b", teks)
        baca_ = hasil.get("hasil", [])
    elif jenis == "bidur":
        isi = re.findall(r"(?<![\d.,])\d{1,4} \d{4,5}[.,]\d+(?!\d)", teks)
        baca_ = hasil.get("hasil", [])
    elif jenis == "timbangan":
        isi = re.findall(r"\d[.,]\d{7} [^\n]*?± ?[\d.,]+", teks)
        baca_ = hasil.get("hasil", {}).get("Weighing", []) + hasil.get("hasil", {}).get("Tare", [])
    elif jenis == "jangka_sorong":
        isi = re.findall(r"\d+mm (?:\d+[.,]\d+ ){4}\d+[.,]\d+mm", teks)
        baca_ = hasil.get("hasil", {})
    elif jenis == "bourje":
        baca_ = hasil.get("hasil", {})
        unit, ada = hasil.get("unit", 0), len({k for _, k in baca_})
        if ada < unit:
            return f"cerapan menyebut {unit} unit, yang terbaca {ada} kapasitas"
        isi = [1] * hasil.get("baris_ok", 0)  # satu "OK" untuk tiap titik yang diuji
    elif jenis == "neraca":
        baca_ = hasil.get("hasil", {})
        skala = teks.partition("NILAI SKALA")[2].partition("KETIDAKTETAPAN")[0]
        isi = re.findall(r"\d ?± ?\d", skala)
        ada = [k for k, _ in baca_]
        kurang = [n for n in ("Ketidaktetapan", "Perbandingan Lengan") if n not in ada]
        if len(isi) <= ada.count("Nilai Skala") and kurang:
            return f"bagian {' dan '.join(kurang)} tidak terbaca"
        baca_ = [k for k in ada if k == "Nilai Skala"]
    elif jenis == "mass_comparator":
        # kolom muatan yang kosong berisi #DIV/0!
        isi = [v for b in re.findall(r"(?m)^Standar Deviasi \S+ (.*)", teks)
               for v in b.split() if re.fullmatch(r"\d+[.,]\d+", v)]
        baca_ = hasil.get("hasil", {}).get("ulang", {})
        eks = len(re.findall(r"u ?E ± ?\d", teks))
        ada = len(hasil.get("hasil", {}).get("eks", {}))
        if eks > ada:
            return f"cerapan berisi {eks} uji eksentrisitas, yang terbaca {ada}"
    else:
        return ""
    if len(isi) <= len(baca_):
        return ""
    return f"cerapan berisi {len(isi)} baris pengujian, yang terbaca {len(baca_)}"


def _rapikan_isian(jenis, cp, potongan):
    """Isian kepala anak timbangan dibaca lagi per potongan tulisan asli (tidak tercampur sel tetangga)."""
    for kunci_, label, kosong in (("lokasi", r"Lokasi\b", ""), ("merek", r"Merek\b", "-"),
                                  ("seri", r"No\. Seri\b", "-"), ("telusur", r"Ketelusuran\b", "")):
        isi = _isian(potongan, label)
        if isi is not None:
            cp[kunci_] = isi or kosong
    if jenis == "anak_timbangan":
        isi = _isian(potongan, r"Tanggal Verifikas[i]?")
        if isi:
            cp["tanggal"] = isi
    std = re.findall(r"([EF]\d|M\d|AT Daerah)\**(?:(?![EFM]\d)[^()]){0,25}\(NS:\s*([^)]*)\)", " ".join(p[4] for p in potongan))
    if std and not cp["standar_id"]:
        kelas, daftar = std[-1]
        nomor = [x.rpartition("NS:")[2].strip() for x in re.split(r"[,/]", daftar)]
        nomor = [x for x in nomor if re.search(r"\d{3}", x)]
        cp.update(standar=f"{kelas} (NS: {', '.join(nomor)})", standar_id=nomor,
                  standar_kelas="" if kelas.startswith("AT") else kelas)
    teknisi, penyelia = _petugas(potongan)
    # bidur menulis dua teknisi bertumpuk; form lain hanya bila pembaca tabel tidak menemukan
    if teknisi and (not any(cp["teknisi"]) or (jenis == "bidur" and len(teknisi) > len(cp["teknisi"]))):
        cp["teknisi"] = teknisi
    if penyelia and not cp["penyelia"]:
        cp["penyelia"] = " / ".join(penyelia)


def baca(pdf):
    hal = [_bersih(h) for h in pdf.pages]
    teks_hal = [h.extract_text() or "" for h in hal]
    teks = "\n".join(teks_hal)
    hasil = {"order": _cari(rf"({SUB})", teks), "jenis": None, "teks": teks}
    for nama, (penanda, fungsi, _, _) in JENIS.items():
        if all(re.search(p, teks) for p in penanda):
            tabel = [t for h in hal for t in h.extract_tables()] if nama in ("anak_timbangan", "stopwatch", "bourje") else []
            # data kepala diambil dari halaman pertama; hasil bisa tersebar di beberapa halaman
            hasil.update(fungsi(hal, tabel, teks), jenis=nama, versi=_versi(pdf))
            hasil["terlewat"] = _terisi(nama, hasil)
            if nama in ("anak_timbangan", "bidur"):
                _rapikan_isian(nama, hasil, _potongan(hal))
            break
    return hasil


# templat tambahan didahulukan: penandanya lebih khusus
from .cerapan_alat import TAMBAHAN  # noqa: E402

JENIS = {**TAMBAHAN, **JENIS}
