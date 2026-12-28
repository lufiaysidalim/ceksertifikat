from pemeriksa import aturan, cerapan, ekstrak


def test_nama_tongkat_duga_silinder():
    for jenis in ("Pipa", "Pejal"):
        assert aturan._nama(f"Tongkat Duga Silinder {jenis}") == "tongkat ukur"


def test_tare_setting_saat_zero_tidak_diuji():
    teks = "ACCURACY ZERO SETTING TEST\nXXXXX XXXXX 1 0.07 XXXXX 110 110.0003 0.001 0.001 0.00000\n"
    assert cerapan._nol_tare(teks) == (None, ("110", "0.00000"))


def test_tulisan_jauh_di_luar_halaman_dibuang():
    saring = ekstrak._di_halaman(595, 842)
    huruf = lambda x: {"object_type": "char", "x0": x, "x1": x + 5, "top": 500, "bottom": 512}
    assert saring(huruf(100)) and not saring(huruf(1076))
