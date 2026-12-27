from pemeriksa import kuhpv

T = lambda no, status="BEDA": {"no": no, "poin": f"poin {no}", "status": status, "catatan": "beda"}


def test_poin_masuk_perihal_yang_benar():
    kena = {k: [t["no"] for t in v] for k, _, v in kuhpv.jawaban([T(25), T(30), T(5), T(99)]) if v}
    assert kena == {"3": [30], "5": [5], "7e": [25, 99]}


def test_tanggal_indonesia():
    assert kuhpv.tulis_hari("2026-12-08") == "08 Desember 2026"
    assert kuhpv.tulis_hari("14-Jan-26") == "14 Januari 2026"


def test_satu_halaman_per_sub_order():
    isian = dict(tgl_periksa="2026-12-18", nama="A", nip="1", tgl_ketua="2026-12-20", ketua="B", nip_ketua="2")
    kepala = dict(tgl_order="16 November 2026", pemilik="Dinas " * 30, alamat="Jalan")
    pdf = kuhpv.buat_pdf(kepala, [("26.157-11.01", []), ("26.157-11.02", [T(n) for n in range(1, 48)])], isian)
    assert pdf.count(b"/Type /Page\n") == 2
