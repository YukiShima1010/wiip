# Run once in the public repository (YukiShima1010/wiip):
# copies packaging/public-exclude.txt into .git/info/exclude.
# Usage (repository root):  .\packaging\setup-public-git.ps1
# This file is ASCII only on purpose (Windows PowerShell 5.1 reads BOM-less files as ANSI).
$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
$src = Join-Path $PSScriptRoot 'public-exclude.txt'
$dst = Join-Path $root '.git\info\exclude'
if (-not (Test-Path (Join-Path $root '.git'))) { throw 'No .git here. Run this at the repository root.' }
$remote = git -C $root remote get-url origin 2>$null
if ($remote -notmatch 'YukiShima1010/wiip(\.git)?$') {
    throw "origin is not the public repository: $remote"
}
New-Item -ItemType Directory -Force (Split-Path $dst) | Out-Null
Copy-Item $src $dst -Force
Write-Host "Wrote public-only excludes to $dst"
