from pemeriksa.aturan import BEDA, _baris, tandai_asal


def asal(*a, **k):
    b = _baris(*a, **k)
    tandai_asal({"x": [b]})
    return b.get("asal", "")


def test_salah_di_cerapan_atau_kartu_order_oranye():
    assert asal(11, BEDA, "10 - 20 kg", "10 - 25 kg", "10 - 20 kg") == "lain"
    assert asal(10, BEDA, "123", "12", "12") == "lain"
    assert asal(16, BEDA, "Budi", "Andi") == "lain"
    assert asal(17, BEDA, cp="-", ks="-", catatan="x") == "lain"
    assert asal(35, BEDA, cp="a", catatan="urutan salah") == "lain"
    assert asal(40, BEDA, "1", "1", "2") == "lain"


def test_salah_di_sertifikat_merah():
    assert asal(11, BEDA, "10 - 20 kg", "10 - 20 kg", "10 - 25 kg") == ""
    assert asal(10, BEDA, "123", "123", "12") == ""
    assert asal(17, BEDA, cp="1/12/2026", ks="02 Desember 2026", catatan="Tanggal tidak sama.") == ""
    assert asal(21, BEDA, ks="01 Januari 2027") == ""
    assert asal(31, BEDA, ks="merah") == ""
