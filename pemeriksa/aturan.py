"""Poin pemeriksaan. Status: OK, BEDA, CEK (perlu dilihat manusia), NA."""
import json
import re

from . import ejaan
from .sorot import angka_teks, tabel_hasil
from .alat import cek_versi, masa_berlaku
from .cerapan import JENIS
from .tanggal_bebas import kandidat, urutan
from .util import angka, kunci, rapi, semua_angka, tanggal, tulis_tanggal, SATUAN

OK, BEDA, CEK, NA = "OK", "BEDA", "CEK", "NA"

NAMA_POIN = [
    "Nomor Order", "Tanggal Order", "Nomor Pesanan", "Nama Pemilik", "Alamat Pemilik",
    "Nama Alat", "Kelas", "Merek", "Model / Tipe", "Nomor Seri", "Nominal / Kapasitas",
    "Jumlah", "Bahan", "Koefisien Muai", "Petugas Teknisi", "Petugas Penyelia",
    "Tanggal Verifikasi", "Lokasi", "Suhu", "Kelembapan", "Berlaku Sampai", "Standar",
    "Metode", "Telusuran", "Hasil Pengujian", "Ketidakpastian", "Data Lain (faktor k)",
    "Nomor Sertifikat", "Tanggal Tanda Tangan", "Logo KAN", "Huruf Merah", "Ejaan",
    "Paraf Penguji", "Paraf Penyelia", "Urutan Tanggal Pengujian dan Paraf",
    "Versi Cerapan", "SK: Nomor Sub Order", "SK: Nama Alat", "SK: Merek",
    "SK: Nomor Seri", "SK: Keterangan Rusak/Batal",
    "SK: Kapasitas / Daya Baca", "SK: Hasil Pengujian", "SK: Ketidakpastian", "SK: Tanggal dan Nomor Surat", "SK: Ejaan",
    "SK: Dasar Keputusan",
]

PAKAI_KAN = r"caliper|jangka sorong|anak timbangan.*\b(f1|f2|m1|m2)\b|bejana ukur|gelas ukur|labu ukur|th?ermometer(?!hygro)"

SINGKATAN = {
    r"\bBP ?SUML\b": "Balai Pengelolaan Standar Ukuran Metrologi Legal",
    r"\bSUML\b": "Standar Ukuran Metrologi Legal",
    r"\bBSML\b": "Balai Standardisasi Metrologi Legal",
    r"\bBSN\b": "Badan Standardisasi Nasional",
    r"\bSNSU\b": "Standar Nasional Satuan Ukuran",
}

def _baris(no, status, ko="-", cp="-", ks="-", catatan=""):
    return {"no": no, "poin": NAMA_POIN[no - 1], "status": status,
            "ko": ko or "-", "cp": cp or "-", "ks": ks or "-", "catatan": catatan}


def _sama(no, ko=None, cp=None, ks="", norm=kunci, catatan=""):
    """Bandingkan sumber yang ada. None berarti sumber itu memang tidak diperiksa."""
    nilai = [v for v in (ko, cp, ks) if v is not None]
    if any(v == "" for v in nilai):
        return _baris(no, CEK, ko, cp, ks, "Data tidak terbaca / tidak ditemukan.")
    ok = len({norm(v) for v in nilai}) == 1
    return _baris(no, OK if ok else BEDA, ko, cp, ks, "" if ok else (catatan or "Isi tidak sama."))


GELAR = re.compile(r",\s*(?:[A-Z][A-Za-z]{0,3}\.+(?: (?=[A-Z][A-Za-z]{0,3}\.))?)+(?:[A-Z][A-Za-z]{0,3}\b| [A-Z][a-z]{0,2}(?=\s*(?:/|$)))?")


def _orang(s):
    """Nama tanpa gelar; dua petugas dipisah "/" menjadi beberapa nama."""
    daftar = s if isinstance(s, list) else s.split(" / ")
    # gelar juga memisahkan dua nama yang ditulis berurutan: "Arumi M., S.T. Aisyah Z., A.Md."
    daftar = [GELAR.sub(" / ", n) for n in daftar]
    daftar = [x for n in daftar for x in re.split(r"\s*/\s*", n)]
    return sorted(filter(None, (" ".join(kunci(n).split(",")[0].replace(".", " ").split()) for n in daftar)))


def _panggilan(pendek, lengkap):
    """Nama di kartu order ("Agung DY") cocok dengan nama lengkap ("Agung Dwi Yulianta")?
    Tiap kata harus berupa awal sebuah kata, atau inisial beberapa kata berurutan."""
    kata, i = lengkap.split(), 0
    for p in pendek.split():
        while i < len(kata):
            # kata utuh ("Arum" bukan "Arumi"); satu huruf berarti inisial
            if kata[i] == p or (len(p) == 1 and kata[i].startswith(p)):
                i += 1
                break
            if i and len(p) <= len(kata) - i and all(kata[i + j][0] == h for j, h in enumerate(p)):
                i += len(p)
                break
            i += 1
        else:
            return False
    return True


def _satu_orang(x, y):
    """Nama sama walau terpotong atau sebagian katanya disingkat ("Happy K Windu" = "Happy Kartika Windu")."""
    if x == y:
        return True
    a, b = x.split(), y.split()
    # kata terakhir terpotong di sel cerapan ("Agung Dwi Yuli"), asal dua kata di depannya utuh
    pendek, panjang = sorted((a, b), key=lambda n: len(" ".join(n)))
    if (len(pendek) >= 3 and len(pendek) <= len(panjang) and pendek[:-1] == panjang[:len(pendek) - 1]
            and len(pendek[-1]) >= 3 and panjang[len(pendek) - 1].startswith(pendek[-1])):
        return True
    # nama yang lebih pendek harus sama kata demi kata dengan awal nama yang lebih panjang
    return any(p == q and len(p) > 1 for p, q in zip(a, b)) and all(
        p == q or (min(len(p), len(q)) == 1 and p[0] == q[0]) for p, q in zip(a, b))


def _orang_sama(a, b):
    """Dua daftar nama lengkap orangnya sama, urutannya boleh bertukar."""
    return len(a) == len(b) and all(any(_satu_orang(x, y) for y in b) for x in a)


def _lokasi(s):
    s = re.sub(r"\blab\b\.?", "laboratorium", kunci(s))
    return re.sub(r"\bkab\b\.?", "kabupaten", s)


def _tulisan(s):
    """Nominal seperti tertulis: hanya huruf besar/kecil, spasi, dan koma desimal yang disamakan."""
    return kunci(s).replace(",", ".").replace(" ", "")


