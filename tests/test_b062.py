from pemeriksa.aturan import _di_bsml, _seri_tergabung


def test_lokasi_bsml():
    assert _di_bsml("Lab Massa BSML Regional II") and _di_bsml("Laboratorium Volume")
    assert not _di_bsml("UML Kabupaten Sumba Timur") and not _di_bsml("Lab UPT Metrologi Kab. X")


def test_merek_memuat_model_dan_seri():
    alat = {"merek": "Mettler Toledo/ JL6001GE /C026593232", "model": "-", "seri": "-"}
    hasil = _seri_tergabung(alat, {"model": "JL6001GE", "seri": "C026593232"})
    assert (hasil["merek"], hasil["model"], hasil["seri"]) == ("Mettler Toledo", "JL6001GE", "C026593232")
