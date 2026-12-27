"""Konsep surat keterangan (alat rusak/batal).

Surat tidak mencantumkan pemilik dan alamat. Yang diperiksa: nomor order, identitas alat
(dicocokkan dengan kartu order dan cerapan), hasil pengujian, tanggal/nomor surat, dan ejaan.
"""
import re

import pdfplumber

from . import ejaan
from .tanggal_bebas import kandidat
from .util import minus, rapi, SUB as POLA_SUB


class Surat(str):
    """Teks surat (seperti str biasa) beserta tabel hasilnya."""
    tabel = ()


def baca(f):
    if hasattr(f, "seek"):
        f.seek(0)
    with pdfplumber.open(f) as pdf:
        s = Surat(rapi(" ".join(h.extract_text() or "" for h in pdf.pages)))
        s.tabel = [t for h in pdf.pages for t in h.extract_tables()]
    return s


def _inti(s):
    return re.sub(r"[^0-9a-z]", "", (s or "").casefold())


def _angka(s):
    s = minus(str(s)).replace("±", "").replace(" ", "").replace(",", ".")
    try:
        return float(s)
    except ValueError:
        return None


def _bilangan(s):
    return {float(x.replace(",", ".")) for x in re.findall(r"\d+(?:[.,]\d+)?", s or "")}


def _isian(teks, label):
    """Isi "Label : ..." di surat, sampai label atau kalimat berikutnya."""
    m = re.search(rf"(?i)\b{label}\s*:\s*(.*?)(?=\s+(?:No\. Order|Mer[ek]k?\s*:|No\. Seri|Kapasitas\s*:|Daya [Bb]aca\s*:|"
                  r"tidak dapat)|$)", teks)
    return m[1].strip() if m else ""


def _identitas(teks):
    seri = _isian(teks, r"No\. Seri") or (re.search(r"(?i)Nomor Seri\s+(.+?)(?=,| dengan| sebagai|$)", teks) or ["", ""])[1]
    merek = _isian(teks, r"Mer(?:e)?k") or (re.search(r"(?i)\b(?:bermerek|dengan merek)\s+(.+?)(?= dengan| dan |,|$)", teks)
                                             or ["", ""])[1]
    nama = re.search(r"(?i)diberitahukan bahwa\s+(.+?)\s+(?:dengan|sebagai)\b", teks)
    return {"nama": nama[1] if nama else "", "merek": merek.strip(), "seri": seri.strip(" ."),
            "kapasitas": _isian(teks, "Kapasitas"), "daya": _isian(teks, "Daya [Bb]aca")}


def _titik_tabel(tabel):
    """Baris "0 - N | koreksi | U | hasil" -> {N: (koreksi, memenuhi)}."""
    hasil = {}
    for t in tabel:
        for b in t:
            isi = [rapi((c or "").replace("\n", " ")) for c in b]
            m = isi and re.match(r"0 ?- ?(\d+)$", isi[0])
            if m and len(isi) >= 4:
                hasil[int(m[1])] = (_angka(isi[1]), "tidak" not in isi[3].casefold())
    return hasil


def _titik_cerapan(teks):
    pola = r"(?m)^(\d+)mm .*?(-?\d+[.,]\d\d)mm (?:mm )?maksimal [\d.,]+ ?mm (OK|FAIL)"
    return {int(n): (_angka(k), h == "OK") for n, k, h in re.findall(pola, teks)}


