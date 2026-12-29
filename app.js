"use strict";
const VERSI = "b0.062";
const $ = (s) => document.querySelector(s);
const IKON = { OK: "✅", BEDA: "❌", CEK: "⚠️", NA: "➖", MANUAL: "☑️" };
// temuan merah yang salahnya di kartu order, cerapan, atau surat keterangan diberi tanda oranye
const rupa = (x) => (x.status === "BEDA" && x.asal === "lain" ? "LAIN" : x.status);
const tandaHasil = (x) => (rupa(x) === "LAIN" ? el("span", { class: "silang-lain", title: "Kartu order / cerapan / surat keterangan" }, "✖\uFE0E") : IKON[x.status]);

// ---------------------------------------------------------------- hubungan dengan Python
const worker = new Worker(`./worker.js?v=${VERSI}`, { type: "module" });
const antre = new Map();
let nomor = 0, siap = false, sibuk = false, info = null, hasilKode = null, pesanHasil = "";

function panggil(op, argumen, berkas) {
  return new Promise((ok, gagal) => {
    antre.set(++nomor, { ok, gagal });
    worker.postMessage({ id: nomor, op, argumen, berkas });
  });
}

worker.onmessage = async ({ data }) => {
  const status = $("#status");
  if (data.kabar) return;  // selama memuat, cukup jendela "Mempersiapkan sistem"
  else if (data.gagal) { tutupMemuat(); status.hidden = false; status.className = "pesan salah"; status.textContent = `Gagal memuat (v ${VERSI}): ${data.gagal}`; }
  else if (data.siap) {
    info = await panggil("info");
    siap = true;
    tutupMemuat();
    if (info.versi !== `v ${VERSI}`) {  // sebagian file di GitHub masih versi lama
      status.hidden = false;
      status.className = "pesan salah";
      status.textContent = `File belum lengkap diperbarui: tampilan v ${VERSI}, tetapi folder "pemeriksa" masih ${info.versi}. ` +
        'Unggah ulang folder "pemeriksa" (folder yang berisi file .py) ke GitHub.';
    }
    buka(halamanKini);
  } else {
    const p = antre.get(data.id);
    antre.delete(data.id);
    if (data.salah) p.gagal(new Error(data.salah)); else p.ok(data.isi);
  }
};
worker.onerror = (e) => {
  tutupMemuat();
  $("#status").hidden = false;
  $("#status").className = "pesan salah";
  $("#status").textContent = `Mesin pemeriksa berhenti (v ${VERSI}): ${e.message || "muat ulang halaman"}`;
};

// ---------------------------------------------------------------- pembuat elemen
function el(tag, atribut = {}, ...anak) {
  const e = document.createElement(tag);
  for (const [k, v] of Object.entries(atribut)) {
    if (k.startsWith("on")) e.addEventListener(k.slice(2), v);
    else if (v !== false && v != null) e.setAttribute(k, v === true ? "" : v);
  }
  e.append(...anak.flat().filter((x) => x != null && x !== false));
  return e;
}
const tombol = (teks, aksi, atribut = {}) =>
  el("button", { type: "button", class: "tombol", onclick: (e) => { e.preventDefault(); jalankan(aksi); }, ...atribut }, teks);
const pesan = (teks, jenis = "") => el("div", { class: `pesan ${jenis}` }, teks);
const tabel = (kepala, baris, kelas = []) => el("div", { class: "gulung" }, el("table", {},
  el("tr", {}, kepala.map((k) => el("th", {}, k))),
  baris.map((b, i) => el("tr", { class: kelas[i] }, b.map((s) => el("td", {}, s))))));
// stabilo: kuning = ragu-ragu, merah = tidak sesuai
const sorot = (b, k) => b.sorot?.[k]
  ? b.sorot[k].map(([teks, kena]) => (kena ? el("mark", { class: rupa(b) }, teks) : teks)) : String(b[k]);
const tabelUji = (kelompok) => (kelompok.length ? kelompok.flatMap(([nama, kepala, baris]) => [
  nama ? el("div", { class: "jenis-uji" }, nama) : null,
  el("table", { class: "uji" }, el("tr", {}, kepala.map((k) => el("th", {}, k))),
    baris.map((r) => el("tr", {}, r.map(([teks, s]) => el("td", {}, s ? el("mark", { class: s }, teks) : teks))))),
]) : "-");

function tabelPeriksa(baris, temuan = []) {
  // hasil pengujian + ketidakpastian: 25-26 (sertifikat) dan 43-44 (surat keterangan)
  const punyaTabel = (no) => Boolean(baris.find((b) => b.no === no)?.tabel);
  const gabungan = (no) => (no === 26 || no === 44) && punyaTabel(no - 1);
  return el("div", { class: "gulung" }, el("table", { class: "periksa" },
    el("tr", {}, ["No", "Poin", "Hasil", "Catatan", "Kartu order", "Cerapan", "Sertifikat / SK"].map((k) => el("th", {}, k))),
    baris.map((b) => {
      let sel;
      if ((b.no === 25 || b.no === 43) && punyaTabel(b.no)) {  // kedua baris digabung, berisi tabel hasil
        sel = [b.sisi_cp, b.sisi_ks].map((k) => el("td", { class: "hasil-uji", rowSpan: baris.some((x) => x.no === b.no + 1) ? 2 : 1 }, ...[tabelUji(k)].flat().filter(Boolean)));
      } else sel = gabungan(b.no) ? [] : [el("td", {}, sorot(b, "cp")), el("td", {}, sorot(b, "ks"))];
      return el("tr", { class: rupa(b) }, el("td", {}, String(b.no)), el("td", {}, b.poin), el("td", {}, tandaHasil(b)),
        // ubah catatan hanya lewat tabel "Sembunyikan / hapus temuan"; di sini ikut berubah
        el("td", { class: "catatan", ...(b.kunci ? { "data-catatan": b.kunci } : {}) }, b.catatan),
        el("td", {}, sorot(b, "ko")), ...sel);
    })));
}
const jumlah = (t) => `❌ ${t.filter((x) => x.status === "BEDA").length}  ⚠️ ${t.filter((x) => x.status === "CEK").length}`;

