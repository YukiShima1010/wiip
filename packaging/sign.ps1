# Sign files with a code-signing certificate from Cert:\CurrentUser\My (Authenticode, SHA-256, RFC 3161 timestamp).
#
#   .\packaging\sign.ps1 -Thumbprint <thumbprint> -Files dist\wiip\wiip.exe, dist\wiip\wiip-cli.exe
#
# Uses signtool.exe from the Windows SDK when available, otherwise Set-AuthenticodeSignature.
# The private key never leaves the certificate store; nothing secret is written to the repository.
# ASCII only on purpose (Windows PowerShell 5.1 reads BOM-less files as ANSI).
param(
    [Parameter(Mandatory)][string]$Thumbprint,
    [Parameter(Mandatory)][string[]]$Files,
    [string]$TimestampUrl = 'http://timestamp.digicert.com'
)
$ErrorActionPreference = 'Stop'
$cert = Get-ChildItem Cert:\CurrentUser\My | Where-Object { $_.Thumbprint -eq $Thumbprint.ToUpper() -and $_.HasPrivateKey }
if (-not $cert) { throw "No certificate with a private key and thumbprint $Thumbprint in Cert:\CurrentUser\My" }
if (-not ($cert.EnhancedKeyUsageList.ObjectId -contains '1.3.6.1.5.5.7.3.3')) { throw 'The certificate is not for code signing' }

$signtool = Get-ChildItem "${env:ProgramFiles(x86)}\Windows Kits\10\bin\*\x64\signtool.exe" -ErrorAction SilentlyContinue |
    Sort-Object FullName -Descending | Select-Object -First 1

foreach ($f in $Files) {
    if ($signtool) {
        & $signtool.FullName sign /sha1 $cert.Thumbprint /fd SHA256 /tr $TimestampUrl /td SHA256 /d 'wiip' /du 'https://github.com/YukiShima1010/wiip' $f
        if ($LASTEXITCODE -ne 0) { throw "signtool failed: $f" }
    } else {
        $r = Set-AuthenticodeSignature -FilePath $f -Certificate $cert -HashAlgorithm SHA256 -TimestampServer $TimestampUrl
        if ($r.Status -notin 'Valid', 'UnknownError') { throw "signing failed: $f ($($r.Status): $($r.StatusMessage))" }
    }
    $s = Get-AuthenticodeSignature $f
    Write-Host ("signed: {0}  signer={1}  status={2}" -f $f, $s.SignerCertificate.Subject, $s.Status)
}
