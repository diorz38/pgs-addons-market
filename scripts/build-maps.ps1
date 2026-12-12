# Builds one .pgsaddon per region folder under bahan/maps/ and generates registry.json.
param(
    [string]$BaseUrl = "https://diorz38.github.io/pgs-addons-market/addons",
    [string]$Note = "Data geojson berasal dari data publik di web https://geoservices.big.go.id dengan tingkat akurasi yang disesuaikan menjadi 20 persen",
    [string]$Version = "1.0.0",
    [string]$MinPgsVersion = "0.10.0"
)

$ErrorActionPreference = "Stop"
Add-Type -AssemblyName System.IO.Compression
Add-Type -AssemblyName System.IO.Compression.FileSystem

$repoRoot = Split-Path -Parent $PSScriptRoot
$mapsRoot = Join-Path $repoRoot "bahan\maps"
$outDir = Join-Path $repoRoot "addons"
$registryPath = Join-Path $repoRoot "registry.json"

if (-not (Test-Path $mapsRoot)) {
    throw "Source folder not found: $mapsRoot"
}

New-Item -ItemType Directory -Force -Path $outDir | Out-Null

$regionDirs = Get-ChildItem -Directory $mapsRoot | Sort-Object Name
$entries = @()

foreach ($dir in $regionDirs) {
    $files = Get-ChildItem -File -Filter "*.geojson" $dir.FullName | Sort-Object Name
    if ($files.Count -eq 0) { continue }

    $regionName = $dir.Name.Trim()
    $slug = ($regionName.ToLower() -replace '[^a-z0-9]+', '-').Trim('-')
    $addonId = "peta-$slug"
    $isKota = $regionName.StartsWith("Kota ")
    $fullLabel = if ($isKota) { "Peta Wilayah $regionName" } else { "Peta Wilayah Kabupaten $regionName" }
    $desc = "$($files.Count) peta GeoJSON desa per kecamatan di $regionName untuk peta Cover dan Chart/Region."
    $outFile = Join-Path $outDir "$addonId.pgsaddon"

    if (Test-Path $outFile) { Remove-Item $outFile -Force }

    $manifestObj = [ordered]@{
        schema_version  = 1
        id              = $addonId
        name            = $fullLabel
        version         = $Version
        min_pgs_version = $MinPgsVersion
        description     = $desc
        note            = $Note
        maps_dir        = "maps"
    }
    $manifestJson = $manifestObj | ConvertTo-Json -Depth 4

    $fs = [System.IO.File]::Open($outFile, [System.IO.FileMode]::Create)
    $zip = New-Object System.IO.Compression.ZipArchive($fs, [System.IO.Compression.ZipArchiveMode]::Create)
    try {
        $mEntry = $zip.CreateEntry("addon.json")
        $sw = New-Object System.IO.StreamWriter($mEntry.Open(), [System.Text.UTF8Encoding]::new($false))
        $sw.Write($manifestJson)
        $sw.Dispose()

        foreach ($f in $files) {
            $entryName = "maps/" + $f.Name
            [System.IO.Compression.ZipFileExtensions]::CreateEntryFromFile($zip, $f.FullName, $entryName) | Out-Null
        }
    } finally {
        $zip.Dispose()
        $fs.Dispose()
    }

    $item = Get-Item $outFile
    $hash = (Get-FileHash $outFile -Algorithm SHA256).Hash.ToLowerInvariant()

    $entries += [ordered]@{
        id              = $addonId
        name            = $fullLabel
        version         = $Version
        min_pgs_version = $MinPgsVersion
        author          = "BIG / PGS Add-ons"
        description     = $desc
        note            = $Note
        provides        = @("Maps")
        access          = "free"
        download_url    = "$BaseUrl/$addonId.pgsaddon"
        sha256          = $hash
        size_bytes      = $item.Length
    }
    Write-Output ("Built {0}.pgsaddon ({1} maps, {2:N0} bytes)" -f $addonId, $files.Count, $item.Length)
}

$registry = [ordered]@{
    schema_version = 1
    updated_at     = (Get-Date).ToUniversalTime().ToString("yyyy-MM-dd")
    addons         = $entries
}
$registryJson = $registry | ConvertTo-Json -Depth 6
[System.IO.File]::WriteAllText($registryPath, $registryJson, [System.Text.UTF8Encoding]::new($false))

$totalBytes = ($entries | ForEach-Object { $_.size_bytes } | Measure-Object -Sum).Sum
Write-Output ("--- DONE: {0} addons, {1:N2} MB total -> {2}" -f $entries.Count, ($totalBytes / 1MB), $registryPath)