// ---------------------------------------------------------------- pop-up pesan dan konfirmasi, di tengah layar
let jamNotif = null;
// tidak menggeser halaman; hilang sendiri (pesan panjang lebih lama), bisa juga diklik agar hilang
function notif(teks, jenis = "baik") {
  const n = $("#notif");
  clearTimeout(jamNotif);
  n.className = jenis;
  n.textContent = teks;
  n.hidden = false;
  jamNotif = setTimeout(() => { n.hidden = true; },
    Math.min(12000, (jenis === "salah" ? 4000 : 2500) + teks.length * 40));
}
// pengganti confirm() bawaan browser, yang muncul di atas dengan tulisan alamat situs
function konfirmasi(teks) {
  return new Promise((jawab) => {
    const selesaikan = (ya) => { d.close(); d.remove(); jawab(ya); };
    const batal = el("button", { type: "button", class: "tombol", onclick: () => selesaikan(false) }, "Batal");
    const d = el("dialog", { id: "tanya", "aria-label": "Konfirmasi" }, el("p", {}, teks),
      el("div", { class: "jawab" }, batal,
        el("button", { type: "button", class: "tombol utama", onclick: () => selesaikan(true) }, "Ya")));
    d.addEventListener("cancel", (e) => { e.preventDefault(); selesaikan(false); }); // tombol Esc
    $("#notif").hidden = true;
    document.body.append(d);
    d.showModal();
    batal.focus(); // tombol Enter yang tidak sengaja tidak menghapus apa pun
  });
}
// hasil suatu perubahan; gagal = nama PDF yang tidak bisa ditulis
const selesai = (teks, gagal = []) => notif(gagal.length ? `${teks} Tetapi PDF belum diperbarui: ${gagal.join(", ")}` : teks,
  gagal.length ? "salah" : "baik");

async function jalankan(aksi) {
  try { await aksi(); } catch (e) { notif(e.message, "salah"); }
}

// ---------------------------------------------------------------- jendela proses
let jam = null;
function bukaLapis(judul, hitung = "") {
  if ($("#lapis").hidden) {
    const mulai = Date.now();
    $("#lama").textContent = "";
    jam = setInterval(() => { $("#lama").textContent = `(${Math.round((Date.now() - mulai) / 1000)} detik)`; }, 1000);
    $("#lapis").hidden = false;
    $("#bingkai").inert = true; // menu dan tombol tidak aktif, juga lewat papan ketik
    sibuk = true;
  }
  $("#judul").textContent = judul;
  $("#hitung").textContent = hitung;
}
function tutupLapis() {
  clearInterval(jam);
  $("#lapis").hidden = true;
  $("#bingkai").inert = false;
  sibuk = false;
}
async function dengan(judul, kerja) {
  $("#bingkai").inert = true; // klik ganda tetap tercegah
  sibuk = true;
  const tunggu = setTimeout(() => bukaLapis(judul), 500);
  try { return await kerja(); } finally { clearTimeout(tunggu); tutupLapis(); }
}
// pekerjaan besar (menyusun file): jendela langsung muncul dan bertahan sampai file siap
async function sedangDiproses(rincian, kerja) {
  const mulai = Date.now();
  $("#notif").hidden = true; // pesan lama tidak menumpuk di atas jendela
  bukaLapis("Sedang diproses", rincian);
  try {
    const hasil = await kerja();
    await new Promise((ok) => setTimeout(ok, 800 - (Date.now() - mulai))); // agar tidak hanya berkedip
    return hasil;
  } finally { tutupLapis(); }
}
addEventListener("beforeunload", (e) => { if (sibuk) e.preventDefault(); });

// selama mesin pemeriksa dimuat: jendela di tengah, bukan pita di atas halaman
let jamMemuat = null;
function bukaMemuat() {
  bukaLapis("Mempersiapkan sistem");
  sibuk = false; // halaman boleh dimuat ulang tanpa ditanya
  jamMemuat = setTimeout(() => { $("#hitung").textContent = "Pertama kali bisa beberapa menit."; }, 15000);
}
function tutupMemuat() {
  clearTimeout(jamMemuat);
  tutupLapis();
}

const JUDUL = { "kartu order": "Analisa Data Kartu Order", cerapan: "Analisa Data Cerapan",
  sertifikat: "Analisa Data Sertifikat", "surat keterangan": "Analisa Data Surat Keterangan",
  validasi: "Validasi Antar Data", "validasi ulang": "Validasi Ulang Data", laporan: "Membuat Dokumen Laporan" };

function tampilTahap(r) {
  let hitung = "";
  if (r.tahap === "validasi ulang") hitung = r.dari
    ? `${r.ke} dari ${r.dari} dokumen · ${r.sub}`
    : "Tidak ada temuan merah yang perlu divalidasi ulang";
  else if (r.tahap === "validasi") hitung = `${r.ke} dari ${r.dari} sub order · ${r.sub}`;
  else if (r.tahap === "kartu order") hitung = `order ${r.sub}`;
  else if (r.dari) hitung = `${r.ke} dari ${r.dari} ${r.tahap} · ${r.sub}`;
  bukaLapis(JUDUL[r.tahap] || r.pesan, hitung);
}

// ---------------------------------------------------------------- unduhan
function simpanBerkas({ nama, data }) {
  const tipe = nama.endsWith(".pdf") ? "application/pdf" : nama.endsWith(".json") ? "application/json" : "text/csv";
  const a = el("a", { href: URL.createObjectURL(new Blob([data], { type: tipe })), download: nama });
  document.body.append(a);
  a.click();
  a.remove();
  setTimeout(() => URL.revokeObjectURL(a.href), 60000);
  notif(`Selesai. ${nama} diunduh.`);
}
const unduh = (teks, op, argumen) => tombol(teks, async () =>
  simpanBerkas(await sedangDiproses(`Menyiapkan file: ${teks.replace(/^Unduh /, "").replace("Cadangkan data", "cadangan data")}`, () => panggil(op, argumen))));

// ---------------------------------------------------------------- temuan: sembunyikan, hapus, kembalikan
async function terapkanAksi(temuan, aksi) {
  const gagal = await dengan("Memperbarui laporan", () => panggil("atur", { temuan, aksi }));
  await buka(halamanKini, true);
  const kata = { sembunyi: "disembunyikan", hapus: "dihapus", permanen: "dihapus permanen" }[aksi] || "dikembalikan";
  selesai(`${temuan.length} temuan ${kata}.`, gagal);
}

