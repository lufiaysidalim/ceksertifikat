from pemeriksa import surat

CP = """CERAPAN 26.157-11.10
750mm 750 + -1,7 -1,52mm mm maksimal 2,2 mm OK
1000mm 1000 + -3,0 -2,75mm mm maksimal 2,2 mm FAIL
Tanggal Verifikasi : 18 November 2026"""
TEKS = ("NOMOR 40/PKTN.4.2/025/KET/11/2026 Dengan ini diberitahukan bahwa tongkat ukur dengan Nomor Order "
        "23.157-11.10 dengan merek MDH dan nomor seri 625, telah dilakukan pengujian. tidak dapat diterbitkan "
        "sertifikat karena hasil pengujian di 750 mm sampai 1000 mm keluar dari BKD. Bantul, 26 Oktober 2026")


def test_tahun_order_kalimat_titik_gagal_dan_bulan_nomor():
    s = surat.Surat(TEKS)
    s.tabel = [[["0 - 750", "-1,52", "0,34", "Memenuhi"], ["0 - 1000", "-2,75", None, "Tidak\nMemenuhi"]]]
    ko = {"order": "26.157-11", "alat": {10: {"nama": "Tongkat Duga", "merek": "MDH", "seri": "625"}}}
    cp = {"teks": CP, "tanggal": "18 November 2026", "order": "26.157-11.10"}
    b = {x["no"]: x for x in surat.periksa("26.157-11.10", ko, [("sk.pdf", s)], cp)}
    assert b[37]["status"] == "BEDA" and not any("Pemilik" in x["poin"] for x in b.values())
    assert b[43]["status"] == "BEDA" and "FAIL di cerapan 1000 mm" in b[43]["catatan"]
    assert b[45]["status"] == "BEDA" and "Bulan/tahun" in b[45]["catatan"]
    baris = b[43]["tabel"]
    assert [r["titik"] for r in baris] == ["0 - 750 mm", "0 - 1000 mm"]
    assert baris[1]["ks"] == "-2,75 (Tidak Memenuhi)" and baris[1]["u_ks"] == "-"
