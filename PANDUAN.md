# Panduan singkat

File ini cuma catatan untukmu. Yang tampil di profil GitHub hanya `README.md`, jadi file ini boleh dihapus kapan saja.

## 1. Push ke GitHub

1. Buat repo baru di GitHub dengan nama **persis sama dengan username-mu** (misal `rafi-muhammad/rafi-muhammad`), set **Public**, dan **jangan** centang "Add a README".
2. Dari dalam folder ini, jalankan:

```bash
git init
git add .
git commit -m "feat: profile readme"
git branch -M main
git remote add origin https://github.com/rafi-muhammad/rafi-muhammad.git
git push -u origin main
```

3. Buka `github.com/rafi-muhammad`. Kartunya langsung tampil.

## 2. Ganti isinya

| Mau ganti apa | Edit di mana |
|---|---|
| Nama, sapaan, bio, lokasi, website | `config.json` |
| Teks yang diketik bergantian (role) | `roles` di `config.json` |
| Daftar tech yang bergulir | `tech_row_1` dan `tech_row_2` di `config.json` |
| Foto wajah | `assets/photo.png` (ilustrasimu, latar doodle sudah dihapus). Kalau ganti, timpa file ini |
| Warna | `light` dan `dark` di `config.json` (`primary` = biru, `secondary` = kuning) |
| Tombol Let's Connect (teks & link) | `connect` di `config.json`, lalu samakan link-nya di `README.md` |
| Proyek (judul, deskripsi, tag, link) | `projects` di `config.json`, lalu samakan link-nya di `README.md` |
| Foto proyek | Taruh gambar di `assets/projects/img/`, lalu daftarkan di `images` proyeknya. Dua gambar atau lebih akan tampil sebagai slideshow |

Setelah kamu push perubahan `config.json` atau foto, **GitHub Action** (`.github/workflows/update-banner.yml`) akan membuat ulang `banner-light.svg` dan `banner-dark.svg` secara otomatis dalam sekitar 1 menit. Kamu tidak perlu menjalankan apa pun di komputermu.

> Kalau Action gagal push: buka **Settings → Actions → General → Workflow permissions**, pilih **Read and write permissions**, lalu jalankan ulang dari tab **Actions**.

Kalau mau generate di komputer sendiri:

```bash
pip install -r scripts/requirements.txt
python scripts/generate_banner.py
python scripts/generate_sections.py
```

## 3. Tips foto agar ASCII-nya bagus

- Pakai foto wajah dari depan atau sedikit menyamping, dengan **latar polos terang** (putih atau abu muda). Latar yang sangat terang otomatis dibuang.
- Hasil paling mirip contoh didapat dari foto yang sudah **dihapus latarnya** (PNG transparan, misal lewat remove.bg) atau dari **ilustrasi/kartun** dirimu.
- Atur di `config.json`:
  - `ascii_color`: `true` = ASCII berwarna sesuai foto (default), `false` = satu warna.
  - `ascii_tile_opacity`: kepekatan blok warna di belakang huruf (0 = tanpa blok, 0.5 = lebih pekat).
  - `ascii_columns`: makin besar, makin detail tapi hurufnya makin kecil (60–100).
  - `ascii_contrast`: naikkan kalau wajah terlihat pucat, turunkan kalau terlalu hitam.
  - `ascii_background_cutoff`: turunkan (misal 210) kalau latar belakang masih ikut tergambar.
- Punya ASCII art sendiri? Simpan sebagai `assets/ascii-custom.txt` lalu isi `"ascii_text_file": "assets/ascii-custom.txt"`.

## Struktur

```
├── README.md                  ← tampil di profil
├── config.json                ← data & pengaturan banner
├── assets/
│   ├── banner-light.svg       ← hasil generate (mode terang)
│   ├── banner-dark.svg        ← hasil generate (mode gelap)
│   ├── photo.png              ← ilustrasi wajah (latar transparan)
│   ├── ascii.txt              ← hasil konversi ASCII terakhir
│   ├── connect/               ← tombol terminal Let's Connect (hasil generate)
│   ├── projects/              ← kartu proyek (hasil generate)
│   │   └── img/               ← screenshot/mockup proyek
│   └── fonts/                 ← Inter, JetBrains Mono (lisensi OFL)
├── scripts/
│   ├── generate_banner.py
│   ├── generate_sections.py   ← membuat tombol connect & kartu proyek
│   └── requirements.txt
└── .github/workflows/update-banner.yml
```

Font di-embed (hanya huruf yang dipakai) langsung ke dalam SVG, sehingga tampilannya di GitHub sama persis dengan desainnya.

## Animasi

Semua animasi ada di dalam SVG (CSS + SMIL), jadi tetap jalan saat ditampilkan GitHub sebagai gambar:
- potret ASCII muncul baris demi baris, lalu ada garis scan yang menyapu berulang
- nama muncul pelan, garis kuning di bawah nama belakang tergambar sendiri
- teks role diketik dan dihapus bergantian, dengan kursor berkedip
- dua baris tech stack bergulir berlawanan arah
- titik hijau berdenyut dan bintang kecil berkelip

Pengunjung yang mengaktifkan *reduce motion* di perangkatnya akan melihat versi diam.

## Kenapa link ada di dua tempat?

GitHub hanya mengizinkan satu link per gambar. Karena itu setiap tombol dan kartu proyek adalah gambar terpisah, dan link-nya ditulis di `README.md` (tag `<a href>`). `config.json` hanya mengatur tampilan gambarnya. Kalau mengganti link, ubah di keduanya.

WhatsApp memakai link `wa.me/...`. Nomornya tidak tertulis di tombol, tapi tetap terlihat saat link diarahkan kursor. Kalau punya WhatsApp Business, ganti dengan link pesan `wa.me/message/XXXX` supaya nomornya tersembunyi.