// catatan temuan yang bisa diubah
function selCatatan(x) {
  const kotak = el("div", { "data-temuan": x.kunci });
  const simpan = async (teks) => {
    const tombolnya = [...kotak.querySelectorAll("button")];
    tombolnya.forEach((t) => { t.disabled = true; });
    let r;
    try { r = await panggil("ubah_catatan", { temuan: [x], teks }); }
    finally { tombolnya.forEach((t) => { t.disabled = false; }); }
    // kotak temuan ini di tabel lain ikut diperbarui
    document.querySelectorAll(`[data-temuan="${x.kunci}"]`).forEach((k) => k.ganti(teks));
    const baru = teks || (x.asli ?? x.catatan);
    document.querySelectorAll(`[data-catatan="${x.kunci}"]`).forEach((k) => k.replaceChildren(baru));
    document.querySelectorAll(`.deret-simpanan[data-order="${x.order}"]`).forEach((d) => d.isi(r));
    selesai(teks ? "Catatan disimpan." : "Catatan asli dikembalikan.", r.gagal);
  };
  kotak.ganti = (teks) => {
    const asli = x.asli ?? x.catatan;
    if (teks && teks !== asli.trim()) Object.assign(x, { catatan: teks, asli });
    else { x.catatan = asli; delete x.asli; }
    tampil();
  };
  const tampil = () => kotak.replaceChildren(...[
    el("span", { class: "isi-catatan" }, x.catatan),
    x.asli != null ? el("span", { class: "diubah", title: `Catatan asli: ${x.asli}` }, "(diubah)") : null,
    tombol("✏️ Ubah", ubah, { class: "tombol mini" })].filter(Boolean));
  const ubah = () => {
    const teks = el("textarea", { rows: 3, maxlength: 400, "aria-label": "Catatan" });
    teks.value = x.catatan;
    const kirim = async () => {
      if (!teks.value.trim()) throw new Error("Catatan tidak boleh kosong.");
      await simpan(teks.value.trim());
    };
    teks.addEventListener("keydown", (e) => {
      if (e.key === "Escape") tampil();
      if (e.key === "Enter" && (e.ctrlKey || e.metaKey)) jalankan(kirim);
    });
    kotak.replaceChildren(...[teks,
      tombol("Simpan", kirim, { class: "tombol mini utama" }), tombol("Batal", tampil, { class: "tombol mini" }),
      x.asli != null ? tombol("Kembalikan catatan asli", () => simpan(""), { class: "tombol mini" }) : null,
    ].filter(Boolean));
    teks.focus();
  };
  tampil();
  return kotak;
}

// tabel dengan kotak centang dan deretan tombol yang menempel di atas selama tabel digulir.
// atas: deretan tombol tambahan di atas tombol pilihan.
// tombolnya: [teks, yang kena (dipilih) => daftar temuan, aksi, pertanyaan (n) => teks]
function tabelTemuan(isi, tombolnya, bisaUbah = false, atas = null) {
  const pilih = isi.map(() => el("input", { type: "checkbox", "aria-label": "pilih" }));
  const semua = el("input", { type: "checkbox", "aria-label": "pilih semua" });
  const dipilih = () => isi.filter((_, i) => pilih[i].checked);
  const terpilih = el("span", { class: "redup" });
  const deret = tombolnya.map(([teks, kena, aksi, tanya]) => {
    const b = tombol(teks, async () => {
      const daftar = kena(dipilih());
      if (!daftar.length || (tanya && !await konfirmasi(tanya(daftar.length)))) return;
      await terapkanAksi(daftar, aksi);
    });
    b.perbarui = () => { b.disabled = !kena(dipilih()).length; };
    return b;
  });
  const perbarui = () => {
    const n = dipilih().length;
    terpilih.textContent = n ? `${n} dipilih` : "";
    semua.checked = n === isi.length;
    semua.indeterminate = n > 0 && n < isi.length;
    deret.forEach((b) => b.perbarui());
  };
  pilih.forEach((p) => p.addEventListener("change", perbarui));
  semua.addEventListener("change", () => { pilih.forEach((p) => { p.checked = semua.checked; }); perbarui(); });
  perbarui();
  const t = tabel([semua, "Sub order", "Hasil", "Poin", "Catatan"],
    isi.map((x, i) => [pilih[i], x.sub, tandaHasil(x), `${x.no}. ${x.poin}`, bisaUbah ? selCatatan(x) : x.catatan]),
    isi.map((x) => (x.disembunyikan ? "sembunyi" : rupa(x))));
  return el("div", {}, el("div", { class: "alat-temuan" }, atas, deret, terpilih), t);
}

async function keAwal(order, n) {
  if (!await konfirmasi(`Kembalikan ${order ? `order ${order}` : "SEMUA order"} ke pemeriksaan awal?\n\n` +
    `${n} temuan yang diubah manual (disembunyikan, dihapus termasuk hapus permanen, atau catatannya diganti) ` +
    "akan kembali seperti hasil pemeriksaan semula. Masih bisa dibatalkan dengan tombol Kembali sebelumnya.")) return false;
  const gagal = await dengan("Mengembalikan ke awal", () => panggil("kembalikan_awal", { order }));
  await buka(halamanKini, true);
  selesai("Sudah kembali ke pemeriksaan awal.", gagal);
  return true;
}
const tombolAwal = (teks, order, n) => tombol(teks, () => keAwal(order, n), { class: "tombol", disabled: !n });

const IKON_GESER = {
  mundur: "M9 14 4 9l5-5M4 9h10.5a5.5 5.5 0 0 1 0 11H11",
  maju: "M15 14l5-5-5-5M20 9H9.5a5.5 5.5 0 0 0 0 11H13",
};
function ikon(jalur) {
  const svg = document.createElementNS("http://www.w3.org/2000/svg", "svg");
  svg.setAttribute("viewBox", "0 0 24 24");
  svg.setAttribute("aria-hidden", "true");
  const p = document.createElementNS(svg.namespaceURI, "path");
  p.setAttribute("d", jalur);
  svg.append(p);
  return svg;
}
function tombolGeser(t, arah, teks) {
  return tombol(ikon(IKON_GESER[arah]), async () => {
    const gagal = await dengan("Memperbarui laporan", () => panggil("geser", { order: t.order, arah }));
    await buka(halamanKini, true);
    selesai(`Kembali ke simpanan ${arah === "mundur" ? "sebelumnya" : "setelahnya"}.`, gagal);
  }, { class: "tombol ikon", title: teks, "aria-label": teks, disabled: !t[arah] });
}

