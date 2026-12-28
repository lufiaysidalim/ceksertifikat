"""Pemeriksaan penulisan berdasarkan kata pada sertifikat dan cerapan yang pernah dikirim.

Untuk menambah istilah baru, tambahkan ke KATA.
"""
import re

KATA = frozenset("""
ensitivitas pakhir pawal takhir tawal volumetri volumetric
ankatama astm baterai berfungsi bermerek diizinkan dijustir kebocoran keluar keluaran kerusakan kran liter masuk mengalami menyala menyimpang merupakan meskipun penggantian penglihat penjustiran rekomendasi
accuracy acuan adalah agar agustus akhir akibat aktivitas akurasi alat ambient anak analisis angka
angkat antara antarwaktu apabila apakah april asahi atas atau automatic awal baca badan bagian bahan
bahwa baik baja balai balik bantul barat basah batas bath bawah beban becker bejana belakang
benetech berhubungan berikut berikutnya berkas berlaku berlawanan bertingkat besar besaran besilang
biasa bidur bila biologi block borosilicate borosilikat bourje brass brawijaya bsml bsmlyogya buatan
buku buoyancy cahaya cakupan calibration calibrations caliper caltesys capacity cara casio catatan
celah cerapan certificate checker class classes coefficient comparator comparison consists
correction cukup cycling daerah dalam dapat dari dasar data datar daya delapan demikian dengan depth
derajat desember determination deviasi diameter dianggap diasumsikan diberitahukan digital digunakan
dijamin dilakukan dilarang dimensi dinas dinyatakan dipergunakan diperluas diperlukan direktorat
direktur dirjen ditampilkan ditandatangani diterbitkan diuji diverifikasi diwajibkan dokumen drift
duga duran eccentricity edisi edition eksentrisitas eksternal elektronik email empat enam error
euramet evaluasi evaluation expand failed faktor februari fiber fluke form gauge gelas glass
glassware gmail grade gravimetri gravimetric gravimetrik guide guidelines gunakan halaman hanya
harus hasil high holder homogenitas humidity huruf hygrolog hygrometer identitas imbuh indication
indikator indonesia industrial inhomogeneity insize instabilitas instruksi instrument instruments
internal international interval istimewa iwaki izin jalan jangka januari japan jarum jawa jeda jend
jenderal jenis jika juga juli jumat jumlah juni kabupaten kalibrasi kamis kanan kantor kapasitas
karena kasihan keadaan kebebasan kebenaran kecil kecuali kedalaman kedua kelas kelembapan
kelengkapan kelengkungan kemendag kementerian kemetrologian kepala kepdirjen kepekaan kepercayaan
keputusan kerataan kering kerja kesalahan kesejajaran keseluruhan kesetimbangan ketelusuran
keterangan ketertelusuran ketidakpastian ketidakpastiannya ketidaktetapan ketinggian ketua khusus
kimia kiri klausul kode koef koefisien komparator kompleks kondisi konstruksi konsumen konvensional
koperasi koreksi kosong kota kotak kriteria kubik kuningan laboratorium labu lakukan lampu langkah
langsung lantai latar lebih legal leher lengan lengkap letakkan lima lingkungan liquid logo lokasi
lolos luar lubang lutron mail maka maksimal maksimum manapun mantap manual manufacturer maret masa
mass massa material maupun mbar measurement measuring media meja mekanika melalui melebihi
melengkung melihat memenuhi memperbaiki mendatar menengah mengacu menggandakan menggunakan meniskus
menit merek metal method methods metode metrologi mettler mikro minggu minimal mistar mitutoyo model
muai muatan mungkin naik nama nasional neff neraca niaga nilai nist nominal nomor nonautomatic
november number nusa objek oiml oktober oleh order overload pada pages panduan pangkal panjang paraf
parameter pasal pass pejal pelat pelayanan pembacaan pembuatan pemenuhan pemeriksaan pemilik
pencelupan pengamatan pengelolaan penggunaan pengosongan pengujian pengukuran penimbangan penunjukan
penyelia penyeliaan penyetel penyimpan penyimpanan peralatan perawatan perbaikan perbandingan
perbedaan perdagangan perhitungan periksa perindustrian perlengkapan perlindungan permukaan
persentase persyaratan perubahan pesanan peta petugas pilih pisau pktn point pojok posisi practical
praktik preparation probe prosedur publication pyrex rabu radiasi rahang range rapatkan rata raya
readability reader reapproved reassembling recommendation reference referensi regional rentang
repeatability resiprokal resolusi resolution results resume risiko rotronic ruang ruangan rules saat
sabtu salib sama sampai samping satu satuan schott sebagai sebanyak sebelum sebenarnya secara
sedekat sedikit seharusnya sehingga sekitar sekon selanjutnya selasa selisih sembilan senin
sensitivitas sensor sepanjang september sepuluh seri serial sert sertif sertifikasi sertifikat
sesuai setelah setengah setiap setidaknya setting sidang silicon silinder simpangan single sisi
sistem skala snsu sorong special spesifikasi stabilitas stainless standar standard standardisasi
status steel step stopwatch subtractive sudah suhu suling sumber suml supaya surat swastini syarat
tabel tahun tajam takaran tamantirto tampak tanaka tangani tanggal tanpa tare tata tebal tekan
tekanan teknis teknisi telah telp telusuran temperature tengah tenggara tentang tera teramati terang
terawang terbesar tercapai terdapat terdiri terkecil terkoreksi terlihat termobath termoelektrik
termometer tersebut tersedia tertelusur tertera tertib terukur test tetesan thermal thermistor
thermobath thermohygro thermohygrobarometer thermohygrometer thermometer thermometers this three thru tidak tiga
timb timbangan timer timur tinggi tingkat tipe titik toledo tongkat traceability tujuh turun type
udara ujung ukur ukuran ulang ulangi uncertainty undakan unggah unit untuk upload uptd urutan usaha
used user utama utara valid value variasi veff verification verifikasi version volume volumetrik
waktu weighing weights yang yogyakarta zero
""".split())

