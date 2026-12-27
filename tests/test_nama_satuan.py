from pemeriksa.aturan import _orang, _orang_sama, _panggilan
from pemeriksa.cerapan import banding_anak_timbangan, banding_interval


def cocok(pendek, lengkap):
    return _panggilan(_orang(pendek)[0], _orang(lengkap)[0])


def test_nama_panggilan_dan_terpotong():
    lengkap = "Agung Dwi Yulianta, S.T., M.Eng."
    for pendek in ("Agung", "Agung DY", "Agung D.Y", "Dwi", "Agung Dwi"):
        assert cocok(pendek, lengkap), pendek
    for pendek in ("Andhang", "Agung S", "Yulianta Agung"):
        assert not cocok(pendek, lengkap), pendek
    assert _orang_sama(_orang(["Agung Dwi Yulianta, S.T., M."]), _orang(lengkap))
    assert _orang_sama(_orang(["Agung Dwi Yuli"]), _orang(lengkap))
    assert not _orang_sama(_orang(["Asthi Handayani"]), _orang(lengkap))


def test_dua_tabel_dengan_kolom_kelas():
    kepala = ["No.", "Kelas", "Massa Nominal (mg)", "Massa Konvensional (mg)", "U (mg)",
              "No.", "Kelas", "Massa Nominal (g)", "Massa Konvensional (g)", "U (g)"]
    tabel = [kepala, ["1.", "F2", "500", "500,043", "± 0,018", "13.", "M3", "1", "1,004840", "± 0,000023"],
             ["", "", "", "", "", "14.", "F2", "1000", "1000,0052", "± 0,0011"]]
    cp = {"hasil": [{"nominal": n, "bintang": False, "nilai": v, "u": u} for n, v, u in
                    ((.5, .500043, .000018), (1, 1.00484, .000023), (1000, 1000.0052, .0011))]}
    titik = banding_anak_timbangan(cp, {"tabel": [tabel]})
    assert len(titik) == 6
    for _, _, a, b in titik:
        assert abs(a - float(b.replace("±", "").replace(",", "."))) < 1e-9


def test_interval_dua_tabel_dan_konversi():
    cp = {"hasil": [("250", "0.30"), ("1750", "0.50")], "u_set": {"0.35"}}
    kepala = ["Interval (cm)", "Koreksi (cm)", "Ketidakpastian (cm)"]
    tabel = [kepala + ["Interval (mm)", "Koreksi (mm)", "Ketidakpastian (mm)"],
             ["0 - 25", "0,030", "0,035", "0 - 1750", "0,50", "0,35"]]
    titik = banding_interval(cp, {"tabel": [tabel]})
    assert len(titik) == 4
    for _, _, a, b in titik:
        assert abs(a - float(b.replace(",", "."))) < 1e-9


def test_kelas_berspasi_sama_dan_temuan_berulang_sekali():
    from pemeriksa.aturan import _kelas_berulang
    kepala = ["No.", "Kelas", "Massa Nominal (g)", "Massa Konvensional (g)", "U (g)"]
    cp = {"hasil": [{"nominal": 1, "bintang": False, "nilai": 1, "u": .1, "kelas": "F2"}]}
    banding_anak_timbangan(cp, {"tabel": [[kepala, ["1.", "F 2", "1", "1", "0,1"]]]})
    assert cp["kelas_titik"]["1 g"] == ("F2", "F2")
    tabel = [{"titik": f"{i} g", "kelas_cp": "M1", "kelas_ks": "F2", "s_kelas": "BEDA"} for i in range(9)]
    assert _kelas_berulang(tabel) == ["Kelas cerapan M1, sedangkan sertifikat F2 (9 titik)"]
    assert _kelas_berulang(tabel[:2]) == ["Kelas cerapan M1, sedangkan sertifikat F2 (0 g, 1 g)"]


def test_jenis_dan_penulisan_suhu():
    from pemeriksa.aturan import _tanpa_jenis, _tulisan_suhu
    assert _tanpa_jenis("Digital / HS-80TW") == _tanpa_jenis("HS- 80TW")
    assert _tanpa_jenis("Dial / 530") != _tanpa_jenis("Vernier / 531")
    assert len({_tulisan_suhu(s) for s in ("- / 2 C; - / 2 % RH", "- / 2 °C - / 2 %RH", "- / 2 oC - / 2 %RH",
                                           "- / 2 derajat Celcius; - / 2 %RH")}) == 1
    assert _tulisan_suhu("0 - 100 °C / 0,1 °C") == _tulisan_suhu("0-100 oC; 0.1 oC")
    assert _tulisan_suhu("- / 2 °C") != _tulisan_suhu("- / 1 °C")


