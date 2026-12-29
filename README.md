# Pemeriksa Data Sertifikat

Memeriksa konsep sertifikat terhadap kartu order dan cerapan. Aplikasi web biasa (tanpa Streamlit):
pemeriksaan Python berjalan di dalam browser (Pyodide), dokumen tidak dikirim ke server.

## Pasang di GitHub Pages

1. Unggah seluruh isi folder ini ke akar repositori (`index.html`, `app.js`, `worker.js`, `gaya.css`, `ikon.svg`, folder `pemeriksa`).
2. Settings → Pages → Deploy from a branch → `main`, `/(root)`. Akun gratis: repositori harus Public.
3. Buka `https://NAMA-AKUN.github.io/NAMA-REPO/`.

Riwayat tersimpan di browser perangkat itu saja. Jangan pernah mengunggah dokumen pelanggan ke repositori.

## Tanpa browser (baris perintah)

`pip install -r requirements.txt`, lalu `python cli.py 26.001-01 folder_pdf`

## Uji

`pip install pytest && python -m pytest`

## Versi

- v b0.001: versi pertama yang diberi nomor (termasuk perbaikan error muat di browser).
- v b0.002: ikon aplikasi.
- v b0.003: bar proses terlihat di versi web.
- v b0.004: jendela proses; menu dan tombol terkunci selama proses.
- v b0.005: unggah konsep surat keterangan; tulisan versi diperkecil.
- v b0.006: dibuat ulang tanpa Streamlit; animasi pemeriksaan; hitungan per jenis dokumen.
- v b0.007: daftar alat hanya bisa dibaca (ubah di `pemeriksa/alat.py`); nama alat diperbarui.
- v b0.008: tombol Gabung order sama; laporan bulanan menghitung satu order sekali saja.
- v b0.009: tombol Hapus di kanan tiap baris Riwayat Evaluasi.
- v b0.010: format nomor order 00.000-00 atau V00.000-00 (order khusus).
- v b0.011: kolom versi cerapan di daftar alat (`VERSI_CERAPAN` di `pemeriksa/alat.py`); Caliper digabung ke Jangka Sorong.
- v b0.012: templat cerapan thermohygrometer; labu ukur memakai templat gelas ukur.
- v b0.013: kolom "Database Pemeriksaan"; peringatan bila folder pemeriksa di GitHub masih versi lama.
- v b0.014: versi database bejana ukur 26.07.16; gelas ukur dan labu ukur 26.01.26.
- v b0.015: pemeriksaan 43 (versi cerapan dibandingkan dengan database, `VERSI_DATABASE` di `pemeriksa/alat.py`).
- v b0.016: nama panggilan/terpotong diterima; satuan hasil dikonversi; tabel sertifikat kiri-kanan dengan kolom Kelas; kolom No/Hasil tidak terpotong; judul kotak menempel saat digulir.
- v b0.017: cek 25 dan 26 digabung menjadi tabel hasil pengujian; stabilo pada bagian bermasalah (hilang bila temuan disembunyikan/dihapus); kelas anak timbangan per butir dibandingkan.
- v b0.018: kelas anak timbangan "F 2" di sertifikat dianggap sama dengan F2; temuan kelas berulang ditulis satu kali.
- v b0.019: beda keterangan jenis (Digital/Analog/Vernier/Dial) pada model stopwatch dan jangka sorong, serta beda penulisan nominal termometer/thermohygrometer, menjadi ragu-ragu.
- v b0.020: suhu/kelembapan cerapan berdesimal koma terbaca; tahun tanggal verifikasi, pengujian, paraf, tanda tangan, dan nomor sertifikat harus sama dengan tahun nomor order.
- v b0.021: poin 32 mencocokkan penulisan sertifikat dan cerapan dengan kosakata dokumen yang pernah dikirim.
- v b0.022: kosakata diperiksa ulang sesuai EYD; kata tidak baku ditandai ragu-ragu (kuning).
- v b0.023: kata yang belum ada di kosakata tidak lagi dilaporkan; hanya salah ketik dan kata tidak baku.
- v b0.024: database ditambah jangka sorong, bourje, labu ukur, neraca, anak timbangan bidur, low/high temperature calibration bath, dan surat keterangan gelas ukur.
- v b0.025: surat keterangan dicocokkan dengan cerapan (nomor order, merek, seri, kapasitas, hasil pengujian, tanggal, ejaan, dasar keputusan); paraf cerapan bejana dan termometer digital terbaca; cerapan bejana volumetrik terbaca.
- v b0.026: versi cerapan thermohygro = 26.01.06.
- v b0.027: poin SK Nama Pemilik dan Alamat Pemilik dihapus; nomor diurutkan ulang (36 Versi Cerapan, 37-46 SK).
- v b0.028: surat keterangan: hasil pengujian dan ketidakpastian digabung dalam tabel (43-44); tanggal, ejaan, dasar keputusan menjadi 45-47.
- v b0.029: timbangan elektronik (desimal koma, tanpa imbuh, tare, eksentrisitas, repeatability, paraf), jangka sorong titik tak diuji, termometer gelas, kartu order tanggal "02 April 2026".
- v b0.030: menu "Poin Pemeriksaan" (isian teks resmi Metode dihapus), "Daftar Order", "Daftar Alat".
- v b0.031: menu "Cetak KUHPV" (satu halaman per sub order, mengikuti temuan yang masih tampil).
- v b0.032: padanan nama alat (meter presisi/komparator, caliper digital); perbaikan baca eksentrisitas, paraf bidur dan bejana, nomor seri bejana.
- v b0.033: temuan tersembunyi jadi abu-abu, "Yang telah dihapus" dengan Kembalikan dan Hapus permanen, tombol menempel di atas tabel; sebutan dan jenis alat jadi ragu-ragu.
- v b0.034: tahun "berlaku sampai" mengikuti tahun nomor order, bukan tahun pengujian.
- v b0.035: tombol ragu-ragu berganti "Kembalikan semua ragu-ragu"; Riwayat Evaluasi tampil seperti Evaluasi dengan tombol Detail.
- v b0.036: kotak Riwayat selebar kotak lain, tombol Hapus di dalam kotak.
- v b0.037: catatan temuan bisa diubah (berlaku di semua menu, laporan, dan KUHPV).
- v b0.038: cadangkan/pulihkan data; kembalikan ke pemeriksaan awal (per order atau semua).
- v b0.039: pilihan "terapkan juga ke temuan lain yang sama" dihapus.
- v b0.040: notifikasi berupa pop-up kecil di dekat tombol; halaman tidak lagi melompat ke atas.
- v b0.041: tombol kembali sebelumnya/setelahnya; susunan dan nama tombol temuan dirapikan.
- v b0.042: lebih cepat; PDF dibuat saat diunduh, ubah catatan tidak menggambar ulang halaman.
- v b0.043: jendela "Sedang diproses" saat menyusun file sampai siap diunduh.
- v b0.044: konfirmasi dan pesan berupa pop-up di tengah layar, tanpa tulisan alamat situs.
- v b0.045: menu tetap di tempat saat digulir (kiri; di HP di atas).
- v b0.046: di PC, file bisa ditarik dan ditaruh ke kotak unggah.
- v b0.047: jendela "Mempersiapkan sistem" saat memuat; tombol Choose File tidak terpotong.
- v b0.048: gambar lingkaran berputar saat pertama memuat.
- v b0.049: warna lingkaran memuat biru tua ke abu-abu; berubah menjadi kaca pembesar saat sistem siap.
- v b0.050: semua pop-up proses memakai kaca pembesar dan berukuran sama.
- v b0.051: cerapan timbangan elektronik (5-6 desimal, eksentrisitas dibaca per kolom, tare setting) dan gelas/labu ukur berkoma terbaca; catatan di luar halaman sertifikat diabaikan; nama petugas cerapan tidak terbaca dan Tongkat Duga Silinder menjadi ragu-ragu.
- v b0.052: anak timbangan (keping bernominal sama, bahan, model/tipe), thermohygro dan termometer gelas lebih terbaca; nama disingkat dan merek beda spasi; tombol Ubah hanya di tabel temuan; menu menggulir ke atas.
- v b0.053: satuan dikonversi (20 L = 20000 mL), BPSUML, nama petugas bergelar, nama Timbangan di kartu order, surat keterangan di kotak sertifikat, pembacaan cerapan dan paraf diperbaiki.
- v b0.054: nama alat berkapasitas, seri tergabung dengan model, rentang nominal, jenis tanda hubung, beda tanda baca pemilik/alamat, pemisah pemilik dan alamat.
- v b0.063: paraf kecil di bawah nama terbaca; tabel timbangan elektronik dengan kesalahan satu desimal (daya baca 1 g) terbaca.
- v b0.062: lokasi dicek terhadap kode nomor pesanan (A/B/C); perbaikan baca teknisi/penyelia dan standar timbangan elektronik, kelas standar anak timbangan, tabel sertifikat anak timbangan berkode, muatan uji salah tulis, merek kartu order yang memuat model/seri.
- v b0.061: popup validasi ulang cukup menampilkan nomor sub order.
- v b0.060: temuan di kartu order/cerapan/surat keterangan bertanda oranye; isian cerapan anak timbangan yang meluber terbaca utuh; bidur berdesimal koma terbaca; cerapan anak timbangan ver 26.03.31; popup validasi ulang menyebut sub order; kolom nomor order tanpa saran isian.
- v b0.059: mass comparator dengan muatan berbintang; anak timbangan ver 26.07.21; popup validasi ulang hanya hitungan dokumen.
- v b0.058: temuan merah dibaca ulang dari PDF asli (cerapan dan sertifikat) sebelum dilaporkan; hitungan dokumen/sub order terlihat di tiap tahap.
- v b0.057: hitungan baris terisi vs terbaca juga untuk bourje, neraca, dan mass comparator.
- v b0.056: nomor sertifikat ganda dicek juga terhadap Riwayat (nomor kosong diabaikan); nomor seri bidur yang hilang; hitungan baris cerapan terisi vs terbaca.
- v b0.055: tahap Validasi Ulang (hasil rekonsiliasi kuning), nama dicocokkan per kata utuh, petunjuk angka tertukar, cek nomor sertifikat ganda, nama tahap proses baru.
