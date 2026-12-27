from pemeriksa.cerapan import banding_thermohygro

CP = {"hasil": [[("18,0", "0,52", "1,39")], [("52,0", "2,4", "2,8")]]}


def ks(*baris):
    return {"tabel": [[["SUHU", None, None, "KELEMBAPAN", None, None], list(baris)]]}


def test_banding_thermohygro():
    titik = banding_thermohygro(CP, ks("18", "0,52", "± 1,39", "52", "2,5", "± 2,8"))
    assert [(t[0], t[2], t[3]) for t in titik] == [
        ("N", .52, "0,52"), ("U", 1.39, "1,39"), ("N", 2.4, "2,5"), ("U", 2.8, "2,8")]


def test_cerapan_tidak_terbaca_tidak_ditebak():
    assert banding_thermohygro({"hasil": [[], []]}, ks("18", "0", "0", "52", "0", "0")) == []
