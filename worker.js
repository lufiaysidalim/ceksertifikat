// Menjalankan pemeriksaan Python di belakang layar, agar tampilan tetap bergerak.
import { loadPyodide } from "https://cdn.jsdelivr.net/pyodide/v314.0.3/full/pyodide.mjs";

const VERSI = new URL(import.meta.url).searchParams.get("v");
const PYPI = "https://files.pythonhosted.org/packages/";
const PAKET = [
  "db/8f/61959034484a4a7c527811f4721e75d02d653a35afb0b6054474d8185d4c/charset_normalizer-3.4.7-py3-none-any.whl",
  "20/8b/28c4eaec9d6b036a52cb44720408f26b1a143ca9bce76cc19e8f5de00ab4/pdfminer_six-20260107-py3-none-any.whl",
  "25/27/0b40cb094fe566445fef76ff5c458b63031baf17c246b40b116d472ce2ac/pdfplumber-0.11.11-py3-none-any.whl",
  "57/66/e040586fe6f9ae7f3a6986186653791fb865947f0b745290ee4ab026b834/reportlab-4.4.4-py3-none-any.whl",
];
const MODUL = ["__init__", "alat", "aturan", "cerapan", "cerapan_alat", "ejaan", "ekstrak", "kuhpv", "laporan", "paraf", "proses", "riwayat",
  "sorot", "surat", "tanggal_bebas", "util", "versi", "waktu", "web_api"];

// Pillow dan pypdfium2 hanya untuk gambar, yang tidak dipakai pemeriksaan: diganti tiruan agar ringan.
const SIAPKAN = `
import sys, types, os, importlib.abc, importlib.machinery
os.environ["PEMERIKSA_DATA"] = "/data"
sys.path.insert(0, "/app")

class Tiruan(types.ModuleType):
    def __getattr__(self, nama):
        if nama.startswith("__"):
            raise AttributeError(nama)
        return type(nama, (), {"__init__": lambda s, *a, **k: None, "__getattr__": lambda s, n: None,
                               "__class_getitem__": classmethod(lambda c, k: c)})

class Pencari(importlib.abc.MetaPathFinder, importlib.abc.Loader):
    nama = {"PIL", "pypdfium2"}
    def find_spec(self, penuh, jalur, target=None):
        if penuh.split(".")[0] in self.nama:
            return importlib.machinery.ModuleSpec(penuh, self, is_package=True)
    def create_module(self, spec):
        return Tiruan(spec.name)
    def exec_module(self, modul):
        pass

try:  # dipakai hanya untuk PDF yang terkunci sandi
    import cryptography
except ImportError:
    Pencari.nama.add("cryptography")
sys.meta_path.insert(0, Pencari())
from pemeriksa import web_api, riwayat
riwayat.TULIS_PDF = False  # PDF dibuat saat diunduh
`;

let py, api;

async function unduh(url) {
  const r = await fetch(url);
  if (!r.ok) throw new Error(`Gagal mengunduh ${url.split("/").pop()} (${r.status})`);
  return r.arrayBuffer();
}

const sinkron = (dariBrowser) => new Promise((ok, gagal) =>
  py.FS.syncfs(dariBrowser, (e) => (e ? gagal(e) : ok())));

async function siapkan() {
  const kabar = (pesan) => postMessage({ kabar: pesan });
  kabar("Menyiapkan mesin Python");
  py = await loadPyodide();
  try { await py.loadPackage("cryptography"); } catch (e) { console.warn(e); }
  kabar("Mengunduh pustaka pembaca PDF");
  for (const isi of await Promise.all(PAKET.map((p) => unduh(PYPI + p)))) py.unpackArchive(isi, "wheel");
  kabar("Memuat aturan pemeriksaan");
  py.FS.mkdirTree("/app/pemeriksa");
  await Promise.all(MODUL.map(async (m) => {
    const isi = m === "__init__" ? new ArrayBuffer(0) : await unduh(`./pemeriksa/${m}.py?v=${VERSI}`);
    py.FS.writeFile(`/app/pemeriksa/${m}.py`, new Uint8Array(isi));
  }));
  py.FS.writeFile("/app/pemeriksa/kop_kuhpv.jpg",  // kop surat form KUHPV
    new Uint8Array(await unduh(`./pemeriksa/kop_kuhpv.jpg?v=${VERSI}`)));
  // riwayat disimpan di penyimpanan browser (IndexedDB), tidak dikirim ke mana pun
  py.FS.mkdirTree("/data");
  py.FS.mount(py.FS.filesystems.IDBFS, {}, "/data");
  await sinkron(true);
  py.runPython(SIAPKAN);
  api = py.globals.get("web_api").panggil;
}

const siap = siapkan().then(() => postMessage({ siap: true }),
  (e) => { postMessage({ gagal: String(e.message || e) }); throw e; });

const UBAH = new Set(["maju", "gabung", "atur", "ubah_catatan", "kembalikan_awal", "geser", "pulihkan", "hapus_evaluasi", "hapus_lama"]);

onmessage = async ({ data: { id, op, argumen, berkas } }) => {
  try {
    await siap;
    for (const [jalur, file] of berkas || []) {
      py.FS.mkdirTree(jalur.slice(0, jalur.lastIndexOf("/")));
      py.FS.writeFile(jalur, new Uint8Array(await file.arrayBuffer()));
    }
    const balasan = JSON.parse(api(op, JSON.stringify(argumen || {})));
    if (!balasan.ok) throw new Error(balasan.pesan);
    let isi = balasan.isi;
    if (UBAH.has(op) && !(op === "maju" && !isi.selesai)) await sinkron(false);
    if (isi && isi.jalur) isi = { nama: isi.nama, data: py.FS.readFile(isi.jalur) };
    postMessage({ id, isi });
  } catch (e) {
    postMessage({ id, salah: String(e.message || e) });
  }
};
