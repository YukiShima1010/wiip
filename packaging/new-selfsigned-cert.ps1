# Create a SELF-SIGNED code-signing certificate for local testing of the signing flow.
# Run this yourself (it writes to your personal certificate store). It does NOT remove SmartScreen warnings:
# only certificates from a trusted CA (e.g. SignPath for OSS) do that.
#
#   .\packaging\new-selfsigned-cert.ps1
#   -> prints the thumbprint. Then:  .\packaging\build.ps1 -CertThumbprint <thumbprint>
#
# ASCII only on purpose (Windows PowerShell 5.1 reads BOM-less files as ANSI).
param([string]$Subject = 'CN=YukiShima1010 (self-signed test)', [int]$Years = 3)
$ErrorActionPreference = 'Stop'
$cert = New-SelfSignedCertificate -Type CodeSigningCert -Subject $Subject -KeyAlgorithm RSA -KeyLength 3072 `
    -HashAlgorithm SHA256 -CertStoreLocation Cert:\CurrentUser\My -NotAfter (Get-Date).AddYears($Years) `
    -KeyExportPolicy NonExportable
Write-Host "Created: $($cert.Subject)"
Write-Host "Thumbprint: $($cert.Thumbprint)"
Write-Host 'The private key is non-exportable and stays in Cert:\CurrentUser\My.'
Write-Host 'Optional (makes the signature show as trusted on THIS PC only):'
Write-Host '  Export the public part and import it into "Trusted Root" and "Trusted Publishers" for the current user.'