def _hasil_panjang(sk, cp_teks):
    """(salah, tampil_cp, tampil_sk) untuk tongkat ukur / komparator."""
    ks, cp = _titik_tabel(sk.tabel), _titik_cerapan(cp_teks)
    if not ks or not cp:
        return None
    salah = []
    for n in sorted(set(ks) | set(cp)):
        a, b = cp.get(n), ks.get(n)
        if a is None or b is None:
            salah.append(f"0 - {n} mm hanya ada di {'surat' if a is None else 'cerapan'}.")
        elif abs(a[0] - (b[0] if b[0] is not None else 1e9)) > 1e-9:
            salah.append(f"0 - {n} mm koreksi: cerapan {a[0]:g}, surat {b[0]}.")
        elif a[1] != b[1]:
            salah.append(f"0 - {n} mm: cerapan {'OK' if a[1] else 'FAIL'}, surat {'Memenuhi' if b[1] else 'Tidak Memenuhi'}.")
    # titik gagal yang disebut dalam kalimat harus sama dengan yang gagal di tabel
    gagal = {n for n, v in cp.items() if not v[1]}
    kalimat = re.search(r"(?i)pengujian di(?: titik)?\s+(.+?)\s+keluar", sk)
    if kalimat:
        sebut = [int(x) for x in re.findall(r"(\d+)\s*mm", kalimat[1])]
        if re.search(r"(?i)sampai|s\.?d\.?", kalimat[1]) and len(sebut) == 2:
            sebut = [n for n in cp if sebut[0] <= n <= sebut[1]]
        if set(sebut) != gagal:
            def daftar(s):  # titik berurutan diringkas: "1000 s.d. 4000 mm"
                urut = sorted(s)
                if len(urut) > 3 and urut == [n for n in sorted(cp) if urut[0] <= n <= urut[-1]]:
                    return f"{urut[0]} s.d. {urut[-1]} mm"
                return ", ".join(map(str, urut)) + " mm"
            salah.append(f"Kalimat menyebut titik gagal {daftar(set(sebut))}; yang FAIL di cerapan {daftar(gagal)}.")
    return salah, f"{len(cp)} titik, FAIL {len(gagal)}", f"{len(ks)} titik, Tidak Memenuhi {sum(not v[1] for v in ks.values())}"


def _hasil_massa(sk, cp_teks):
    """(salah, tampil_cp, tampil_sk) untuk anak timbangan: koreksi (mg) = massa konvensional - nominal."""
    ks = {}
    for t in sk.tabel:
        for b in t:
            isi = [rapi(c or "") for c in b]
            if len(isi) >= 3 and re.match(r"\d+\.?$", isi[0]) and _angka(isi[1]) is not None:
                ks[_angka(isi[1])] = isi[2]
    gagal = {}
    for baris in cp_teks.splitlines():
        m = re.match(r"([\d.]+)\*? .*?(\d+\.\d+) ?(?:RUSA\w*|\w\d)? FAIL\b", baris)
        if m:
            nominal = float(m[1])
            gagal[round(nominal * 1000, 6)] = (float(m[2]) - nominal) * 1000
    if not ks or not gagal:
        return None
    salah = []
    for n in sorted(set(ks) | set(gagal)):
        if n not in ks:
            salah.append(f"{n:g} mg FAIL di cerapan tetapi tidak ada di surat.")
        elif n not in gagal:
            salah.append(f"{n:g} mg ada di surat tetapi tidak FAIL di cerapan.")
        else:
            desimal = len(re.split(r"[.,]", ks[n])[-1])
            if round(gagal[n], desimal) != round(_angka(ks[n]) or 1e9, desimal):
                salah.append(f"{n:g} mg koreksi: cerapan {gagal[n]:.{desimal}f}, surat {ks[n]}.")
    return salah, f"{len(gagal)} titik FAIL", f"{len(ks)} titik"


def _tanggal_nomor(sub, teks, cp):
    """(status, tampil_cp, tampil_sk, catatan)"""
    from .aturan import BEDA, CEK, OK
    salah, ragu = [], []
    nomor = re.search(r"NOMOR\s+\S*?/KET/(\d\d)/(\d{4})", teks)
    tgl = re.search(r"\b([A-Z][a-z]+), (\d{1,2} [A-Z][a-z]+ \d{4})", teks)
    hari = kandidat(tgl[2]) if tgl else []
    uji = kandidat(cp.get("tanggal") or "") if cp else []
    tahun = 2000 + int(re.match(r"V?(\d\d)", sub)[1])
    if not nomor:
        ragu.append("Nomor surat tidak terbaca.")
    if not hari:
        ragu.append("Tanggal surat tidak terbaca.")
    else:
        d = hari[0]
        if d.year != tahun:
            salah.append(f"Tahun tanggal surat ({d.year}) tidak sesuai tahun order ({tahun}).")
        if nomor and (int(nomor[1]), int(nomor[2])) != (d.month, d.year):
            salah.append(f"Bulan/tahun di nomor surat ({nomor[1]}/{nomor[2]}) tidak sama dengan tanggal surat.")
        if uji and d < min(uji):
            salah.append("Tanggal surat lebih awal daripada tanggal pengujian di cerapan.")
        if tgl[1] != "Bantul":
            ragu.append(f"Tempat tanda tangan tertulis '{tgl[1]}', surat lain memakai 'Bantul'.")
    if nomor and int(nomor[2]) != tahun:
        salah.append(f"Tahun nomor surat ({nomor[2]}) tidak sesuai tahun order ({tahun}).")
    return (BEDA if salah else CEK if ragu else OK, (cp or {}).get("tanggal", ""),
            tgl[0] if tgl else "", " ".join(salah + ragu))