def _nominal(s):
    """"20 L" = "20000 mL": massa, volume, dan panjang dibandingkan dalam satuan dasar (g, ml, mm)."""
    def dasar(m):
        besaran, kali = SATUAN[m[2]]
        return f"{float(m[1]) * kali:.10g}" + {"massa": "g", "volume": "ml", "panjang": "mm"}[besaran]
    s = kunci(s).replace(",", ".").replace(" ", "")
    # satuan di akhir rentang berlaku untuk kedua angkanya
    s = re.sub(r"(\d+(?:\.\d+)?)-(\d+(?:\.\d+)?)(mg|kg|g|ml|l|mm|cm|m)(?![a-z])", r"\1\3-\2\3", s)
    return re.sub(r"(\d+(?:\.\d+)?)(mg|kg|g|ml|l|mm|cm|m)(?![a-z])", dasar, s)


def _panjang(s):
    for pola, ganti in SINGKATAN.items():
        s = re.sub(pola, ganti, s)
    return kunci(re.sub(r"[^\w ]", " ", s))


def _typo(s):
    """Cek tanda baca dan kata ganda."""
    temuan = []
    if s.count("“") != s.count("”") or s.count('"') % 2:
        temuan.append("tanda kutip tidak berpasangan")
    if re.search(r"”\s*,\s*(\d\.|$)|,\s*,|\.\.", s):
        temuan.append("tanda baca berlebih")
    m = re.search(r"\b(\w{3,}) \1\b", s, re.I)
    if m:
        temuan.append(f"kata ganda '{m[1]}'")
    return temuan


JENIS_TAMPILAN = r"(?i)\b(digital|analog|vernier|dial)\b"


def _tanpa_jenis(s):
    """"Digital / HS-80TW" dan "HS- 80TW" -> "hs80tw". Kata jenis hanya terlihat di wujud alat."""
    return re.sub(r"[\s/\-]", "", re.sub(JENIS_TAMPILAN, "", kunci(s)))


def _tulisan_suhu(s):
    """Nominal termometer tanpa variasi penulisan: derajat, titik koma, spasi."""
    s = re.sub(r"derajat|celc?sius|celcius", lambda m: "" if m[0] == "derajat" else "c", kunci(s))
    s = re.sub(r"(?<![a-z])o ?c(?![a-z])", "c", s.replace("℃", "c").replace("°", "").replace("º", ""))
    s = re.sub(r"(\d),(\d)", r"\1.\2", s)
    return re.sub(r"[\s;,:/()]", "", s).replace("%rh", "%")


def _nama(s):
    """Samakan sebutan alat yang berbeda."""
    s = kunci(re.sub(r" Kelas \w+| Ketelitian.*| daya baca.*", "", s))
    s = re.sub(r" *(kapasitas *)?[≤≥<>]=? *[\d.,]+ *(kg|g|ml|l)\b.*", "", s)
    s = re.sub(r"tongkat duga silinder (pejal|pipa)", "tongkat ukur", s.replace("thermometer", "termometer"))
    # sebutan di kartu order yang artinya sama dengan nama di cerapan dan sertifikat
    if re.search(r"meter presisi|komparator(?! massa)", s):
        return "komparator sidang"
    if re.search(r"caliper|kaliper|jangka sorong", s):
        return "jangka sorong"
    return "termometer digital" if s == "termometer" else s


def _jenis_dari_nama(alat, lain):
    """KO "Caliper Digital" (model kosong) sama dengan model "Digital" di cerapan dan sertifikat."""
    if _nama(alat["nama"]) != "jangka sorong":
        return False
    jenis = lambda v: {x.lower() for x in re.findall(JENIS_TAMPILAN, v)}
    di_ko = jenis(f'{alat["nama"]} {alat["model"]}')
    return bool(di_ko) and all(jenis(v) == di_ko for v in lain) \
        and len({_tanpa_jenis(v) for v in [alat["model"], *lain]}) == 1


def _sebutan_lain(s):
    """Meter Presisi / Komparator (= Komparator Sidang), Caliper (= Jangka Sorong)."""
    s = kunci(s)
    if re.search(r"meter presisi|komparator(?! ?(sidang|massa))", s):
        return True
    return bool(re.search(r"caliper|kaliper", s)) and "jangka sorong" not in s


JENIS_ALAT = {"jangka sorong": ("Digital", "Vernier", "Dial"), "stopwatch": ("Digital", "Analog")}


def _cek_jenis(b, alat, model):
    """Model/tipe jangka sorong dan stopwatch harus menyebut jenisnya. Temuannya ragu-ragu (kuning)."""
    nama = _nama(alat["nama"])
    boleh = next((v for k, v in JENIS_ALAT.items() if k in nama), None)
    if not boleh:
        return
    jenis = lambda v: {x.capitalize() for x in re.findall(JENIS_TAMPILAN, v or "")}
    di_ko = jenis(f'{alat["nama"]} {alat["model"]}')
    ditulis = [jenis(v) for v in model]
    daftar = ", ".join(boleh[:-1]) + (", atau " if len(boleh) > 2 else " atau ") + boleh[-1]
    if any(not x or x - set(boleh) for x in ditulis):
        catatan = f"Model/tipe seharusnya menyebut jenis: {daftar}."
    elif len({frozenset(x) for x in ditulis + ([di_ko] if di_ko else [])}) > 1:
        catatan = "Jenis alat (model/tipe) tidak sama antardokumen."
    else:
        return
    if b["status"] == OK:
        b.update(status=CEK, catatan=catatan)
    elif b["status"] == CEK:
        b["catatan"] = f'{b["catatan"]} {catatan}'.strip()


def _tahun_order(sub):
    """'26.156-25.01' atau 'V26.156-25.01' -> 2026."""
    m = re.match(r"V?(\d\d)\.", sub)
    return 2000 + int(m[1]) if m else None


def _pada_tahun(d, tahun):
    """Tanggal dan bulan yang sama pada tahun lain (29 Februari menjadi 28)."""
    if not (d and tahun):
        return d
    try:
        return d.replace(year=tahun)
    except ValueError:
        return d.replace(year=tahun, day=28)


def periksa_cerapan(sub, ko, c):
    """Sub order yang hanya punya surat keterangan: paraf, urutan tanggal, dan versi cerapan."""
    if not c or not c.get("jenis"):
        return [_baris(no, CEK, catatan="Templat cerapan ini belum ada; cek paraf dan versi secara manual.")
                for no in (33, 34, 35, 36)]
    hasil = _pengesahan(c, tanggal(ko.get("tgl_order", "")))
    sesuai, catatan = cek_versi(c["jenis"], c.get("versi", []))
    hasil.append(_baris(36, OK if sesuai else CEK, cp=", ".join(f"ver {v}" for v in c.get("versi", [])), catatan=catatan))
    return hasil


def _huruf(s):
    """Hanya huruf dan angka, untuk mengenali beda tanda baca."""
    return re.sub(r"[\W_]", "", kunci(s))


def _pisah_alamat(ks, alamat_ko):
    """Batas pemilik dan alamat di sertifikat keliru terbaca: pisahkan menurut alamat kartu order."""
    cari = _huruf(alamat_ko)
    if not cari or _huruf(ks["alamat"]) == cari:
        return ks
    kata = f'{ks["pemilik"]} {ks["alamat"]}'.split()
    for i in range(1, len(kata)):
        if _huruf(" ".join(kata[i:])) == cari:
            return {**ks, "pemilik": " ".join(kata[:i]), "alamat": " ".join(kata[i:])}
    return ks


