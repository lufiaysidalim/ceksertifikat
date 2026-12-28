from pemeriksa import aturan


def test_nominal_rentang():
    assert aturan._nominal("100 mg - 500 mg") == aturan._nominal("100 - 500 mg")
    assert aturan._nominal("2 - 5 kg") == aturan._nominal("2 \u2500 5 kg")
    assert aturan._nominal("100 - 500 mg") != aturan._nominal("100 - 500 g")


def test_nama_berkapasitas():
    assert aturan._nama("Bejana Ukur \u2264 20 L") == aturan._nama("Bejana Ukur")
    assert aturan._nama("Anak Timbangan Kelas M1 kapasitas \u2264 5 kg") == "anak timbangan"


def test_seri_tergabung():
    alat = {"model": "1/SS/BS/ 003/16", "seri": "-"}
    ks = {"model": "1/SS/BS", "seri": "003/16"}
    assert aturan._seri_tergabung(alat, ks) == {"model": "1/SS/BS", "seri": "003/16"}
    assert aturan._seri_tergabung({"model": "TDG 0512", "seri": "-"}, {"model": "TDG", "seri": "0512"})["seri"] == "0512"
    assert aturan._seri_tergabung({"model": "TDG 0513", "seri": "-"}, {"model": "TDG", "seri": "0512"})["seri"] == "-"


def test_pisah_alamat():
    ks = {"pemilik": "DINAS A KABUPATEN BANGLI Kantor Bersama, Jalan Merdeka No. 1", "alamat": ""}
    hasil = aturan._pisah_alamat(ks, "Kantor Bersama, Jalan Merdeka No. 1")
    assert hasil["pemilik"] == "DINAS A KABUPATEN BANGLI"
    assert hasil["alamat"] == "Kantor Bersama, Jalan Merdeka No. 1"
