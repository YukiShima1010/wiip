# Build wiip for Windows (PyInstaller, one folder) and package it as a zip.
#
#   .\packaging\build.ps1                      # build + sign (if a certificate is configured) + zip
#   .\packaging\build.ps1 -NoSign              # build + zip, no signature (CI)
#   .\packaging\build.ps1 -CertThumbprint <sha1 thumbprint of a cert in Cert:\CurrentUser\My>
#
# Output: dist\wiip\ (wiip.exe, wiip-cli.exe, _internal\) and dist\wiip-<version>-windows-x64.zip (+ .sha256)
# ASCII only on purpose (Windows PowerShell 5.1 reads BOM-less files as ANSI).
param(
    [switch]$NoSign,
    [string]$CertThumbprint = $env:WIIP_SIGN_THUMBPRINT,
    [string]$Python = ""
)
$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
Set-Location $root

if (-not $Python) {
    $venv = Join-Path $root '.venv\Scripts\python.exe'
    $Python = if (Test-Path $venv) { $venv } else { 'python' }
}

$version = & $Python -c "import sys; sys.path.insert(0, 'packaging'); from version_info import VERSION; print(VERSION)"
if ($LASTEXITCODE -ne 0) { throw 'could not read the version' }
Write-Host "== wiip $version"

# 1. Clean previous output
foreach ($d in 'build\wiip', 'dist\wiip') { if (Test-Path $d) { Remove-Item -Recurse -Force $d } }

# 2. PyInstaller
$ErrorActionPreference = 'Continue'   # PyInstaller logs to stderr
& $Python -m PyInstaller --noconfirm --clean --log-level WARN --distpath dist --workpath build packaging\wiip.spec
$ErrorActionPreference = 'Stop'
if ($LASTEXITCODE -ne 0) { throw 'PyInstaller failed' }

# 3. Smoke test: the console exe must print the version
$out = & dist\wiip\wiip-cli.exe --version
if ($LASTEXITCODE -ne 0 -or "$out" -notmatch [regex]::Escape($version)) { throw "smoke test failed: $out" }
Write-Host "smoke test: $out"

# 4. Sign
if (-not $NoSign) {
    if ($CertThumbprint) {
        & (Join-Path $PSScriptRoot 'sign.ps1') -Thumbprint $CertThumbprint -Files @('dist\wiip\wiip.exe', 'dist\wiip\wiip-cli.exe')
    } else {
        Write-Warning 'No certificate configured (-CertThumbprint or WIIP_SIGN_THUMBPRINT). The build is unsigned.'
    }
}

# 5. Zip + SHA-256
Copy-Item README.md, CHANGELOG.md -Destination dist\wiip -Force
# The README links to the getting-started guide, so ship it too (same relative path).
New-Item -ItemType Directory -Force dist\wiip\docs\setup | Out-Null
Copy-Item docs\setup\GETTING_STARTED.md, docs\setup\GETTING_STARTED.ja.md -Destination dist\wiip\docs\setup -Force
$zip = "dist\wiip-$version-windows-x64.zip"
if (Test-Path $zip) { Remove-Item -Force $zip }
Add-Type -AssemblyName System.IO.Compression.FileSystem
for ($i = 1; ; $i++) {   # antivirus may still hold the fresh exe for a moment
    try { [IO.Compression.ZipFile]::CreateFromDirectory((Resolve-Path 'dist\wiip'), (Join-Path $root $zip), 'Optimal', $true); break }
    catch { if ($i -ge 10) { throw }; if (Test-Path $zip) { Remove-Item -Force $zip }; Start-Sleep -Seconds 2 }
}
$hash = (Get-FileHash $zip -Algorithm SHA256).Hash.ToLower()
"$hash  $(Split-Path -Leaf $zip)" | Set-Content -Encoding ascii "$zip.sha256"
Write-Host "== done: $zip"
Write-Host "   sha256: $hash"