def _seri_tergabung(alat, ks):
    """Kartu order menulis "model/ seri" di satu isian sehingga nomor serinya terbaca "-"."""
    seri = _huruf(ks["seri"])
    merek, _, sisa = alat.get("merek", "").partition("/")
    if (alat["model"] in ("-", "") and alat["seri"] in ("-", "") and seri
            and _huruf(sisa) == _huruf(ks["model"]) + seri):
        return {**alat, "merek": merek.strip(), "model": ks["model"], "seri": ks["seri"]}
    if alat["seri"] not in ("-", "") or not seri or _huruf(alat["model"]) != _huruf(ks["model"]) + seri:
        return alat
    return {**alat, "model": ks["model"], "seri": ks["seri"]}


ULANG = "Validasi ulang: "


def _mirip(nilai):
    """Petunjuk salah ketik: urutan tertukar (A109/A019) atau huruf mirip angka (O/0, I/1)."""
    isi = {_huruf(v) for v in nilai}
    if len(isi) != 2:
        return ""
    a, b = isi
    if len(a) >= 3 and sorted(a) == sorted(b):
        return "Urutan angka/huruf tertukar, periksa salah ketik."
    if a.translate(SERUPA) == b.translate(SERUPA):
        return "Huruf dan angka yang mirip (O/0, I/1) tertukar."
    return ""


SERUPA = str.maketrans("oil", "011")


def validasi_ulang(baris, cp, ulang=None):
    """Temuan yang belum cocok dicek sekali lagi, termasuk ke tulisan di lembar cerapan.
    Yang ternyata cocok menjadi kuning, bukan hijau, agar tetap dilihat.
    `ulang`: {"cp": teks, "ks": teks} hasil pembacaan kedua lembar aslinya."""
    ulang = ulang or {}
    lembar = _huruf((cp.get("teks", "") if cp else "") + "\n" + ulang.get("cp", ""))
    sertifikat = _huruf(ulang.get("ks", ""))
    for b in baris:
        no, nilai = b["no"], [b[k] for k in ("ko", "cp", "ks") if b[k] != "-"]
        if b["status"] != BEDA or len(nilai) < 2:
            continue
        if no in (3, 4, 5, 8, 9, 10) and len({_huruf(v) for v in nilai}) == 1:
            b.update(status=CEK, catatan=ULANG + "hanya beda titik, koma, tanda hubung, atau spasi.")
        elif no == 11 and len({tuple(_nominal(x) for x in rapi(v).split(" / ")) for v in nilai}) == 1:
            b.update(status=CEK, catatan=ULANG + "nilainya sama, hanya satuan atau penulisan rentang berbeda.")
        elif no in (4, 5, 8, 9, 10) and _terpotong(b, lembar):
            b.update(status=CEK, catatan=f'{ULANG}"{b["ks"]}" ada di lembar cerapan, hanya terbaca sebagian.')
        elif no in (4, 5, 8, 9, 10) and _terpotong(dict(b, cp=b["ks"], ks=b["cp"]), sertifikat):
            b.update(status=CEK, catatan=f'{ULANG}"{b["cp"]}" ada di sertifikat, hanya terbaca sebagian.')
        elif no in (3, 9, 10) and _mirip(nilai):
            b["catatan"] = f'{b["catatan"]} {_mirip(nilai)}'
    return baris


def _terpotong(b, lembar):
    """Nilai cerapan hanya awal dari nilai sertifikat, padahal nilai utuhnya tertulis di lembar cerapan."""
    cp, ks, ko = _huruf(b["cp"]), _huruf(b["ks"]), _huruf(b["ko"])
    return bool(cp) and len(ks) >= 5 and cp != ks and ks.startswith(cp) and ko in ("", ks) and ks in lembar


def _no_sert(v):
    """Nomor sertifikat untuk dibandingkan; "" bila nomor urutnya belum diisi."""
    m = re.match(r"0*(\d+)(/.+)", re.sub(r"\s", "", str(v or "")).upper())
    return m[1] + m[2] if m else ""


def nomor_ganda(data, nomor, lama=None):
    """Dua sub order tidak boleh memakai nomor sertifikat yang sama, baik dalam satu proses
    maupun dengan sub order lain di Riwayat (`lama`: {sub: nomor})."""
    semua = {s: _no_sert(n) for s, n in {**(lama or {}), **nomor}.items()}
    for sub, no_sert in nomor.items():
        no_sert = _no_sert(no_sert)
        lain = sorted(s for s, n in semua.items() if no_sert and n == no_sert and s != sub)
        if not lain:
            continue
        sebut = [s if s in nomor else f"{s} (Riwayat)" for s in lain]
        for b in data.get(sub, []):
            if b["no"] == 28:
                b.update(status=BEDA, catatan="; ".join(filter(None, [
                    b["catatan"], f"nomor sertifikat sama dengan sub order {', '.join(sebut)}"])))


def _sumber_lain(b):
    """True bila kesalahan temuan merah ada di kartu order, cerapan, atau surat keterangan,
    bukan di sertifikat (ditandai oranye)."""
    no = b["no"]
    if no >= 37 or no in (33, 34):
        return True
    kalimat = [x for x in b["catatan"].split("\n") if x]
    if kalimat and all(re.search(r"cerapan|paraf", x) and "sertifikat" not in x for x in kalimat):
        return True
    ko, cp, ks = b["ko"], b["cp"], b["ks"]
    if ks == "-":  # sertifikat tidak ikut dibandingkan
        return True
    if not ks or no in (2, 17, 21, 22, 23, 25, 26) or 28 <= no <= 32:
        return False
    lain = [v for v in (ko, cp) if v not in ("-", "")]
    if no in (15, 16):
        lengkap = _orang(ks)
        dukung = [all(any(_panggilan(n, t) for t in lengkap) for n in _orang(v)) for v in lain]
    else:
        norm = {6: _nama, 11: lambda v: tuple(_nominal(x) for x in rapi(v).split(" / "))}.get(no, _huruf)
        dukung = [norm(v) == norm(ks) for v in lain]
    # sertifikat didukung sumber lain, dan ada sumber yang berbeda
    return any(dukung) and not all(dukung)


def tandai_asal(data):
    """Temuan merah tetap dihitung sama; hanya penandanya yang dibedakan."""
    for baris in data.values():
        for b in baris:
            b.pop("asal", None)
            if b["status"] == BEDA and _sumber_lain(b):
                b["asal"] = "lain"


def _di_bsml(lokasi):
    s = kunci(lokasi)
    return bool(re.search(r"\bbsml\b|balai standardi[sz]asi metrologi legal", s)
                or (s.startswith("lab") and not re.search(r"\b(uml|upt|dinas)\b", s)))


