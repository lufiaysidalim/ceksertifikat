from pemeriksa import aturan, cerapan


def baris(sub):
    return [{"no": 28, "status": "OK", "catatan": "", "ks": sub}]


def test_nomor_sertifikat_ganda_dengan_riwayat():
    data = {"26.001-01.01": baris("a"), "26.001-01.02": baris("b")}
    aturan.nomor_ganda(data, {"26.001-01.01": "0012/PKTN.4.2/025/IN/01/2026",
                              "26.001-01.02": "/PKTN.4.2/025/IN/01/2026"},
                       {"26.002-02.01": "12/PKTN.4.2/025/IN/01/2026", "26.002-02.02": "/PKTN.4.2/025/IN/01/2026",
                        "26.001-01.02": "0012/PKTN.4.2/025/IN/01/2026"})
    a, b = data["26.001-01.01"][0], data["26.001-01.02"][0]
    assert a["status"] == "BEDA" and "26.002-02.01 (Riwayat)" in a["catatan"]
    assert "26.001-01.02" not in a["catatan"]  # sub yang diproses ulang memakai nomor barunya
    assert b["status"] == "OK"  # nomor belum diisi bukan nomor ganda


def test_baris_tidak_terbaca():
    teks = "5000 A XP10003S 1.0 1.0 1.0 1.0\n5000 B XP10003S 1.0 1.0 1.0 1.0\n25000 XP64003L(A)"
    assert "berisi 2 baris" in cerapan._terisi("anak_timbangan", {"teks": teks, "hasil": [1]})
    assert cerapan._terisi("anak_timbangan", {"teks": teks, "hasil": [1, 2]}) == ""