// id: pengenal agar kotak "telah dihapus" tetap terbuka setelah halaman digambar ulang
function kelola(t, id) {
  const urutan = (a, b) => a.order.localeCompare(b.order) || a.sub.localeCompare(b.sub) || a.no - b.no;
  const isi = [...t.tampil, ...t.sembunyi.map((x) => ({ ...x, disembunyikan: true }))].sort(urutan);
  const tampil = (d) => d.filter((x) => !x.disembunyikan);
  const ragu = (d) => d.filter((x) => x.status === "CEK");
  const raguTersembunyi = ragu(isi).filter((x) => x.disembunyikan);
  const tombolRagu = !ragu(tampil(isi)).length && raguTersembunyi.length
    ? ["Kembalikan semua ragu", () => raguTersembunyi, null]
    : ["Sembunyikan semua ragu", () => ragu(tampil(isi)), "sembunyi",
      (n) => `Sembunyikan ${n} temuan ragu-ragu (kuning)?`];
  const atas = el("div", { class: "deret-simpanan", "data-order": t.order });
  atas.isi = (keadaan) => {
    Object.assign(t, { ubahan: keadaan.ubahan, mundur: keadaan.mundur, maju: keadaan.maju });
    atas.replaceChildren(tombolGeser(t, "mundur", "Kembali sebelumnya"), tombolGeser(t, "maju", "Kembali setelahnya"),
      tombolAwal("Kembalikan awal", t.order, t.ubahan));
  };
  atas.isi(t);
  return el("div", {},
    isi.length ? tabelTemuan(isi, [
      ["Sembunyikan pilihan", tampil, "sembunyi"],
      ["Tampilkan pilihan", (d) => d.filter((x) => x.disembunyikan), null],
      ["Hapus pilihan", (d) => d, "hapus"],
      tombolRagu,
      ["Hapus semua ragu", () => ragu(isi), "hapus",
        (n) => `Hapus ${n} temuan ragu-ragu (kuning)?\n\nMasih bisa dikembalikan dari "Temuan yang dihapus".`],
    ], true, atas) : [atas, pesan("Tidak ada temuan yang tampil.", "baik")],
    t.hapus.length ? el("details", { class: "terhapus", "data-kunci": `hapus-${id}` },
      el("summary", {}, `Temuan yang dihapus (${t.hapus.length})`),
      tabelTemuan([...t.hapus].sort(urutan), [
        ["Kembalikan pilihan", (d) => d, null],
        ["Hapus permanen", (d) => d, "permanen",
          (n) => `Hapus permanen ${n} temuan?\n\nHanya bisa dikembalikan lewat Kembali sebelumnya atau Kembalikan awal.`],
      ])) : null);
}

// ---------------------------------------------------------------- area tarik dan taruh file (PC)
// bungkus input file: bisa ditaruhi file, dan nama file yang terpilih dicantumkan
function areaTaruh(input) {
  const banyak = input.multiple;
  const akhiran = input.accept.split(",")[0];  // ".pdf" atau ".json"
  const daftar = el("div", { class: "terpilih" });
  const area = el("div", { class: "taruh" }, input,
    el("span", { class: "petunjuk" }, `atau tarik file ${akhiran.slice(1).toUpperCase()} ke kotak ini`), daftar);
  const tulis = () => {
    daftar.textContent = [...input.files].map((f) => f.name).join(", ");
  };
  input.addEventListener("change", tulis);
  area.addEventListener("dragover", (e) => {
    if (!e.dataTransfer.types.includes("Files")) return;
    e.preventDefault();
    e.dataTransfer.dropEffect = "copy";
    area.classList.add("di-atas");
  });
  area.addEventListener("dragleave", (e) => { if (!area.contains(e.relatedTarget)) area.classList.remove("di-atas"); });
  area.addEventListener("drop", (e) => {
    if (!e.dataTransfer.types.includes("Files")) return;
    e.preventDefault();
    area.classList.remove("di-atas");
    const semua = [...e.dataTransfer.files];
    const cocok = semua.filter((f) => f.name.toLowerCase().endsWith(akhiran));
    if (cocok.length < semua.length) notif(`Hanya file ${akhiran} yang dipakai, ${semua.length - cocok.length} file dilewati.`, "salah");
    if (!cocok.length) return;
    if (!banyak && cocok.length > 1) notif(`Kotak ini hanya untuk 1 file. Yang dipakai: ${cocok[0].name}`, "salah");
    // kotak banyak file: taruhan berikutnya menambah, file yang sama tidak digandakan
    const kunci = (f) => `${f.name}|${f.size}`;
    const baru = banyak ? [...new Map([...input.files, ...cocok].map((f) => [kunci(f), f])).values()] : [cocok[0]];
    const dt = new DataTransfer();
    baru.forEach((f) => dt.items.add(f));
    input.files = dt.files;
    tulis();
  });
  return area;
}
// file yang meleset dari kotak tidak boleh membuat browser membuka PDF dan meninggalkan aplikasi
for (const jenis of ["dragover", "drop"]) {
  addEventListener(jenis, (e) => {
    if (!e.dataTransfer.types.includes("Files") || e.defaultPrevented) return;
    e.preventDefault();
    e.dataTransfer.dropEffect = "none";
  });
}

// ---------------------------------------------------------------- halaman
const pilihan = { urut: null, cari: "", saring: "Semua", bulan: "", order: "",
  terbuka: new Set(), rinci: new Set() };
// nama dan NIP hanya diingat di browser ini, tidak ikut ke GitHub
const bacaPetugas = () => { try { return JSON.parse(localStorage.getItem("kuhpv")) || {}; } catch { return {}; } };