def periksa(sub, ko, cp, ks):
    """Periksa satu sub order. `cp` atau `ks` boleh None; kartu order wajib ada."""
    order, _, urut = sub.rpartition(".")
    alat = ko["alat"].get(int(urut)) if order == ko["order"] else None
    if alat is None:
        return [_baris(1, BEDA, ko["order"], cp and cp["order"], ks and ks["order"],
                       f"Sub order {sub} tidak ada di kartu order.")]
    if ks is None:
        return [_baris(1, CEK, sub, cp and cp["order"], "", "Konsep sertifikat tidak diunggah.")]
    ada_cp = bool(cp and cp["jenis"])
    c = cp if ada_cp else {}
    dcp = lambda kol: c.get(kol, "") if ada_cp else None
    hasil = []
    tambah = hasil.append

    def dari_cp(no, fungsi):
        if ada_cp:
            tambah(fungsi())
        else:
            tambah(_baris(no, CEK, catatan="Cerapan belum diunggah atau templatnya belum ada."))

    nomor = [ks["order"]] + ([cp["order"]] if ada_cp else [])
    salah = [n for n in nomor if n and n != sub]
    kosong = [n for n, v in (("sertifikat", ks["order"]), ("cerapan", dcp("order"))) if v == ""]
    tambah(_baris(1, BEDA if salah else CEK if kosong else OK, sub, dcp("order"), ks["order"],
                  f"Seharusnya {sub}." if salah else
                  f"Nomor order di {' dan '.join(kosong)} tidak terbaca." if kosong else ""))

    kelas_ko = re.search(r"Kelas (\w+)", alat["nama"])
    kelas_ko = kelas_ko[1] if kelas_ko else ""
    tambah(_sama(2, ko["tgl_order"], None, ks["tgl_order"], norm=tanggal))
    ks = _pisah_alamat(ks, ko["alamat"])
    for no, kol in ((3, "pesanan"), (4, "pemilik"), (5, "alamat")):
        b = _sama(no, ko[kol], None, ks[kol])
        if no > 3 and b["status"] == BEDA and _huruf(ko[kol]) == _huruf(ks[kol]):
            b.update(status=CEK, catatan="Hanya beda tanda baca (koma/titik) atau spasi.")
        tambah(b)

    nama = _sama(6, _nama(alat["nama"]), _nama(c["nama"]) if ada_cp else None, ks["nama"], norm=_nama)
    nama.update(ko=alat["nama"], cp=c.get("nama", "-"))
    if nama["status"] == BEDA:
        # "Komparator" dan "Komparator Sidang": kemungkinan hanya disingkat
        isi = [_nama(v) for v in (alat["nama"], dcp("nama"), ks["nama"]) if v]
        if all(a in b or b in a for a in isi for b in isi):
            nama.update(status=CEK, catatan="Nama alat ditulis tidak lengkap di salah satu dokumen.")
    if nama["status"] == OK and any(_sebutan_lain(v) for v in (alat["nama"], dcp("nama"), ks["nama"]) if v):
        nama.update(status=CEK, catatan="Sebutan nama alat berbeda, dianggap alat yang sama.")
    if nama["status"] == OK and _nama(alat["nama"]) == "tongkat ukur" and len(
            {"duga" in kunci(v) for v in (alat["nama"], dcp("nama"), ks["nama"]) if v}) > 1:
        nama.update(status=CEK, catatan="Tongkat Duga Silinder dianggap sama dengan Tongkat Ukur.")
    # kartu order "Timbangan Kelas III m <= 100 kg": kelas dinilai di poin 7
    if (re.match(r"timbangan kelas [iv]+( m ?[≤<=].*)?$", kunci(alat["nama"]))
            and {_nama(v) for v in (dcp("nama"), ks["nama"]) if v} == {"timbangan elektronik"}):
        nama.update(status=OK, catatan="")
    # kartu order hanya menulis "Thermometer": jenisnya (Digital/Gelas) dilihat di wujud alat
    lain = {_nama(v) for v in (dcp("nama"), ks["nama"]) if v}
    if (re.match(r"th?ermometer(?!.*(gelas|digital|hygro))", kunci(alat["nama"])) and len(lain) == 1
            and lain <= {"termometer gelas", "termometer digital"}
            and ("daya baca" in kunci(alat["nama"]) or lain == {"termometer gelas"})):
        nama.update(status=CEK, catatan="Hanya beda keterangan jenis (Digital/Gelas). Cocokkan dengan wujud alat.")
    tambah(nama)
    kelas = ks["kelas"] or c.get("kelas", "") or kelas_ko or ""
    jenis = f"{_nama(ks['nama'])} {kunci(kelas)}"
    if kelas_ko or ks["kelas"] or c.get("kelas"):
        # Bejana/gelas ukur: kelas tidak muncul di kartu order.
        tambah(_sama(7, kelas_ko or None, dcp("kelas"), ks["kelas"]))
    else:
        tambah(_baris(7, NA))
    longgar = lambda v: re.sub(r"[\s\-/]", "", v).casefold()
    gabung = _seri_tergabung(alat, ks)
    asli_merek, alat = alat["merek"], {**alat, "merek": gabung["merek"]} if "/" in alat["merek"] else alat
    merek = _sama(8, alat["merek"], dcp("merek"), ks["merek"])
    if merek["status"] == BEDA and len({longgar(v) for v in (alat["merek"], dcp("merek"), ks["merek"]) if v is not None}) == 1:
        merek.update(status=CEK, catatan="Hanya beda spasi/tanda hubung.")
    if alat["merek"] != asli_merek and merek["status"] == OK:
        merek.update(status=CEK, ko=asli_merek, catatan=ULANG + "di kartu order model/tipe dan nomor seri tertulis di isian merek.")
    tambah(merek)
    anak = "anak timbangan" in _nama(alat["nama"])
    alat = {**alat, "merek": asli_merek}
    asli, alat = alat, _seri_tergabung(alat, ks)
    for no, kol in ((9, "model"), (10, "seri")):
        dari_ko = alat[kol]
        b = _sama(no, dari_ko, dcp(kol), ks[kol], norm=lambda v: re.sub(r" ?/ ?", "/", re.sub(r"( ?/ ?-)+$", "", kunci(v))))
        if b["status"] == BEDA:
            isi = [v for v in (dari_ko, dcp(kol), ks[kol]) if v is not None]
            if dari_ko == "-" and (not ada_cp or longgar(c[kol]) == longgar(ks[kol])):
                b.update(status=CEK, catatan="Di kartu order kosong (-), di dokumen lain terisi.")
            elif no == 9 and anak and dari_ko != "-" and all(v in ("-", "") for v in isi[1:]):
                b.update(status=CEK, catatan="Anak timbangan: model/tipe hanya tertulis di kartu order.")
            elif len({longgar(v) for v in isi}) == 1:
                b.update(status=CEK, catatan="Hanya beda spasi/tanda hubung.")
            elif no == 9 and _jenis_dari_nama(alat, isi[1:]):
                b.update(status=OK, catatan="Jenis (Digital/Analog/Vernier/Dial) sesuai nama alat di kartu order.")
            elif (no == 9 and re.search(r"stopwatch|jangka sorong|caliper", _nama(alat["nama"]))
                  and len({_tanpa_jenis(v) for v in isi}) == 1):
                b.update(status=CEK, catatan="Hanya beda keterangan jenis (Digital/Analog/Vernier/Dial). "
                                             "Cocokkan dengan wujud alat.")
        if no == 9:
            _cek_jenis(b, alat, [v for v in (dcp("model"), ks["model"]) if v is not None])
        if asli is not alat and b["status"] == OK and asli["merek"] != alat["merek"]:
            b.update(status=CEK, ko=asli[kol], catatan=f'{ULANG}di kartu order tertulis di isian merek.')
        elif asli is not alat and b["status"] == OK:
            b.update(status=CEK, ko=asli[kol], catatan=f'{ULANG}di kartu order nomor seri tergabung dengan '
                     f'model/tipe ("{asli["model"]}").')
        tambah(b)

    nom_ko = alat["nominal"]
    bagian = lambda v: [_tulisan(x).replace("°c", "c") for x in re.split(r" / ", rapi(v))]
    if _nama(alat["nama"]) == "jangka sorong":  # "0 - 300 mm" = kapasitas 300 mm
        dasar = bagian
        bagian = lambda v: [re.sub(r"^0(mm)?[-–]", "", x) for x in dasar(v)]
    isi = [bagian(v) for v in (nom_ko, dcp("nominal"), ks["nominal"]) if v]
    pendek = min(map(len, isi))
    b = _sama(11, nom_ko, dcp("nominal"), ks["nominal"], norm=lambda v: tuple(bagian(v)[:pendek]))
    if b["status"] == OK and len({len(x) for x in isi}) > 1:
        b["catatan"] = "Hanya bagian yang ada di semua dokumen dibandingkan."
    if (b["status"] == BEDA and re.search(r"th?ermo", _nama(alat["nama"]))
            and len({_tulisan_suhu(v) for v in (nom_ko, dcp("nominal"), ks["nominal"]) if v}) == 1):
        b.update(status=CEK, catatan="Hanya beda penulisan (derajat, tanda baca, atau spasi).")
    tambah(b)

    titik = []
    if ada_cp:
        _, _, banding, satuan = JENIS[c["jenis"]]
        titik = banding(c, ks)
    jml = alat["jumlah"]
    n_cp = c.get("jumlah_titik")
    if jml == "1":
        tambah(_baris(12, OK if n_cp in (None, 1) else BEDA, jml, str(n_cp or "")))
    else:
        set_ = c.get("jenis") in ("anak_timbangan", "bidur", "bourje")  # jumlah di sertifikat bisa dihitung
        n_ks = c.get("jumlah_ks", sum(t[0] == "N" and t[3] is not None for t in titik)) if set_ else None
        ok = n_cp == int(jml) == n_ks
        tambah(_baris(12, OK if ok else CEK, jml, str(n_cp or ""), str(n_ks or ""),
                      "" if ok else "Cek kelengkapan set."))
    ganda, hilang = c.get("seri_ganda"), c.get("seri_hilang")
    if ganda or hilang:
        daftar = lambda x: ", ".join(map(str, x[:10])) + (f" (dan {len(x) - 10} lainnya)" if len(x) > 10 else "")
        b12 = hasil[-1]
        b12.update(status=CEK if b12["status"] == OK else b12["status"], catatan="\n".join(filter(None, [
            b12["catatan"], ganda and f"Nomor seri muncul lebih dari sekali: {daftar(ganda)}.",
            hilang and f"Nomor seri dalam rentang yang tidak ada di cerapan: {daftar(hilang)}."])))

    bahan = c.get("bahan", "")
    if not ks["bahan"] and (not bahan or anak):  # sertifikat anak timbangan tidak mencantumkan bahan
        tambah(_baris(13, NA, cp=bahan))
    else:
        a, z = kunci(bahan), kunci(ks["bahan"])
        ok = bool(a and z) and (a == z or z in a.split("/"))
        tambah(_baris(13, OK if ok else CEK, cp=bahan, ks=ks["bahan"],
                      catatan="" if ok else "Bahan tidak sama atau tidak dicantumkan."))
    if not ks["koef"]:
        tambah(_baris(14, NA, cp=c.get("koef", "")))
    else:
        nilai = lambda v: float(v.replace(",", ".")) if re.fullmatch(r"[\d.,]+(E-?\d+)?", v) else None
        a, z = nilai(c.get("koef", "")), nilai(ks["koef"])
        ok = a is not None and z is not None and abs(a - z) < 1e-12
        tambah(_baris(14, OK if ok else BEDA if ada_cp else CEK, cp=c.get("koef", ""), ks=ks["koef"],
                      catatan="" if ok else "Koefisien muai tidak sama."))

    def tak_terbaca(no, peran, ko_, ks_="-"):
        return _baris(no, CEK, ko_, "-", ks_, f"Nama {peran} di cerapan tidak terbaca. Cek cerapannya.")

    def petugas():
        if not _orang(c["teknisi"]) and all(any(_panggilan(n, t) for t in _orang(ks["teknisi"]))
                                            for n in _orang(alat["teknisi"])):
            return tak_terbaca(15, "teknisi", " / ".join(alat["teknisi"]), ks["teknisi"])
        ok = bool(c["teknisi"]) and _orang_sama(_orang(c["teknisi"]), _orang(ks["teknisi"]))
        lengkap = _orang(ks["teknisi"])  # sertifikat menjadi acuan
        ok = ok and all(any(_panggilan(n, t) for t in lengkap) for n in _orang(alat["teknisi"]))
        return _baris(15, OK if ok else BEDA, " / ".join(alat["teknisi"]),
                      " / ".join(c["teknisi"]), ks["teknisi"], "" if ok else "Nama teknisi tidak cocok.")
    dari_cp(15, petugas)

    def penyelia():
        if not _orang(c["penyelia"]):
            return tak_terbaca(16, "penyelia", alat["penyelia"])
        ok = all(any(_panggilan(n, t) for t in _orang(c["penyelia"])) for n in _orang(alat["penyelia"]))
        ok = ok and bool(_orang(c["penyelia"]))
        return _baris(16, OK if ok else BEDA, alat["penyelia"], c["penyelia"],
                      catatan="" if ok else "Nama penyelia tidak cocok.")
    dari_cp(16, penyelia)

    tgl = tanggal(ks["tanggal"])
    # acuan tahun = nomor order (26.xxx = 2026), walau tanggal pengujian salah ketik tahunnya
    tgl_acuan = _pada_tahun(tgl, _tahun_order(sub))

    def tanggal_uji():
        # cerapan boleh menulis hari/bulan atau bulan/hari
        ok = tgl is not None and tgl in kandidat(c["tanggal"])
        return _baris(17, OK if ok else BEDA, cp=c["tanggal"], ks=ks["tanggal"],
                      catatan="" if ok else "Tanggal tidak sama.")
    dari_cp(17, tanggal_uji)

    di_lab = kunci(ks["lokasi"]).startswith("lab")

    def lokasi():
        inti = lambda v: re.sub(r" *(regional )?\bii\b", "", _lokasi(v)).strip()
        a, z = inti(c["lokasi"]), inti(ks["lokasi"])
        if not a:
            return _baris(18, CEK, cp=c["lokasi"], ks=ks["lokasi"], catatan="Lokasi tidak diisi di cerapan.")
        status = OK if a == z and a else CEK if a and (a in z or z in a) else BEDA
        if status == OK and bool(re.search(r"\bii\b", kunci(c["lokasi"]))) != bool(re.search(r"\bii\b", kunci(ks["lokasi"]))):
            status = CEK
        cat = "" if status == OK else "Penulisan lokasi tidak sama."
        # A = laboratorium BSML, B = di luar BSML, C = alat milik BSML diuji di BSML
        kode = (ks["pesanan"] or ko["pesanan"])[:1].upper()
        if kode in ("A", "B", "C"):
            cp_bsml, ks_bsml, harus = _di_bsml(c["lokasi"]), _di_bsml(ks["lokasi"]), kode != "B"
            arti = f"No. pesanan {kode} (pengujian di {'' if harus else 'luar '}BSML)"
            if cp_bsml != ks_bsml:
                status = BEDA
                peran = "cerapan" if cp_bsml != harus else "sertifikat"
                cat = f"{arti}, tetapi {peran} menulis lokasi {'di luar ' if harus else ''}BSML."
            elif cp_bsml != harus and status != BEDA:
                status, cat = CEK, f"{arti}, tetapi lokasi tertulis {'di luar ' if harus else 'di '}BSML."
        return _baris(18, status, cp=c["lokasi"], ks=ks["lokasi"], catatan=cat)
    dari_cp(18, lokasi)

    for no, kol in ((19, "suhu"), (20, "lembap")):
        def kondisi(no=no, kol=kol):
            if not di_lab:
                ok = kunci(ks[kol]) == "ambient"
                return _baris(no, OK if ok else BEDA, cp=c[kol], ks=ks[kol],
                              catatan="" if ok else "Di luar laboratorium seharusnya ambient.")
            if not c[kol] or not ks[kol]:
                return _baris(no, CEK, cp=c[kol], ks=ks[kol], catatan="Data tidak terbaca.")
            return _sama(no, None, c[kol], ks[kol], norm=lambda v: tuple(semua_angka(v)))
        dari_cp(no, kondisi)

    tahun = masa_berlaku(_nama(ks["nama"]), kelas)
    if tahun is None:
        tambah(_baris(21, CEK, ks=ks["berlaku"], catatan="Alat/kelas ini belum ada di menu Daftar Alat."))
    elif tahun == 0 or not tgl_acuan:
        tambah(_baris(21, OK if tahun == 0 and not ks["berlaku"] else CEK, ks=ks["berlaku"]))
    else:
        harus = _pada_tahun(tgl_acuan, tgl_acuan.year + tahun)
        ok = tanggal(ks["berlaku"]) == harus
        tambah(_baris(21, OK if ok else BEDA, ks=ks["berlaku"],
                      catatan="" if ok else f"Seharusnya {tulis_tanggal(harus)} (tahun order {tgl_acuan.year} + {tahun} tahun)."))

    def standar():
        teks_ks = kunci(ks["standar"])
        ada = lambda x, t: bool(re.search(rf"(?<!\w){re.escape(kunci(x))}(?![\w-])", t))
        kurang = [x for x in c["standar_id"] if not x or not ada(x, teks_ks)]
        sumber = kunci(c["standar"] + " " + c["teks"])
        seri_ks = re.findall(r"(?:NS[:.]?|Seri:?)\s*([\w.\-]*\d[\w\-]*)", ks["standar"])
        for daftar in re.findall(r"NS:\s*([\d, ]+)", ks["standar"]):
            seri_ks += re.findall(r"\d+", daftar)
        asing = sorted({x.rstrip(".") for x in seri_ks if kunci(x.rstrip(".")) not in sumber})
        kelas_ks = re.search(r"Kelas ([EFM]) ?(\d)", ks["standar"])
        kelas_beda = c.get("standar_kelas") and kelas_ks and c["standar_kelas"] != kelas_ks[1] + kelas_ks[2]
        tanpa_seri = c.get("standar_tanpa_seri")
        if tanpa_seri:  # form cerapan ini tidak punya nomor seri standar: tidak bisa dicocokkan
            asing = []
        status = BEDA if asing or kelas_beda else CEK if kurang or not c["standar_id"] else OK
        cat = []
        if asing:
            cat.append("di sertifikat tetapi tidak ada di cerapan: " + ", ".join(asing))
        if kelas_beda:
            cat.append("kelas standar berbeda")
        if kurang:
            cat.append("tidak disebut di sertifikat: " + ", ".join(kurang))
        if not c["standar_id"]:
            cat.append("nomor seri standar tidak dicantumkan di cerapan" if tanpa_seri
                       else "standar di cerapan tidak terbaca")
        return _baris(22, status, cp=c["standar"], ks=ks["standar"], catatan="; ".join(cat))
    dari_cp(22, standar)

    def metode():
        pola = (r"R ?111-1|R ?76-1|G ?08|NPL|960-12|PK\.W-01|B ?7516|IK\.04-\d\d|cg-19|E ?2488|P-02|904/SPK|"
                r"(?:Nomor|No\.?) ?\d+|\b(?:19|20)\d\d\b")

        def inti(v):
            v = re.sub(r"Euramet Calibration Guide No\. 19|cg ?- ?19", "cg-19", v)
            return {re.sub(r"Nomor|No\.?|\s", "", x) for x in re.findall(pola, v)}
        kurang = inti(c["metode"]) - inti(ks["metode"])
        typo = _typo(ks["metode"])
        status = BEDA if kurang else CEK if typo or not inti(c["metode"]) else OK
        cat = "; ".join(([f"di cerapan tetapi tidak di sertifikat: {', '.join(sorted(kurang))}"] if kurang else []) + typo)
        return _baris(23, status, cp=c["metode"], ks=ks["metode"], catatan=cat)
    dari_cp(23, metode)

    def telusur():
        if not c["telusur"]:
            return _baris(24, CEK, ks=ks["telusur"], catatan="Telusuran tidak dicantumkan di cerapan.")
        lembaga = [x for x in re.split(r"(?:^| )\d\. ", re.sub(r"^.*?melalui ", "", c["telusur"])) if x.strip()]
        di_ks = _panjang(ks["telusur"]).replace(" ", "")
        ok = bool(lembaga) and all(_panjang(x).replace(" ", "") in di_ks for x in lembaga)
        return _baris(24, OK if ok else BEDA, cp=c["telusur"], ks=ks["telusur"],
                      catatan="" if ok else "Lembaga telusuran berbeda.")
    dari_cp(24, telusur)

    dari_cp(25, lambda: _hasil(titik, "N", 25, satuan, ks))
    dari_cp(26, lambda: _hasil(titik, "U", 26, satuan, ks))
    if ada_cp and titik:
        b25 = hasil[-2]
        b25["tabel"] = tabel_hasil(c["jenis"], titik, _status_titik, c.get("kelas_titik"))
        salah = _kelas_berulang(b25["tabel"])
        if salah:
            b25.update(status=BEDA, catatan="\n".join(filter(None, [b25["catatan"], *salah])))
    if ada_cp and c.get("terlewat"):
        b25 = next(b for b in hasil if b["no"] == 25)
        b25.update(status=CEK if b25["status"] == OK else b25["status"], catatan="\n".join(filter(None, [
            b25["catatan"], f"Validasi ulang: {c['terlewat']}. Periksa baris yang belum terbaca."])))

    def faktor_k():
        ok = ks["k"] == "2" and c["k"] <= {"2"}
        return _baris(27, OK if ok else BEDA, cp=", ".join(c["k"]), ks=ks["k"],
                      catatan="" if ok else "Faktor cakupan bukan 2.")
    dari_cp(27, faktor_k)

    ttd = tanggal(ks["tgl_ttd"])
    masalah = []
    m = re.fullmatch(r"(\d*)/PKTN\.4\.2/025/(IN|EX)/(\d\d)/(\d{4})", ks["no_sert"])
    if not m:
        masalah.append("format nomor salah")
    else:
        harus = "IN" if "balai standardisasi metrologi legal regional ii" in kunci(ks["pemilik"]) else "EX"
        if m[2] != harus:
            masalah.append(f"kode seharusnya {harus}")
        if ttd and int(m[3]) != ttd.month:  # tahunnya dicocokkan dengan nomor order
            masalah.append("bulan tidak sesuai tanggal tanda tangan")
    if ks["no_sert"] != ks["no_sert_h2"]:
        masalah.append("nomor halaman 1 dan 2 berbeda")
    tambah(_baris(28, BEDA if masalah else OK, ks=ks["no_sert"], catatan="; ".join(masalah)))

    if not ks["tgl_ttd"]:
        tambah(_baris(29, NA, catatan="Belum ditandatangani."))
    else:
        ok = bool(ttd and tgl_acuan and ttd >= tgl_acuan and ttd.year == tgl_acuan.year
                  and ttd.month - tgl_acuan.month <= 1)
        tambah(_baris(29, OK if ok else BEDA, ks=ks["tgl_ttd"],
                      catatan="" if ok else f"Tidak wajar terhadap tanggal verifikasi {tulis_tanggal(tgl_acuan)}."))

    wajib = bool(re.search(PAKAI_KAN, jenis))
    if re.match(r"timbangan", jenis):
        wajib = "balai standardisasi metrologi legal regional ii" in kunci(ks["pemilik"])
    if not re.match(r"lab", kunci(ks["lokasi"])) or "ambient" in kunci(ks["suhu"] + ks["lembap"]):
        wajib = False
    if "bejana" in jenis and "spbu" in kunci(ks["pemilik"]):
        wajib = False
    if cp and re.search(r"tidak (menggunakan|pakai) logo kan", kunci(cp["teks"])):
        wajib = False
    ok = wajib == ks["logo_kan"]
    ada = "ada" if ks["logo_kan"] else "tidak ada"
    tambah(_baris(30, OK if ok else BEDA, ks=ada,
                  catatan="" if ok else f"Logo KAN seharusnya {'ada' if wajib else 'tidak ada'}."))
    tambah(_baris(31, BEDA if ks["merah"] else OK, ks="; ".join(ks["merah"]) or "tidak ada",
                  catatan="Masih ada huruf merah." if ks["merah"] else ""))
    tambah(_ejaan(ko, c if ada_cp else {}, ks))
    if ada_cp:
        hasil += _pengesahan(c, tgl)
    else:
        hasil += [_baris(no, CEK, catatan="Cerapan belum diunggah atau templatnya belum ada.") for no in (33, 34, 35)]
    def versi():
        sesuai, catatan = cek_versi(c["jenis"], c.get("versi", []))
        return _baris(36, OK if sesuai else CEK, cp=", ".join(f"ver {v}" for v in c.get("versi", [])),
                      catatan=catatan)
    dari_cp(36, versi)
    _cek_tahun(hasil, sub, c if ada_cp else {}, ks)
    return hasil


