# Rencana Aplikasi Add-ons Maker (`pgs-addon` / `pgs-addon-maker`)

Tanggal: 2026-12-12  
Repo terkait: `diorz38/pgs-addons-market` (publik) & `diorz38/pubgen` (`pgs-dev`)  
Status: **Rancangan / Draft**

---

## 1. Tujuan

Mempermudah Anda maupun kontributor komunitas (termasuk pengguna non-teknis di BPS/instansi) dalam membuat, memvalidasi, dan mengemas paket **`.pgsaddon`** yang **100% sesuai aturan PubGen Studio (PGS)** — tanpa perlu menyusun JSON, struktur ZIP, penamaan file, atau menghitung `SHA-256` secara manual.

---

## 2. Prinsip Desain: Reuse Aturan `pubgen-core` (Zero Drift)

Seluruh validasi add-on sudah tersedia di `pubgen-core` pada repo utama:

- `crates/pubgen-core/src/addons.rs`:
  - `AddonManifest` (termasuk field wajib `note`)
  - `validate_addon_id` (karakter `[a-z0-9_-]`, blokir ID bawaan `bps_brs`, `bps_dda`, `corporate_annual`, `academic_monograph`)
  - `validate_relative_path` (anti Zip Slip / path traversal)
  - `parse_ai_providers_json` (tolak kredensial/secret)
  - `parse_themes_json`, `parse_ai_cover_presets_json`
- `crates/pubgen-core/src/addons_market.rs`:
  - `file_sha256_hex`, `verify_sha256`
  - `parse_registry_json`

Dengan memakai ulang modul tersebut, aturan validasi di **Add-ons Maker** selalu sinkron dengan `pgs.exe`.

---

## 3. Aturan Validasi per Kategori

| Kategori | Folder / File | Aturan Utama |
|---|---|---|
| **Maps** | `maps/*.geojson` | File GeoJSON valid; direkomendasikan memiliki `nmdesa` / `nmkec`; suffix `_desa.geojson` otomatis tampil di picker Chart/Region & Cover |
| **Covers** | `templates/covers/*.designcraft` (+ opsional `thumbs/`) | Template slot `#slot:*` valid; ekstensi `.designcraft` |
| **Page Templates** | `templates/{dividers,data_tables,front_matter}/*.designcraft` | Path relatif aman di dalam `templates_dir` |
| **Themes** | `themes.json` | Array atau `{"themes": [...]}` dengan `name`, `primary`, `accent`, `dark` |
| **Glossary** | `glossary.json` / `glossary.csv` | Format glosarium valid |
| **Profile** | `profile.json` (+ opsional `extensions.json`) | Skema `PubgenProfile` & 4 blok ekstensi deklaratif (`header_footer`, `page_numbering`, `paragraph_layout`, `slots`) |
| **AI Presets** | `ai_providers.json` / `ai_cover_presets.json` | **Wajib bebas** field rahasia (`api_key`, `apikey`, `token`, `secret`, `password`, `authorization`) |

**Aturan umum semua paket:**
- `addon.json` wajib berada di **root** ZIP.
- `schema_version = 1`, `id`, `name`, `version`, dan **`note`** wajib terisi.
- Batas aman: maks. 256 entry, 32 MiB/file, 128 MiB total.

---

## 4. Roadmap Implementasi (2 Tahap)

### Tahap 1 — CLI Ringan `pgs-addon` *(Prioritas Utama)*

Satu binary Rust kecil dengan 3 subcommand:

1. **`pgs-addon new <id> --kind maps|covers|themes|glossary|profile|ai`**
   - Membuat kerangka folder + template `addon.json` (lengkap dengan placeholder `note`).
2. **`pgs-addon check <folder|file.pgsaddon>`**
   - Menjalankan seluruh validasi `pubgen-core` + validasi kategori dan menampilkan error yang jelas & mudah diikuti.
3. **`pgs-addon pack <folder> [--out addons/]`**
   - Menjalankan `check` terlebih dahulu.
   - Mengemas ke `<id>.pgsaddon` dengan path entry forward-slash (`/`).
   - Mencetak snippet JSON siap tempel untuk `registry.json` (lengkap dengan `sha256` dan `size_bytes`).

*Bonus:* binary `pgs-addon` yang sama dapat langsung dipakai di **GitHub Action validator PR** pada `diorz38/pgs-addons-market` untuk mengecek setiap kontribusi komunitas secara otomatis.

### Tahap 2 — GUI Wizard Terpisah `pgs-addon-maker` *(Lanjutan)*

Membungkus logika Tahap 1 ke dalam aplikasi kecil terpisah (desktop `egui` ringan atau form web statis):

1. Pilih kategori add-on (*Maps / Covers / Themes / Glossary / Profile / AI Presets*).
2. Isi form metadata (`id`, `name`, `version`, `min_pgs_version`, `author`, dan `note` wajib).
3. Drag-and-drop file aset.
4. Validasi real-time + tombol **Build `.pgsaddon`** & **Copy `registry.json` Entry**.

---

## 5. Integrasi ke Alur Kontribusi Komunitas

1. Tambahkan `CONTRIBUTING.md` di `pgs-addons-market` yang menjelaskan cara membuat paket memakai `pgs-addon`.
2. Tambahkan workflow GitHub Actions pada PR di `pgs-addons-market` untuk memvalidasi:
   - hasil `pgs-addon check` pada setiap `.pgsaddon` baru/diubah,
   - kesesuaian `sha256` dan `size_bytes` antara file fisik dan `registry.json`.
