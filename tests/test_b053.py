from pemeriksa import aturan, util


def test_satuan_nominal():
    assert aturan._nominal("20 L") == aturan._nominal("20000 ml")
    assert aturan._nominal("10 - 25 kg") == aturan._nominal("10 \u2212 25 kg") == aturan._nominal("10 \u2013 25 kg")
    assert aturan._nominal("20 kg") != aturan._nominal("2 kg")


def test_nama_bergelar():
    assert aturan._orang("Arumi Mahaswati, S.T. Aisyah Zahroh, A.Md.") == ["aisyah zahroh", "arumi mahaswati"]
    assert aturan._orang("Linanda Pitaloka, S.T.") == ["linanda pitaloka"]
    assert aturan._orang("I Gede Septian Wiratama, A. Md") == ["i gede septian wiratama"]
    assert aturan._orang("Riza Z., S.T. Arif Nurjaya, M.Eng.") == ["arif nurjaya", "riza z"]
    assert aturan._orang("Angga Wijaya N P, S.T.,M.Kom. / Andhang, S.T.") == ["andhang", "angga wijaya n p"]
    assert aturan._panggilan("linanda", "linanda pitaloka")


def test_bpsuml():
    panjang = "Balai Pengelolaan Standar Ukuran Metrologi Legal"
    for singkat in ("BPSUML", "BP SUML", "Balai Pengelolaan SUML"):
        assert aturan._panjang(singkat) == aturan._panjang(panjang)
    assert util.rapi("10 \u2212 25") == "10 - 25"