def _ejaan(ko, c, ks):
    """32: kata di sertifikat dan cerapan dicocokkan dengan kosakata dokumen yang pernah ada."""
    teks_ks = ks.get("teks_eja") or ks["teks"]
    # nama penanda tangan: baris tepat di atas NIP
    nama = [re.findall(r"(.*)\n\s*NIP\b", teks_ks), ko, ks.get("alamat"), ks.get("pemilik"), ks.get("merek"), ks.get("model"), ks.get("seri"), ks.get("teknisi"),
            c.get("teknisi"), c.get("penyelia"), c.get("merek"), c.get("model")]
    boleh = ejaan.kata_dari(json.dumps(nama, default=str, ensure_ascii=False))
    pesan, sisi = [], {}
    for kunci_sisi, sumber, teks, lengkap in (("ks", "sertifikat", teks_ks, True),
                                              ("cp", "cerapan", c.get("teks", ""), False)):
        # dua sel cerapan yang menempel saat dibaca, bukan salah ketik
        teks = re.sub(r"(Ketelusuran)(?=SI\b)|(repeatability)(?=at\b)", r"\g<0> ", teks, flags=re.I)
        baku = [(k, ejaan.TIDAK_BAKU[k]) for k in sorted(ejaan.kata_dari(teks) & set(ejaan.TIDAK_BAKU))]
        lain = [x for x in ejaan.periksa(teks, boleh | set(ejaan.TIDAK_BAKU), lengkap)]
        sisi[kunci_sisi] = ", ".join(k for k, _ in baku + lain)
        for pola, benar in ejaan.FRASA.items():
            baku += [(m[0].casefold(), benar) for m in re.finditer(pola, teks, re.I)][:1]
        sisi[kunci_sisi] = ", ".join(k for k, _ in baku + lain)
        pesan += [f"{sumber}: '{k}' seharusnya '{s}'" for k, s in baku]
        pesan += [f"{sumber}: '{k}' mungkin maksudnya '{s}'" for k, s in lain]
    return _baris(32, CEK if pesan else OK, cp=sisi["cp"], ks=sisi["ks"] or "tidak ada",
                  catatan="\n".join(pesan))