def periksa(sub, ko, daftar, cp=None):
    """`daftar` = [(nama_file, Surat)] untuk satu sub order. Mengembalikan baris laporan."""
    from .aturan import BEDA, CEK, NA, OK, _baris
    order, _, urut = sub.rpartition(".")
    alat = ko["alat"].get(int(urut)) if order == ko["order"] else None
    cp_teks = (cp or {}).get("teks", "")
    hasil = []
    for nama, teks in daftar:
        ket = f"{nama}: " if len(daftar) > 1 else ""
        if not hasattr(teks, "tabel"):
            teks = Surat(teks)

        def tambah(no, status, ko_="-", cp_="-", ks="-", catatan=""):
            hasil.append(_baris(no, status, ko_, cp_, ks, ket + catatan if catatan else ""))

        nomor = set(re.findall(POLA_SUB, teks))
        status = OK if sub in nomor else BEDA if nomor else CEK
        cat = "" if status == OK else (f"tertulis {', '.join(sorted(nomor))}" if nomor else "nomor sub order tidak ditemukan")
        if alat is None:
            status, cat = BEDA, f"sub order {sub} tidak ada di kartu order. " + cat
        tambah(36, status, sub if alat else "", (cp or {}).get("order", "-"), ", ".join(sorted(nomor)), cat)
        tambah(37, NA, catatan="")
        tambah(38, NA, catatan="")

        isi = _identitas(teks)
        a = alat or {}
        # nama: cukup satu kata pokok yang sama (kartu order boleh memakai sebutan pendek)
        pokok = lambda s: {w for w in re.findall(r"[a-z]{4,}", (s or "").casefold()) if w not in ("ukur", "kelas")}
        acuan_nama = pokok(a.get("nama")) | pokok((cp or {}).get("nama"))
        sama = bool(pokok(isi["nama"]) & acuan_nama) or (not acuan_nama and bool(isi["nama"]))
        tambah(39, OK if sama else CEK, a.get("nama", "-"), (cp or {}).get("nama", "-"), isi["nama"],
               "" if sama else "nama alat berbeda atau tidak terbaca.")

        nomor_cp = re.search(r"No\. Seri(?: / Identitas)? :? ?([\w./-]*\d[\w./-]*)", cp_teks)
        for no, kol, judul in ((40, "merek", "Merek"), (41, "seri", "Nomor seri")):
            sk_nilai, ko_nilai, cp_nilai = isi[kol], a.get(kol, ""), (cp or {}).get(kol, "")
            if kol == "seri" and not cp_nilai and nomor_cp:
                cp_nilai = nomor_cp[1]
            ada = [v for v in (ko_nilai, sk_nilai) if _inti(v)]
            if not _inti(sk_nilai):
                kosong = not _inti(ko_nilai) and not _inti(cp_nilai)
                tambah(no, NA if kosong else CEK, ko_nilai, cp_nilai or "-", sk_nilai,
                       "" if kosong else f"{judul} tidak tertulis di surat.")
                continue
            salah = []
            if _inti(ko_nilai) and _inti(ko_nilai) != _inti(sk_nilai):
                salah.append(f"{judul} di kartu order: {ko_nilai}.")
            status = BEDA if salah else OK
            if cp_teks:
                baris_label = [b for b in cp_teks.splitlines() if re.search(r"(?i)seri" if kol == "seri" else r"(?i)mer[ek]k?", b)]
                cocok = any(re.search(rf"(?<![0-9A-Za-z]){re.escape(sk_nilai)}(?![0-9A-Za-z])", b, re.I) for b in baris_label)
                if not cocok:
                    status = BEDA if _inti(cp_nilai) else CEK
                    salah.append(f"{judul} di surat tidak sama dengan cerapan" + (f" ({cp_nilai})." if cp_nilai else "."))
            elif not ada:
                status = CEK
            tambah(no, status, ko_nilai or "-", cp_nilai or "-", sk_nilai, " ".join(salah))

        sebab = re.search(r"(?i)tidak dapat diterbitkan sertifikat karena (.+?)(?:\.\s|\s+Demikian|$)", teks)
        ada_sebab = sebab or re.search(r"(?i)\b(rusak|batal|dibatalkan|pembatalan|ditolak|tidak memenuhi)\b", teks)
        tambah(42, OK if ada_sebab else CEK, ks=sebab[1] if sebab else "",
               catatan="" if ada_sebab else "keterangan rusak/batal tidak ditemukan.")

        # 44: kapasitas dan daya baca terhadap cerapan
        tertulis = " / ".join(x for x in (isi["kapasitas"], isi["daya"]) if x)
        if tertulis:
            baris_cp = [b for b in cp_teks.splitlines()
                        if re.search(r"(?i)kap\b|kapasitas|kap\.|volume nominal|vol\. nominal|skala terkecil|daya baca|^0\.\d", b)]
            ada = _bilangan(" ".join(baris_cp))
            beda = sorted(_bilangan(tertulis) - ada)
            tambah(44, CEK if not baris_cp or beda else OK, cp_=(cp or {}).get("nominal", "-"), ks=tertulis,
                   catatan="cerapan tidak ada/tidak terbaca." if not baris_cp else
                   f"angka {', '.join(f'{x:g}' for x in beda)} tidak ditemukan di cerapan." if beda else "")

        # 45: tabel hasil pengujian
        if teks.tabel:
            h = (_hasil_panjang(teks, cp_teks) or _hasil_massa(teks, cp_teks)) if cp_teks else None
            if h is None:
                tambah(45, CEK, catatan="tabel hasil tidak dapat dicocokkan otomatis; periksa manual.")
            else:
                tambah(45, BEDA if h[0] else OK, cp_=h[1], ks=h[2], catatan=" ".join(h[0]))

        status, cp_tgl, sk_tgl, cat = _tanggal_nomor(sub, teks, cp)
        tambah(46, status, cp_=cp_tgl or "-", ks=sk_tgl, catatan=cat)

        # 47: ejaan (nama penanda tangan dan isian alat tidak diperiksa)
        boleh = ejaan.kata_dari(" ".join([*isi.values(), "Oki Sri Swastini", str(a)]))
        baku = [(k, ejaan.TIDAK_BAKU[k]) for k in sorted(ejaan.kata_dari(teks) & set(ejaan.TIDAK_BAKU))]
        lain = ejaan.periksa(teks, boleh | set(ejaan.TIDAK_BAKU), False)
        tambah(47, CEK if baku or lain else OK, ks=", ".join(k for k, _ in baku + lain) or "tidak ada",
               catatan="; ".join([f"'{k}' seharusnya '{s}'" for k, s in baku] +
                                 [f"'{k}' mungkin maksudnya '{s}'" for k, s in lain]))

        # 48: nomor keputusan (syarat teknis) di surat harus sama dengan yang dipakai di cerapan
        pola = r"(?i)Dir(?:ektur|jen)[^\n]{0,80}?\b(?:Nomor|No\.?) ?(\d{1,3})\b(?: [Tt]ahun (\d{4}))?"
        di_sk = re.search(pola, teks)
        if di_sk:
            di_cp = re.findall(pola, cp_teks)
            tulis = lambda m: f"Nomor {m[0]}" + (f" Tahun {m[1]}" if m[1] else "")
            beda = di_cp and di_sk[1] not in {m[0] for m in di_cp}
            tambah(48, CEK if beda else OK if di_cp else NA, cp_="; ".join(dict.fromkeys(map(tulis, di_cp))) or "-",
                   ks=tulis((di_sk[1], di_sk[2] or "")),
                   catatan="nomor keputusan di surat berbeda dengan cerapan." if beda else "")
    return hasil


def longgarkan(baris):
    """Sub order punya surat keterangan: kekurangan isi set di sertifikat bisa jadi wajar."""
    for b in baris:
        if b["no"] in (12, 25, 26) and b["status"] == "BEDA":
            b.update(status="CEK", catatan="Ada surat keterangan pada sub order ini; cocokkan alat yang "
                                           "rusak/batal. " + b["catatan"])
    return baris