function kendali(cari, saring) {
  const k = [];
  if (cari) k.push(el("label", {}, "Cari nomor order"), el("input", { type: "text", value: pilihan.cari,
    onchange: (e) => { pilihan.cari = e.target.value.trim(); buka(halamanKini); } }));
  k.push(el("label", {}, "Urutkan"), el("select", { onchange: (e) => { pilihan.urut = e.target.value; buka(halamanKini); } },
    info.urutan.map((u) => el("option", { selected: u === (pilihan.urut || info.urutan[0]) }, u))));
  if (saring) k.push(el("label", {}, "Tampilkan"), el("select", { onchange: (e) => { pilihan.saring = e.target.value; buka(halamanKini); } },
    ["Semua", "Hanya ❌", "Hanya ⚠️"].map((s) => el("option", { selected: s === pilihan.saring }, s))));
  return k;
}
const urut = () => pilihan.urut || info.urutan[0];

let formulir = null; // dipertahankan agar file terpilih tidak hilang saat pindah menu
function buatFormulir() {
  const berkas = (id, teks, banyak) => [el("label", { for: id }, teks),
    areaTaruh(el("input", { type: "file", id, accept: ".pdf,application/pdf", multiple: banyak }))];
  const f = el("form", { onsubmit: (e) => e.preventDefault() },
    el("label", { for: "order" }, "Nomor order"),
    el("input", { type: "text", id: "order", placeholder: "contoh: 27.001-01", maxlength: 10, autocapitalize: "characters",
    autocomplete: "off", name: `order-${Date.now()}`, spellcheck: "false" }),
    berkas("ko", "Kartu order (1 PDF, wajib)", false),
    berkas("cp", "Cerapan pengujian (boleh banyak sekaligus)", true),
    berkas("ks", "Konsep sertifikat (boleh banyak sekaligus)", true),
    berkas("sk", "Konsep surat keterangan (boleh banyak sekaligus)", true),
    el("div", { class: "redup" }, "PDF, paling besar 50 MB per file."),
    tombol("Proses", proses, { class: "tombol utama", id: "proses" }),
    tombol("Kosongkan formulir", () => { formulir = null; hasilKode = null; buka("Evaluasi Baru"); }));
  return f;
}

async function proses() {
  const order = formulir.querySelector("#order").value.trim().toUpperCase();
  const argumen = { order, ko: "", cp: [], ks: [], sk: [] };
  const berkas = [];
  for (const jenis of ["ko", "cp", "ks", "sk"]) {
    [...formulir.querySelector(`#${jenis}`).files].forEach((file, i) => {
      if (file.size > 50e6) throw new Error(`${file.name} lebih dari 50 MB.`);
      const jalur = `/tmp/unggah/${jenis}/${i}/${file.name}`;
      berkas.push([jalur, file]);
      if (jenis === "ko") argumen.ko = jalur; else argumen[jenis].push(jalur);
    });
  }
  if (!(order && argumen.ko && (argumen.ks.length || argumen.sk.length)))
    throw new Error("Wajib: nomor order, kartu order, dan konsep sertifikat atau surat keterangan.");
  if (!/^V?\d{2}\.\d{3}-\d{2}$/.test(order))
    throw new Error("Format nomor order harus 00.000-00 atau V00.000-00, contoh 27.001-01.");
  hasilKode = null;
  await dengan("Menerima file", async () => {
    bukaLapis("Menerima file", `${berkas.length} file`);
    await panggil("mulai", argumen, berkas);
    let r = await panggil("maju");
    let tahap = "";
    while (!r.selesai) {
      tampilTahap(r);
      // tahap validasi sangat cepat: tahan sebentar supaya judulnya sempat terbaca
      const jeda = r.tahap !== tahap ? 600 : r.tahap.startsWith("validasi") ? 250 : 0;
      if (jeda) await new Promise((lanjut) => setTimeout(lanjut, jeda));
      tahap = r.tahap;
      r = await panggil("maju");
    }
    hasilKode = r.kode;
    pesanHasil = r.peringatan;
  });
  await buka("Evaluasi Baru");
  $("#kesimpulan")?.scrollIntoView({ behavior: "smooth" });
}

// dipakai bersama oleh Evaluasi Baru dan Riwayat Evaluasi, agar tampilan dan tombolnya sama
function ringkasanOrder(h) {
  const n = (s, k) => String(s.jumlah[k]);
  return [el("div", { class: "redup" }, `Diperiksa: ${h.waktu}`),
    tabel(["Sub order", ...["OK", "BEDA", "CEK", "NA", "MANUAL"].map((k) => IKON[k])],
      h.sub.map((s) => [s.sub, n(s, "OK"), n(s, "BEDA"), n(s, "CEK"), n(s, "NA"), n(s, "MANUAL")])),
    h.masalah.map((m) => pesan(m))];
}
const kotakTemuan = (h, id) => el("details", { "data-kunci": `kelola-${id}` },
  el("summary", {}, "Sembunyikan / hapus temuan"), kelola(h, id));
const tabelSub = (h, id) => h.sub.map((s) => el("details", { "data-kunci": `sub-${id}-${s.sub}`, open: s.jumlah.BEDA > 0 },
  el("summary", {}, `${s.sub}  |  ❌ ${s.jumlah.BEDA}  ⚠️ ${s.jumlah.CEK}`),
  tabelPeriksa(s.baris, [...h.tampil, ...h.sembunyi])));

async function hasil() {
  const h = await panggil("evaluasi", { kode: hasilKode });
  return [el("h2", { id: "kesimpulan" }, `Kesimpulan order ${h.order}`), ringkasanOrder(h),
    pesanHasil ? pesan(pesanHasil) : null,
    unduh("Unduh laporan PDF", "pdf", { jenis: "evaluasi", kunci: hasilKode }),
    kotakTemuan(h, "baru"), tabelSub(h, "baru")];
}

