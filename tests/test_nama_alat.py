from pemeriksa import alat, aturan


def test_sebutan_kartu_order():
    for ko in ("Meter Presisi", "Komparator", "Komparator Sidang"):
        assert aturan._nama(ko) == aturan._nama("Komparator Sidang")
        assert alat.masa_berlaku(ko, "") == 2
    for ko in ("Caliper Digital 0 - 300 mm", "Jangka Sorong (Caliper)", "Jangka Sorong"):
        assert aturan._nama(ko) == "jangka sorong"


def test_digital_dari_nama_alat():
    a = {"nama": "Caliper Digital 0 - 300 mm", "model": "-"}
    assert aturan._jenis_dari_nama(a, ["Digital", "Digital"])
    assert not aturan._jenis_dari_nama(a, ["Vernier", "Vernier"])
    assert not aturan._jenis_dari_nama(a, ["Digital / X1", "Digital / X1"])


def test_jenis_model_kuning():
    def cek(nama, model, status="OK"):
        b = {"status": status, "catatan": ""}
        aturan._cek_jenis(b, {"nama": nama, "model": "-"}, model)
        return b["status"]
    assert cek("Jangka Sorong", ["Vernier", "Vernier"]) == "OK"
    assert cek("Jangka Sorong", ["Digital / -", "- / -"]) == "CEK"
    assert cek("Stopwatch", ["Vernier"]) == "CEK"
    assert cek("Caliper Digital", ["Dial", "Dial"]) == "CEK"
    assert cek("Stopwatch", ["- / -"], "BEDA") == "BEDA"
    assert cek("Timbangan", ["-"]) == "OK"


def test_sebutan_lain():
    assert aturan._sebutan_lain("Meter Presisi") and aturan._sebutan_lain("Caliper Digital")
    assert not aturan._sebutan_lain("Komparator Sidang")
    assert not aturan._sebutan_lain("JANGKA SORONG (CALIPER)")
