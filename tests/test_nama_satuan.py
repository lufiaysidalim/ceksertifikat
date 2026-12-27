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