// satu order di Riwayat; isinya baru dibaca saat kotaknya dibuka
async function kotakRiwayat(r, hapus) {
  const badan = el("div", {});
  const isi = async () => {
    const h = await panggil("evaluasi", { kode: r.kode });
    const rinci = el("div", {});
    const gambar = () => {
      const buka = pilihan.rinci.has(r.kode);
      detail.textContent = buka ? "Tutup detail" : "Detail";
      detail.setAttribute("aria-expanded", buka);
      rinci.replaceChildren(...(buka ? tabelSub(h, r.kode) : []));
    };
    const detail = tombol("Detail", () => {
      if (!pilihan.rinci.delete(r.kode)) pilihan.rinci.add(r.kode);
      gambar();
    });
    gambar();
    badan.replaceChildren(...[el("h3", {}, `Order ${h.order}`), ringkasanOrder(h),
      unduh("Unduh laporan PDF", "pdf", { jenis: "evaluasi", kunci: r.kode }),
      kotakTemuan(h, r.kode), detail, rinci].flat(3));
  };
  const kotak = el("details", { "data-kunci": r.kode },
    el("summary", {}, `${r.order}  |  ${r.waktu}  |  ${r.sub.length} alat  |  ${jumlah(r.tampil)}`, hapus), badan);
  if (pilihan.terbuka.has(r.kode)) { await isi(); kotak.open = true; }
  kotak.addEventListener("toggle", () => {
    if (!kotak.open) { pilihan.terbuka.delete(r.kode); return; }
    pilihan.terbuka.add(r.kode);
    if (!badan.childNodes.length) jalankan(isi);
  });
  return kotak;
}