def test_temuan_penulisan_jadi_ragu():
    import copy

    from pemeriksa.aturan import periksa
    from test_aturan import KO, KS

    def status(nama, model_ko, model_ks, nom_ko, nom_ks):
        ko, ks = copy.deepcopy(KO), copy.deepcopy(KS)
        ko["alat"][1].update(nama=nama, model=model_ko, nominal=nom_ko)
        ks.update(nama=nama.upper(), model=model_ks, nominal=nom_ks)
        h = {b["no"]: b["status"] for b in periksa("26.001-01.01", ko, None, ks)}
        return h[9], h[11]

    assert status("Stopwatch", "HS- 80TW", "Digital / HS-80TW", "0-3600 s", "0 - 3600 s") == ("CEK", "OK")
    assert status("Thermohygrometer", "-", "-", "- / 2 C; - / 2 % RH", "- / 2 °C - / 2 %RH") == ("OK", "CEK")
    assert status("Stopwatch", "HS-80TW", "Digital / HS-70W", "1 s", "2 s") == ("BEDA", "BEDA")


def test_suhu_desimal_koma():
    import re

    from pemeriksa.cerapan import _cari
    assert _cari(r"Suhu Ruangan.*?\(([\d.,]+ ?± ?[\d.,]+)\)", "Suhu Ruangan 20,3 20,5 (20,5 ± 0,9) °C") == "20,5 ± 0,9"


def test_tahun_harus_sama_dengan_order():
    import copy

    from pemeriksa.aturan import periksa
    from test_aturan import KO, KS

    def baris(**ubah):
        ks = copy.deepcopy(KS)
        ks.update(ubah)
        return {b["no"]: b for b in periksa("26.001-01.01", copy.deepcopy(KO), None, ks)}

    h = baris(tgl_ttd="22 Oktober 2025", tanggal="13 Oktober 2025")
    assert h[29]["status"] == h[17]["status"] == "BEDA" and "tahun order (2026)" in h[29]["catatan"]
    h = baris(no_sert="1/PKTN.4.2/025/EX/10/2025", no_sert_h2="1/PKTN.4.2/025/EX/10/2026")
    assert h[28]["status"] == "BEDA" and "halaman 1" in h[28]["catatan"]


def test_titik_koma_sama_hanya_untuk_angka_ukur():
    import copy

    from pemeriksa.aturan import _status_titik, periksa
    from pemeriksa.util import semua_angka
    from test_aturan import KO, KS

    assert semua_angka("20.4 ± 0.9") == semua_angka("20,4 ± 0,9")  # suhu, kelembapan
    assert _status_titik(0.52, "0,52") == _status_titik(1.39, "1,39") == ""  # hasil, ketidakpastian
    ko, ks = copy.deepcopy(KO), copy.deepcopy(KS)
    ko["alat"][1].update(model="A-1.5", seri="7.01")
    ks.update(model="A-1,5", seri="7,01")
    h = {b["no"]: b["status"] for b in periksa("26.001-01.01", ko, None, ks)}
    assert h[9] == h[10] == "BEDA"


def test_ejaan_dari_kosakata():
    from pemeriksa.ejaan import periksa
    assert periksa("Sertifkat Verifikasi Laboratoriun") == [("laboratoriun", "laboratorium"), ("sertifkat", "sertifikat")]
    assert periksa("Kalibrasi Zulkifli", boleh={"zulkifli"}) == []
    assert periksa("tentan ketidakpast", lengkap=False) == []


def test_kosakata_baku_dan_temuan_kuning():
    from pemeriksa.aturan import _ejaan
    from pemeriksa.ejaan import KATA, TIDAK_BAKU
    assert not KATA & set(TIDAK_BAKU)
    b = _ejaan({}, {}, {"teks": "Merk plat sertifikat ditanda tangani"})
    assert b["status"] == "CEK" and "'merk' seharusnya 'merek'" in b["catatan"]
    assert "'ditanda tangani' seharusnya 'ditandatangani'" in b["catatan"]


def test_kata_baru_bukan_temuan():
    from pemeriksa.aturan import _ejaan
    b = _ejaan({}, {}, {"teks": "Sertifikat Dinamometer Zulkifli"})
    assert b["status"] == "OK" and not b["catatan"]