def _cek_tahun(hasil, sub, c, ks):
    """Semua tanggal dan nomor sertifikat harus setahun dengan nomor order (26.xxx = 2026)."""
    order = re.match(r"V?(\d\d)\.\d{3}", sub)
    if not order:
        return
    tahun = 2000 + int(order[1])
    paraf = [(f"tanggal paraf {o['peran']}", o["tanggal"])
             for blok in c.get("pengesahan") or [] for o in blok["orang"]]
    nomor = lambda v: (re.search(r"/(\d{4})$", v or "") or [None, None])[1]
    periksa_di = {
        17: [("tanggal verifikasi di sertifikat", ks["tanggal"]), ("tanggal pengujian di cerapan", c.get("tanggal"))],
        28: [("nomor sertifikat halaman 1", ks["no_sert"]), ("nomor sertifikat halaman 2", ks["no_sert_h2"])],
        29: [("tanggal tanda tangan sertifikat", ks["tgl_ttd"])],
        35: [("tanggal pengujian", c.get("tanggal")), *paraf],
    }
    for b in hasil:
        salah = []
        for label, isi in periksa_di.get(b["no"], []):
            if b["no"] == 28:
                ada = [int(nomor(isi))] if nomor(isi) else []
            else:
                ada = [d.year for d in kandidat(isi)]
            if ada and tahun not in ada:
                salah.append(f"Tahun {ada[0]} pada {label} tidak sesuai tahun order ({tahun}).")
        if salah:
            lama = "" if b["status"] == OK or b["no"] == 29 or "belum diunggah" in b["catatan"] else b["catatan"]
            b.update(status=BEDA, catatan="\n".join(dict.fromkeys(filter(None, [lama, *salah]))))
            if b["no"] == 17:
                b.update(ks=b["ks"] or ks["tanggal"])


