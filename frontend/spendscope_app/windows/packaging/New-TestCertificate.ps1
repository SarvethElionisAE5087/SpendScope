<#
.SYNOPSIS
  Creates a self-signed code-signing certificate for test-installing the SpendScope MSIX package.

.DESCRIPTION
  Run it yourself (it asks for a password). It writes, outside the repository:
    %USERPROFILE%\.spendscope-keys\spendscope-msix-test.pfx  (private key: keep it, never commit it)
    %USERPROFILE%\.spendscope-keys\spendscope-msix-test.cer  (public part: the one to trust)
  The subject must match "publisher" in msix_config (pubspec.yaml).

  To install the package, trust the .cer file on this PC (for example import it into
  "Local Machine > Trusted People" with certlm.msc, as an administrator). Remove it again when
  you no longer test MSIX builds. Store builds are signed by the Microsoft Store instead.
#>
param(
  [string]$Folder = (Join-Path $env:USERPROFILE '.spendscope-keys')
)

$subject = 'CN=SpendScope Test, O=Mugesh M, C=IN'
New-Item -ItemType Directory -Force $Folder | Out-Null

$cert = New-SelfSignedCertificate -Type Custom -Subject $subject `
  -KeyUsage DigitalSignature -FriendlyName 'SpendScope MSIX test signing' `
  -CertStoreLocation 'Cert:\CurrentUser\My' -NotAfter (Get-Date).AddYears(2) `
  -TextExtension @('2.5.29.37={text}1.3.6.1.5.5.7.3.3', '2.5.29.19={text}')

$password = Read-Host -AsSecureString 'Choose a password for the .pfx file'
$pfx = Join-Path $Folder 'spendscope-msix-test.pfx'
$cer = Join-Path $Folder 'spendscope-msix-test.cer'
Export-PfxCertificate -Cert $cert -FilePath $pfx -Password $password | Out-Null
Export-Certificate -Cert $cert -FilePath $cer | Out-Null
Write-Host "Created $pfx and $cer (thumbprint $($cert.Thumbprint))."