const HALAMAN = {
  async "Evaluasi Baru"() {
    formulir ||= buatFormulir();
    formulir.querySelector("#proses").disabled = !siap;
    return [el("h2", {}, "Evaluasi Baru"), formulir, siap && hasilKode !== null ? await hasil() : null];
  },

  async "Riwayat Evaluasi"() {
    const semua = (await panggil("daftar_riwayat", { urut: urut() })).filter((r) => r.order.includes(pilihan.cari));
    const ganda = await panggil("order_ganda");
    const gabung = tombol("Gabung order sama", async () => {
      if (!await konfirmasi(`Gabungkan evaluasi order ${ganda.join(", ")}?\n\nSub order yang diperiksa lebih dari sekali hanya memakai hasil terbaru. ` +
        "Versi lamanya dihapus dan tidak bisa dikembalikan.")) return;
      await dengan("Menggabungkan laporan", () => panggil("gabung"));
      hasilKode = null;
      await buka(halamanKini, true);
      selesai(`Order ${ganda.join(", ")} sudah digabung.`);
    }, { class: "tombol utama", disabled: !ganda.length });
    return [el("h2", {}, "Riwayat Evaluasi"),
      el("div", {}, gabung), el("div", { class: "redup" }, ganda.length ?
        `Order yang dievaluasi lebih dari sekali: ${ganda.join(", ")}` : "Tidak ada order ganda."),
      kendali(true), semua.length ? null : pesan("Belum ada evaluasi."),
      (await Promise.all(semua.map(async (r) => el("div", { class: "baris-riwayat" },
        await kotakRiwayat(r, tombol("Hapus", async () => {
          if (!await konfirmasi(`Hapus evaluasi ${r.order} (${r.waktu}, ${r.sub.length} alat)?\n\n` +
            "Datanya juga hilang dari Daftar Order dan Laporan Bulanan. Tidak bisa dikembalikan.")) return;
          await dengan("Menghapus", () => panggil("hapus_evaluasi", { kode: r.kode }));
          if (r.kode === hasilKode) hasilKode = null;
          await buka(halamanKini, true);
          selesai(`Evaluasi ${r.order} dihapus.`);
        }, { class: "tombol hapus" }))))))];
  },

  async "Daftar Order"() {
    const status = { "Semua": ["BEDA", "CEK"], "Hanya ❌": ["BEDA"], "Hanya ⚠️": ["CEK"] }[pilihan.saring];
    const saring = (t) => t.filter((x) => status.includes(x.status));
    const orders = (await panggil("daftar_order", { urut: urut() })).filter((o) => o.order.includes(pilihan.cari))
      .map((o) => ({ ...o, tampil: saring(o.tampil), sembunyi: saring(o.sembunyi), hapus: saring(o.hapus) }))
      .filter((o) => pilihan.saring === "Semua" || o.tampil.length || o.sembunyi.length || o.hapus.length);
    return [el("h2", {}, "Daftar Order"),
      el("div", { class: "redup" }, "Hasil terbaru tiap sub order. Hanya ❌ dan ⚠️ yang dirinci."),
      kendali(true, true), orders.length ? null : pesan("Belum ada order."),
      orders.map((o) => el("details", { "data-kunci": o.order },
        el("summary", {}, `${o.order}  |  ${o.alat} alat  |  terakhir ${o.waktu}`),
        el("p", {}, jumlah(o.tampil)), kelola(o, o.order),
        unduh("Unduh laporan order (PDF)", "pdf", { jenis: "order", kunci: o.order }))),
      orders.length ? [unduh("Unduh rekap semua order (PDF)", "pdf", { jenis: "rekap" }),
        unduh("Unduh CSV (Excel)", "csv_temuan", { jenis: "order" })] : null];
  },

  async "Laporan Bulanan"() {
    const b = await panggil("bulanan", { bulan: pilihan.bulan, urut: urut() });
    if (!b.bulan) return [el("h2", {}, "Laporan Bulanan"), pesan("Belum ada evaluasi.")];
    const bermasalah = b.order.filter((o) => o.tampil.length).length;
    return [el("h2", {}, "Laporan Bulanan"),
      el("div", { class: "redup" }, "Satu order masuk ke bulan pemeriksaan terakhirnya. Hanya order yang masih punya ❌ atau ⚠️."),
      el("label", {}, "Bulan evaluasi"),
      el("select", { onchange: (e) => { pilihan.bulan = e.target.value; buka(halamanKini); } },
        b.pilihan.map((p) => el("option", { value: p.kunci, selected: p.kunci === b.bulan }, p.nama))),
      kendali(false),
      b.order.map((o) => el("details", { "data-kunci": o.order },
        el("summary", {}, `${o.order}  |  terakhir ${o.waktu}`), el("p", {}, jumlah(o.tampil)), kelola(o, o.order))),
      el("p", {}, `${b.jumlah_order} order dievaluasi, ${bermasalah} masih ada temuan atau ragu-ragu.`),
      unduh("Unduh laporan bulanan (PDF)", "pdf", { jenis: "bulan", kunci: b.bulan }),
      unduh("Unduh CSV (Excel)", "csv_temuan", { jenis: "bulan", kunci: b.bulan })];
  },

  async "Cetak KUHPV"() {
    const orders = (await panggil("daftar_order", { urut: info.urutan[2] })).map((o) => o.order);
    const judul = el("h2", {}, "Cetak KUHPV");
    if (!orders.length) return [judul, pesan("Belum ada order. Periksa dulu lewat Evaluasi Baru.")];
    if (!orders.includes(pilihan.order)) pilihan.order = orders[orders.length - 1];
    const d = await panggil("data_kuhpv", { order: pilihan.order });
    const simpanan = bacaPetugas();
    const masukan = {};
    const isi = (kunci, teks, tipe, nilai) => {
      masukan[kunci] = el("input", { type: tipe, id: `k_${kunci}`, value: nilai || "" });
      return [el("label", { for: `k_${kunci}` }, teks), masukan[kunci]];
    };
    const bentuk = el("form", { onsubmit: (e) => e.preventDefault() },
      isi("tgl_order", "Tanggal order (dari kartu order)", "text", d.kepala.tgl_order),
      isi("pemilik", "Nama instansi", "text", d.kepala.pemilik),
      isi("alamat", "Alamat", "text", d.kepala.alamat),
      el("h3", {}, "Diperiksa oleh"),
      isi("tgl_periksa", "Tanggal pemeriksaan", "date", simpanan.tgl_periksa),
      isi("nama", "Nama pemeriksa", "text", simpanan.nama),
      isi("nip", "NIP pemeriksa", "text", simpanan.nip),
      el("h3", {}, "Mengetahui, Ketua Tim Bimbingan Mutu"),
      isi("tgl_ketua", "Tanggal", "date", simpanan.tgl_ketua),
      isi("ketua", "Nama", "text", simpanan.ketua),
      isi("nip_ketua", "NIP", "text", simpanan.nip_ketua));
    const kosong7f = el("input", { type: "checkbox", id: "k_7f", checked: simpanan.kosong_7f });
    const ragu = d.halaman.reduce((n, h) => n + h.ragu, 0);
    const cetak = tombol("Unduh PDF KUHPV", async () => {
      const nilai = Object.fromEntries(Object.entries(masukan).map(([k, e]) => [k, e.value.trim()]));
      const belum = Object.entries(masukan).filter(([k]) => !nilai[k]);
      if (belum.length) { belum[0][1].focus(); throw new Error("Semua isian wajib diisi."); }
      if (nilai.tgl_ketua < nilai.tgl_periksa &&
        !await konfirmasi("Tanggal Ketua Tim lebih awal daripada tanggal pemeriksaan. Tetap cetak?")) return;
      const { tgl_order, pemilik, alamat, ...petugas } = nilai;
      petugas.kosong_7f = kosong7f.checked;
      try { localStorage.setItem("kuhpv", JSON.stringify(petugas)); } catch { /* tidak disimpan */ }
      simpanBerkas(await sedangDiproses(`Menyusun form KUHPV, ${d.halaman.length} halaman`, () => panggil("cetak_kuhpv",
        { order: pilihan.order, kepala: { tgl_order, pemilik, alamat }, isian: petugas })));
    }, { class: "tombol utama" });
    return [judul,
      el("label", {}, "Nomor order"),
      el("select", { onchange: (e) => { pilihan.order = e.target.value; buka(halamanKini); } },
        orders.map((o) => el("option", { selected: o === pilihan.order }, o))),
      d.belum.length ? pesan(`Belum diperiksa, jadi tidak ikut dicetak: ${d.belum.join(", ")}`) : null,
      bentuk,
      el("label", { class: "pilih" }, kosong7f, " Kosongkan poin 7f (MPE & CMC), diisi manual"),
      el("p", { class: "redup" }, "Poin 7f belum diperiksa otomatis oleh aplikasi."),
      el("h3", {}, `Isi form: ${d.halaman.length} halaman`),
      ragu ? pesan(`${ragu} temuan ⚠️ ikut dicetak sebagai TIDAK. Bila ternyata benar, sembunyikan dulu di Daftar Order.`) : null,
      tabel(["Halaman", "Sub order", "Dicentang TIDAK"], d.halaman.map((h, i) =>
        [String(i + 1), h.sub, h.tidak.join(", ") || "tidak ada (semua YA)"])),
      cetak];
  },

  async "Daftar Alat"() {
    const alat = await panggil("baca_alat");
    const huruf = (n) => n.replace(/\b\w/g, (h) => h.toUpperCase());
    return [el("h2", {}, "Daftar Alat"),
      tabel(["No", "Nama alat", "Kelas", "Masa berlaku", "Database Pemeriksaan"], alat.map((a, i) => [String(i + 1), huruf(a.nama),
        a.kelas || "Semua", a.tahun ? `${a.tahun} tahun` : "Tanpa masa berlaku",
        a.versi === "-" ? "Ada (tanpa nomor versi)" : a.versi ? `ver ${a.versi}` : "Belum ada"]))];
  },

  async "Poin Pemeriksaan"() {
    return [el("h2", {}, "Poin Pemeriksaan"), tabel(["No", "Poin"], info.poin.map((p, i) => [String(i + 1), p]))];
  },

  async "Penyimpanan"() {
    info = await panggil("info");
    const berkasCadangan = el("input", { type: "file", id: "cadangan", accept: ".json,application/json" });
    const ganti = el("input", { type: "checkbox" });
    const lama = el("select", {}, [["Lebih dari 1 tahun", 365], ["Lebih dari 90 hari", 90], ["Lebih dari 30 hari", 30], ["Semua", 0]]
      .map(([t, v]) => el("option", { value: v }, t)));
    return [el("h2", {}, "Penyimpanan"),
      el("p", {}, `Tersimpan ${info.evaluasi} evaluasi (${info.ukuran_mb} MB) di browser perangkat ini. Dokumen asli tidak disimpan.`),
      el("p", { class: "redup" }, "Menghapus data situs di browser ikut menghapus riwayat. Cadangkan secara berkala."),
      el("h3", {}, "Cadangkan data"),
      el("p", { class: "redup" }, "Satu file berisi riwayat, temuan yang disembunyikan/dihapus, dan catatan yang diubah. " +
        "Simpan di flashdisk atau drive kantor, jangan diunggah ke GitHub."),
      el("div", {}, unduh("Cadangkan data", "cadangkan", {})),
      el("h3", {}, "Pulihkan data"),
      el("label", { for: "cadangan" }, "File cadangan (.json)"), areaTaruh(berkasCadangan),
      el("label", { class: "pilih" }, ganti, " Ganti seluruh data sekarang (bila tidak dicentang, data digabung)"),
      el("div", {}, tombol("Pulihkan data", async () => {
        const file = berkasCadangan.files[0];
        if (!file) throw new Error("Pilih dulu file cadangannya.");
        if (!await konfirmasi(ganti.checked
          ? `Ganti SELURUH data di browser ini dengan isi ${file.name}?\n\nData yang tidak ada di cadangan akan hilang.`
          : `Gabungkan isi ${file.name} dengan data di browser ini?\n\nUntuk temuan yang sama, ubahan di cadangan yang dipakai.`)) return;
        const jalur = "/tmp/unggah/cadangan.json";
        const n = await sedangDiproses("Memulihkan data cadangan", () =>
          panggil("pulihkan", { jalur, ganti: ganti.checked }, [[jalur, file]]));
        hasilKode = null;
        await buka(halamanKini, true);
        selesai(`Data dipulihkan: ${n} evaluasi dari cadangan.`);
      })),
      el("h3", {}, "Kembalikan ke pemeriksaan awal"),
      el("p", { class: "redup" }, `${info.ubahan} temuan diubah manual di semua order. Riwayat tidak ikut terhapus.`),
      el("div", {}, tombolAwal("↺ Kembalikan semua order ke awal", null, info.ubahan)),
      el("h3", {}, "Hapus riwayat"),
      lama,
      el("div", {}, tombol("Hapus", async () => {
        if (!await konfirmasi(`Hapus riwayat: ${lama.selectedOptions[0].text}? Tidak bisa dikembalikan.`)) return;
        const n = await dengan("Menghapus", () => panggil("hapus_lama", { hari: Number(lama.value) }));
        hasilKode = null;
        await buka(halamanKini, true);
        selesai(`${n} evaluasi dihapus.`);
      }))];
  },

  async "Panduan"() {
    return [el("h2", {}, "Panduan"), el("ol", {},
      el("li", {}, "Buka Evaluasi Baru, isi nomor order, pilih (di PC bisa juga ditarik ke kotaknya) kartu order, cerapan, konsep sertifikat, dan (bila ada) surat keterangan."),
      el("li", {}, "Klik Proses. Hasil otomatis masuk Riwayat Evaluasi."),
      el("li", {}, "Ikon panah kiri/kanan kembali ke simpanan sebelumnya atau setelahnya (sampai 50 langkah per order)."),
      el("li", {}, "Kembalikan awal membatalkan semua ubahan manual order itu. Cadangkan dan Pulihkan data ada di menu Penyimpanan."),
      el("li", {}, "Catatan temuan bisa diganti lewat tombol Ubah; hasilnya dipakai di semua menu, laporan PDF, CSV, dan KUHPV."),
      el("li", {}, "Di Riwayat, buka satu order untuk melihat kesimpulan dan temuannya; tombol Detail menampilkan tabel tiap sub order."),
      el("li", {}, "Di Riwayat, Gabung order sama menyatukan pemeriksaan bernomor order sama; per sub order dipakai yang terbaru."),
      el("li", {}, "Temuan yang ternyata benar: centang lalu Sembunyikan (jadi abu-abu) atau Hapus (pindah ke Temuan yang dihapus, bisa dikembalikan atau dihapus permanen). Berlaku di semua menu."),
      el("li", {}, "Nama file harus memuat nomor sub order, contoh 26.001-01.01.pdf.")),
      el("p", {}, "Cetak KUHPV: satu halaman per sub order yang sudah diperiksa. Temuan yang disembunyikan atau dihapus tidak ikut."),
      el("p", {}, "✅ sesuai, ❌ tidak cocok pada sertifikat (merah), ✖\uFE0E oranye tidak cocok pada kartu order / cerapan / surat keterangan, ⚠️ ragu-ragu (periksa manual), ➖ tidak berlaku, ☑️ sudah dicek manual. Dalam hitungan ❌, merah dan oranye dijumlahkan. Nomor pesanan A = diuji di laboratorium BSML, B = di luar BSML, C = alat milik BSML diuji di BSML."),
      el("p", { class: "redup" }, "Paraf hanya diperiksa ada atau tidaknya. PDF hasil scan tidak bisa diperiksa. Dokumen diproses di perangkat ini dan tidak dikirim ke server.")];
  },
};

