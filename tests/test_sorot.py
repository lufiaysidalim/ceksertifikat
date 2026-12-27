from pemeriksa.sorot import angka_teks, siapkan, susunan, tabel_hasil


def baris(no, status, ko="-", cp="-", ks="-", catatan="", **lain):
    return dict(no=no, poin="", status=status, ko=ko, cp=cp, ks=ks, catatan=catatan, **lain)


def kena(b, k):
    return [t for t, k_ in b["sorot"].get(k, []) if k_]


def test_stabilo_hanya_bagian_yang_beda():
    [b] = siapkan([baris(12, "CEK", ko="26", cp="26", ks="14")])
    assert kena(b, "ks") == ["14"] and not kena(b, "ko")
    [b] = siapkan([baris(4, "BEDA", ko="UPTD CONTOH", ks="UPTD CONOTH")])
    assert kena(b, "ks") == ["CONOTH"]
    [b] = siapkan([baris(32, "CEK", ks="penunjukkan", catatan="'penunjukkan' seharusnya 'penunjukan'")])
    assert kena(b, "ks") == ["penunjukkan"]


def test_temuan_dicek_manual_tanpa_stabilo():
    tabel = tabel_hasil("tongkat", [("N", "0 - 250 mm", .03, "0,05"), ("U", "0 - 250 mm", .35, "0,35")],
                        lambda a, b: "BEDA" if abs(a - float(b.replace(",", "."))) > .001 else "")
    hasil = siapkan([baris(12, "MANUAL", ko="26", ks="14"), baris(25, "MANUAL", tabel=tabel), baris(26, "OK")])
    assert "sorot" not in hasil[0]
    assert all(r["s"] == "" for r in hasil[1]["tabel"])
    assert siapkan([baris(25, "BEDA", tabel=tabel)])[0]["tabel"][0]["s"] == "BEDA"


def test_tabel_timbangan_per_jenis_pengujian():
    titik = [("N", "tare 5 g naik", -.004, "-0,004"), ("N", "tare 5 g turun", .024, "0,024"),
             ("U", "tare 5 g", .052, "± 0,052"), ("N", "repeatability", 0, "0,000")]
    kel = susunan(tabel_hasil("timbangan", titik, lambda a, b: ""), "ks")
    assert [k[0] for k in kel] == ["Tare", "Repeatability"]
    assert [[t for t, _ in r] for r in kel[0][2]] == [["5 g naik", "-0,004", "0,052"], ["5 g turun", "0,024", "-"]]
    assert angka_teks(1.8e-05) == "0,000018" and angka_teks(100.0) == "100"


def test_stopwatch_jam_menit_sekon_satu_baris():
    titik = [("N", "jam 10 s", 0, "0"), ("N", "menit 10 s", 0, "00"), ("N", "sekon 10 s", 10.11, "10,12"),
             ("N", "koreksi 10 s", .016, "0,016"), ("U", "10 s", .063, "0,063")]
    kel = susunan(tabel_hasil("stopwatch", titik, lambda a, b: "BEDA" if b == "10,12" else ""), "ks")
    assert [k[0] for k in kel] == ["Penunjukan alat", "Koreksi"]
    assert kel[0][2][0][1] == ("00:00:10,12", "BEDA")
    assert [t for t, _ in kel[1][2][0]] == ["10 s", "0,016", "0,063"]
