from pemeriksa import aturan


def baris(no, ko, cp, ks):
    return {"no": no, "status": "BEDA", "ko": ko, "cp": cp, "ks": ks, "catatan": "Isi tidak sama."}


def test_nama():
    assert not aturan._panggilan("arum", "arumi mahaswati")
    assert aturan._panggilan("arumi", "arumi mahaswati")
    assert not aturan._satu_orang("arum", "arumi")
    assert not aturan._satu_orang("arif fajar s", "arif nurjaya")
    assert aturan._satu_orang("arumi mahaswati", "arumi mahaswati")
    assert aturan._satu_orang("happy k windu", "happy kartika windu")
    assert aturan._panggilan("agung dy", "agung dwi yulianta")


def test_validasi_ulang_kuning():
    hasil = aturan.validasi_ulang([baris(11, "20 L", "-", "20000 ml"),
                                   baris(10, "153-RS td", "153-RS", "153-RS td")],
                                  {"teks": "Tipe/No. Seri : - / 153-RS td Thermohygrometer"})
    assert [b["status"] for b in hasil] == ["CEK", "CEK"]


def test_tetap_merah():
    b = aturan.validasi_ulang([baris(3, "A109", "-", "A019")], None)[0]
    assert b["status"] == "BEDA" and "tertukar" in b["catatan"]
    b = aturan.validasi_ulang([baris(10, "1234", "-", "1299")], None)[0]
    assert b["status"] == "BEDA"


def test_nomor_ganda():
    data = {s: [{"no": 28, "status": "OK", "catatan": ""}] for s in ("a", "b", "c")}
    aturan.nomor_ganda(data, {"a": "1/X", "b": "1/X", "c": "2/X"})
    assert [data[s][0]["status"] for s in "abc"] == ["BEDA", "BEDA", "OK"]