let halamanKini = "Evaluasi Baru";
async function buka(nama, tetapTerbuka = false) {
  // kotak yang sedang terbuka tetap terbuka setelah temuan disembunyikan
  const terbuka = tetapTerbuka ? [...document.querySelectorAll("details[data-kunci][open]")].map((d) => d.dataset.kunci) : [];
  const gulir = scrollY;
  halamanKini = nama;
  [...$("#menu").children].forEach((b) => b.classList.toggle("aktif", b.textContent === nama));
  if (!siap && nama !== "Evaluasi Baru" && nama !== "Panduan") return $("#isi").replaceChildren(pesan("Tunggu sampai aplikasi siap."));
  await jalankan(async () => {
    const isi = await HALAMAN[nama]();
    if (halamanKini !== nama) return;
    $("#isi").replaceChildren(...isi.flat(3).filter(Boolean));
    document.querySelectorAll("details[data-kunci]").forEach((d) => { if (terbuka.includes(d.dataset.kunci)) d.open = true; });
    if (tetapTerbuka) scrollTo(0, gulir);
  });
}

$("#menu").append(...Object.keys(HALAMAN).map((n) => el("button", { type: "button", onclick: () => { scrollTo({ top: 0, behavior: "instant" }); buka(n); } }, n)));
buka("Evaluasi Baru");
bukaMemuat();

// menutup kotak dari judul yang menempel di atas: kembali ke posisi kotak itu
document.addEventListener("toggle", (e) => {
  const atas = parseFloat(getComputedStyle(e.target).scrollMarginTop) || 0;
  if (!e.target.open && e.target.getBoundingClientRect().top < atas) e.target.scrollIntoView();
}, true);