# tidak baku menurut EYD/KBBI, atau salah ketik yang pernah ditemukan
TIDAK_BAKU = {
    "verfikasi": "verifikasi", "penunjukkan": "penunjukan", "diijinkan": "diizinkan", "kelembaban": "kelembapan", "nomer": "nomor",
    "metoda": "metode", "merk": "merek", "plat": "pelat", "standarisasi": "standardisasi", "analisa": "analisis",
    "praktek": "praktik", "obyek": "objek", "sistim": "sistem", "resiko": "risiko", "ijin": "izin",
    "prosentase": "persentase", "aktifitas": "aktivitas", "diatas": "di atas", "dibawah": "di bawah",
    "didalam": "di dalam", "kedalam": "ke dalam", "keatas": "ke atas", "kebawah": "ke bawah",
    "borosilicatte": "borosilicate", "repetability": "repeatability", "repatability": "repeatability",
    "bouyancy": "buoyancy", "inhomogenity": "inhomogeneity",
}
FRASA = {r"\bditanda[ \t]+tangani\b": "ditandatangani", r"\bmenanda[ \t]+tangani\b": "menandatangani"}

POLA = re.compile(r"(?<!\w)[A-Za-z]{4,}(?!\w)")


def kata_dari(teks):
    return {w.casefold() for w in POLA.findall(teks or "")}


def _jarak(a, b):
    """Jumlah salah ketik: huruf kurang, lebih, ganti, atau tertukar."""
    dua, satu = None, list(range(len(b) + 1))
    for i, x in enumerate(a, 1):
        baris = [i]
        for j, y in enumerate(b, 1):
            d = min(satu[j] + 1, baris[-1] + 1, satu[j - 1] + (x != y))
            if dua and j > 1 and x == b[j - 2] and a[i - 2] == y:
                d = min(d, dua[j - 2] + 1)
            baris.append(d)
        dua, satu = satu, baris
    return satu[-1]


def _saran(kata):
    if len(kata) < 5:
        return None
    batas = 2 if len(kata) >= 9 else 1
    dekat = [(_jarak(kata, k), k) for k in KATA if abs(len(k) - len(kata)) <= batas]
    return min((x for x in dekat if x[0] <= batas), default=(0, None))[1]


def periksa(teks, boleh=(), lengkap=True):
    """Daftar (kata, saran) untuk kata yang mirip salah ketik. Kata yang sekadar belum ada di KATA
    bukan temuan. `lengkap=False` (cerapan) juga melewati tulisan yang terpotong."""
    hasil = []
    # kata yang terpotong spasi/baris di PDF ("sert ifikat") tidak dilaporkan
    urut = [w.casefold() for w in re.findall(r"[A-Za-z]+", teks or "")]
    terpotong = {w for a, b in zip(urut, urut[1:]) if a + b in KATA for w in (a, b)}
    for kata in sorted(kata_dari(teks) - KATA - set(boleh) - terpotong):
        if not lengkap and any(k.startswith(kata) for k in KATA):
            continue
        saran = _saran(kata)
        if saran:
            hasil.append((kata, saran))
    return hasil