def _pengesahan(c, acuan):
    """33-34: ada paraf di dekat nama. 35: uji <= paraf penguji <= paraf penyelia."""
    blok = c.get("pengesahan") or []
    if not blok:
        return [_baris(no, CEK, catatan="Blok nama dan paraf tidak ditemukan. Cek manual.") for no in (33, 34, 35)]
    banyak = len(blok) > 1
    hal = lambda b: f" (hal. {b['hal']})" if banyak else ""
    hasil = []
    for no, peran in ((33, "penguji"), (34, "penyelia")):
        orang = [(b, o) for b in blok for o in b["orang"] if o["peran"] == peran]
        kosong = [o["nama"] + hal(b) for b, o in orang if o["ketemu"] and not o["paraf"]]
        hilang = [o["nama"] + hal(b) for b, o in orang if not o["ketemu"]]
        status = BEDA if kosong else CEK if hilang or not orang else OK
        cat = []
        if kosong:
            cat.append("tidak ada paraf: " + "; ".join(kosong))
        if hilang or not orang:
            cat.append("nama tidak ditemukan: " + ("; ".join(hilang) or peran))
        ada = "; ".join(f"{o['nama']}: {'ada' if o['paraf'] else 'tidak ada'}{hal(b)}" for b, o in orang)
        hasil.append(_baris(no, status, cp=ada, catatan=". ".join(cat)))

    salah, ragu, tampil = [], [], []
    uji = kandidat(c["tanggal"])
    for b in blok:
        penyelia = next((o["tanggal"] for o in b["orang"] if o["peran"] == "penyelia"), "")
        for o in [o for o in b["orang"] if o["peran"] == "penguji"] or [{"tanggal": ""}]:
            tiga = [c["tanggal"], o["tanggal"], penyelia]
            isi = [kandidat(t) for t in tiga]
            naik, dipilih = urutan(uji, isi[1], isi[2], acuan)
            tulis = " → ".join(tulis_tanggal(d) if d else "?" for d in dipilih)
            tampil.append(tulis + hal(b))
            kurang = [n for n, k in zip(("pengujian", "paraf penguji", "paraf penyelia"), isi) if not k]
            if not naik:
                salah.append(f"urutan salah: {' → '.join(t or '?' for t in tiga)}{hal(b)}")
            elif kurang:
                ragu.append(f"tanggal {', '.join(kurang)} tidak terbaca{hal(b)}")
            elif (dipilih[2] - dipilih[0]).days > 31:
                ragu.append(f"jarak pengujian ke paraf penyelia lebih dari 31 hari{hal(b)}")
    unik = lambda d: "; ".join(dict.fromkeys(d))
    hasil.append(_baris(35, BEDA if salah else CEK if ragu else OK, cp=unik(tampil),
                        catatan=unik(salah + ragu)))
    return hasil


