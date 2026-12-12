# PGS Add-ons Market

Katalog publik paket **`.pgsaddon`** untuk **PubGen Studio (PGS)**.

- **GitHub Pages (katalog web):** `https://diorz38.github.io/pgs-addons-market/`
- **Registry JSON (dipakai aplikasi):** `https://diorz38.github.io/pgs-addons-market/registry.json`

## Isi Saat Ini
- **27 paket peta GeoJSON** Kabupaten/Kota di Jawa Barat (`addons/peta-*.pgsaddon`, total ~7.14 MB).
- Sumber batas wilayah: [Geoservices BIG](https://geoservices.big.go.id/portal/home/item.html?id=d1457b6bcf79413e90981e1e564665e9).

## Cara Regenerasi Paket & `registry.json`
Letakkan folder region GeoJSON di `bahan/maps/<Nama Region>/*.geojson` (folder `/bahan` di-gitignore), lalu jalankan:

```powershell
powershell -ExecutionPolicy Bypass -File scripts/build-maps.ps1
```

Script akan membangun ulang seluruh `addons/*.pgsaddon` dan memperbarui `registry.json` lengkap dengan `sha256` dan `size_bytes`.

## Mengaktifkan GitHub Pages
Di repository GitHub `diorz38/pgs-addons-market`:
1. Buka **Settings → Pages**.
2. Pilih **Source:** *Deploy from a branch*.
3. Pilih **Branch:** `main` / `/ (root)` → **Save**.
