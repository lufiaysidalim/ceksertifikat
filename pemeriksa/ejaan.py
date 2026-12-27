"""Pemeriksaan penulisan berdasarkan kata pada sertifikat dan cerapan yang pernah dikirim.

Untuk menambah istilah baru, tambahkan ke KATA.
"""
import re

KATA = frozenset("""
accuracy acuan agustus akhir akibat aktivitas akurasi alat ambient anak analisis angka angkat antara
apakah april asahi atas atau automatic awal baca badan bagian bahan baik baja balai bantul barat
basah batas bawah beban becker bejana benetech berhubungan berikutnya berlaku berlawanan besar
besaran biasa bila borosilicate borosilikat brass brawijaya bsml bsmlyogya buatan buku buoyancy
cakupan calibration calibrations capacity cara casio catatan celah cerapan certificate class classes
coefficient comparator consists correction cukup cycling daerah dalam dari dasar data datar daya
delapan dengan desember determination deviasi diameter dianggap diasumsikan digital digunakan
dilakukan dilarang dimensi dinas dinyatakan diperluas diperlukan direktorat direktur dirjen
ditampilkan ditandatangani diterbitkan diuji diverifikasi diwajibkan dokumen drift duga duran
eccentricity edisi edition eksentrisitas elektronik email empat enam error euramet evaluasi expand
failed faktor februari fluke form gelas glass glassware gmail gravimetri gravimetric gravimetrik
guide guidelines gunakan halaman hanya harus hasil homogenitas humidity huruf hygrolog hygrometer
identitas imbuh indication indonesia industrial inhomogeneity instabilitas instruksi instrument
instruments international interval istimewa iwaki izin jalan jangka januari japan jawa jend jenderal
jenis jika juga juli jumat jumlah juni kabupaten kalibrasi kamis kapasitas kasihan kebenaran kecil
kecuali kedalaman kelas kelembapan kelengkapan kelengkungan kemendag kementerian kemetrologian
kepala kepekaan kepercayaan keputusan kering kerja kesalahan ketelusuran keterangan ketertelusuran
ketidakpastian ketidakpastiannya ketidaktetapan ketinggian ketua khusus kimia kode koef koefisien
komparator kondisi konstruksi konsumen konvensional koperasi koreksi kosong kota kotak kriteria
kubik kuningan laboratorium labu lakukan langsung lantai lebih legal leher lengkap letakkan lima
lingkungan lokasi lolos lutron mail maka maksimal manual manufacturer maret masa mass massa material
maupun mbar measurement measuring media meja melalui melengkung melihat memenuhi memperbaiki
mendatar menengah mengacu menggandakan menggunakan meniskus menit merek metal method methods metode
metrologi mettler mikro minggu minimal mistar mitutoyo model muai muatan naik nama nasional neff
niaga nilai nist nominal nomor nonautomatic november number nusa objek oiml oktober oleh order
overload pada pages panduan pangkal panjang paraf parameter pass pejal pelat pelayanan pembacaan
pembuatan pemenuhan pemeriksaan pemilik pengelolaan penggunaan pengosongan pengujian pengukuran
penimbangan penunjukan penyelia penyeliaan penyetel penyimpan penyimpanan perawatan perbandingan
perdagangan perhitungan periksa perindustrian perlengkapan perlindungan permukaan persentase
persyaratan perubahan pesanan petugas pilih pktn point posisi practical praktik probe prosedur
publication rabu range rata raya readability reader recommendation reference referensi regional
rentang repeatability resiprokal resolusi resolution results resume risiko rotronic ruang ruangan
rules saat sabtu salib sampai samping satu satuan schott sebenarnya secara sedikit sekitar sekon
selasa sembilan senin sensitivitas sensor september sepuluh seri serial sert sertif sertifikasi
sertifikat sesuai setelah setting sidang silicon silinder simpangan single sisi sistem skala snsu
sorong special spesifikasi stainless standar standard standardisasi status steel stopwatch
subtractive sudah suhu suling sumber suml supaya swastini syarat tabel tahun takaran tamantirto
tanaka tangani tanggal tare tata tebal tekan tekanan teknis teknisi telah telp telusuran temperature
tengah tenggara tentang terdapat terdiri terkecil terkoreksi terlihat termoelektrik termometer
tersebut tersedia tertelusur tertera tertib test tetesan thermal thermistor thermobath thermohygro
thermohygrobarometer thermohygrometer thermometer this thru tidak tiga timb timbangan timer timur
tinggi tingkat tipe titik toledo tongkat traceability tujuh turun type udara ujung ukur ukuran ulang
uncertainty unggah unit untuk upload uptd usaha user utama utara valid value veff verification
verifikasi version volume volumetrik waktu weighing weights yang yogyakarta zero
""".split())

# tidak baku menurut EYD/KBBI, atau salah ketik yang pernah ditemukan
TIDAK_BAKU = {
    "verfikasi": "verifikasi", "penunjukkan": "penunjukan", "kelembaban": "kelembapan", "nomer": "nomor",
    "metoda": "metode", "merk": "merek", "plat": "pelat", "standarisasi": "standardisasi", "analisa": "analisis",
    "praktek": "praktik", "obyek": "objek", "sistim": "sistem", "resiko": "risiko", "ijin": "izin",
    "prosentase": "persentase", "aktifitas": "aktivitas", "diatas": "di atas", "dibawah": "di bawah",
    "didalam": "di dalam", "kedalam": "ke dalam", "keatas": "ke atas", "kebawah": "ke bawah",
    "borosilicatte": "borosilicate", "bouyancy": "buoyancy", "inhomogenity": "inhomogeneity",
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