def _status_titik(a, b):
    """"" sesuai, "CEK" angka dipotong bukan dibulatkan, "BEDA" tidak sesuai."""
    z = angka(b.replace("±", "")) if b else None
    d = re.search(r"[.,](\d+)", b or "")
    batas = .5 * 10 ** -(len(d[1]) if d else 0)
    # cocok bila sama setelah dibulatkan ke jumlah desimal sertifikat
    if a is not None and z is not None and abs(a - z) <= batas * (1 + 1e-6):
        return ""
    dipotong = a is not None and z is not None and d and abs(z) <= abs(a) < abs(z) + 2 * batas and a * z >= 0
    return "CEK" if dipotong else "BEDA"


def _kelas_berulang(tabel):
    """Ketidakcocokan kelas yang sama cukup ditulis satu kali."""
    sama = {}
    for r in tabel:
        if r["s_kelas"]:
            sama.setdefault((r["kelas_cp"], r["kelas_ks"]), []).append(r["titik"])
    return [f"Kelas cerapan {a}, sedangkan sertifikat {b} "
            f"({', '.join(t) if len(t) <= 4 else f'{len(t)} titik'})" for (a, b), t in sama.items()]


def _hasil(titik, jenis, no, satuan, ks):
    """25: nilai hasil uji, 26: ketidakpastian. Catatan hanya memuat yang tidak sesuai."""
    # titik yang tidak diuji: kosong di cerapan dan "-" di sertifikat
    daftar = [t for t in titik if t[0] == jenis and not (t[2] is None and str(t[3] or "").strip() in ("", "-"))]
    if not daftar:
        return _baris(no, CEK, catatan="Tabel hasil tidak terbaca. Periksa manual.")
    beda, potong = [], []
    for _, label, a, b in daftar:
        status = _status_titik(a, b)
        if status:
            pesan = f"{label}: cerapan {angka_teks(a)}, sertifikat {b or '-'}"
            (potong if status == "CEK" else beda).append(pesan)
    # satuan lain yang sebesaran boleh (angkanya sudah dikonversi)
    besaran = SATUAN.get(satuan.casefold(), ("",))[0]
    boleh = "|".join([s for s, v in SATUAN.items() if v[0] == besaran] or [satuan])
    if not re.search(rf"(?i)\(\s*(?:{boleh})\s*\)", rapi(ks["teks"])):
        beda.append(f"satuan ({satuan}) tidak ada di tabel")
    cp = "; ".join(f"{t[1]}: {angka_teks(t[2])}" for t in daftar if t[2] is not None)
    sert = "; ".join(f"{t[1]}: {t[3]}" for t in daftar if t[3] is not None)
    catatan = "\n".join(beda)
    if potong:
        catatan += ("\n" if beda else "") + "Angka dipotong, bukan dibulatkan:\n" + "\n".join(potong)
    return _baris(no, BEDA if beda else CEK if potong else OK, cp=cp, ks=sert, catatan=catatan)
