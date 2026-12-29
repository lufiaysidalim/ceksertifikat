from pemeriksa import aturan


def test_baca_ulang_sertifikat():
    baris = [{"no": 10, "status": "BEDA", "ko": "-", "cp": "153-RS td", "ks": "153-RS", "catatan": "beda"}]
    aturan.validasi_ulang(baris, {"teks": ""}, {"ks": "No. Seri 153-RS td"})
    assert baris[0]["status"] == "CEK" and "di sertifikat" in baris[0]["catatan"]


def test_tetap_merah_bila_tidak_ditemukan():
    baris = [{"no": 10, "status": "BEDA", "ko": "-", "cp": "A019", "ks": "A109", "catatan": "beda"}]
    aturan.validasi_ulang(baris, {"teks": "A019"}, {"cp": "A019", "ks": "A109"})
    assert baris[0]["status"] == "BEDA"
