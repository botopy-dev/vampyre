param(
  [string]$TailscaleExe = 'C:\Program Files\Tailscale\tailscale.exe'
)
$ErrorActionPreference = 'Stop'
Set-Location $PSScriptRoot
if (-not (Test-Path -LiteralPath $TailscaleExe)) { throw "Tailscale not found at: $TailscaleExe" }
if (-not (Test-Path .venv\Scripts\python.exe)) { python -m venv .venv }
& .venv\Scripts\python.exe -m pip install -r requirements.txt
if ($LASTEXITCODE -ne 0) { throw 'Dependency installation failed.' }

$passwordStore = Join-Path $PSScriptRoot '.web-password.enc'
if (-not $env:GARLIC_WEB_PASSWORD) {
  if (Test-Path -LiteralPath $passwordStore) {
    # DPAPI-encrypted, readable only by this Windows user on this PC (used for unattended auto-start).
    $secure = Get-Content -LiteralPath $passwordStore | ConvertTo-SecureString
  } else {
    $secure = Read-Host 'Set the web client password (at least 14 characters)' -AsSecureString
    $secure | ConvertFrom-SecureString | Set-Content -LiteralPath $passwordStore
  }
  $pointer = [Runtime.InteropServices.Marshal]::SecureStringToBSTR($secure)
  try { $password = [Runtime.InteropServices.Marshal]::PtrToStringBSTR($pointer) }
  finally { [Runtime.InteropServices.Marshal]::ZeroFreeBSTR($pointer) }
  if ($password.Length -lt 14) { throw 'Choose a password with at least 14 characters.' }
  $env:GARLIC_WEB_PASSWORD = $password
  $password = $null
}

$tavilyStore = Join-Path $PSScriptRoot '.tavily-key.enc'
if (-not $env:TAVILY_API_KEY -and (Test-Path -LiteralPath $tavilyStore)) {
  # DPAPI-encrypted, readable only by this Windows user on this PC (same pattern as the web password).
  $secureTavily = Get-Content -LiteralPath $tavilyStore | ConvertTo-SecureString
  $pointerTavily = [Runtime.InteropServices.Marshal]::SecureStringToBSTR($secureTavily)
  try { $env:TAVILY_API_KEY = [Runtime.InteropServices.Marshal]::PtrToStringBSTR($pointerTavily) }
  finally { [Runtime.InteropServices.Marshal]::ZeroFreeBSTR($pointerTavily) }
}

$dnsName = (& $TailscaleExe status --json | ConvertFrom-Json).Self.DNSName.TrimEnd('.')
if (-not $dnsName) { throw 'Could not read this device''s Tailscale DNS name. Is Tailscale signed in?' }

$env:GARLIC_PS4_HOST = '10.0.0.95'
$env:GARLIC_COOKIE_SECURE = '1'
$env:GARLIC_PUBLIC_ORIGIN = "https://$dnsName"
$bridge = Start-Process -FilePath (Join-Path $PSScriptRoot '.venv\Scripts\python.exe') -ArgumentList (Join-Path $PSScriptRoot 'server.py') -WorkingDirectory $PSScriptRoot -WindowStyle Hidden -PassThru
$monitor = Start-Process -FilePath (Join-Path $PSScriptRoot '.venv\Scripts\python.exe') -ArgumentList (Join-Path $PSScriptRoot 'live_monitor.py') -WorkingDirectory $PSScriptRoot -WindowStyle Hidden -PassThru
Remove-Item Env:GARLIC_WEB_PASSWORD -ErrorAction SilentlyContinue
Remove-Item Env:TAVILY_API_KEY -ErrorAction SilentlyContinue

& $TailscaleExe cert $dnsName | Out-Null
& $TailscaleExe funnel --bg --https=443 localhost:8765 | Out-Null
Write-Host "Web bridge started and published at https://$dnsName/. Close this window to stop it."
try {
  while (-not $bridge.HasExited) { Start-Sleep -Seconds 5 }
}
finally {
  & $TailscaleExe funnel --https=443 off
  if (-not $bridge.HasExited) { Stop-Process -Id $bridge.Id }
  if (-not $monitor.HasExited) { Stop-Process -Id $monitor.Id }
}
