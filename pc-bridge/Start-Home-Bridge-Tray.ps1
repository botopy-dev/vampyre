param(
  [string]$TailscaleExe = 'C:\Program Files\Tailscale\tailscale.exe'
)
$ErrorActionPreference = 'Stop'
Set-Location $PSScriptRoot
Add-Type -AssemblyName System.Windows.Forms
Add-Type -AssemblyName System.Drawing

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

$pythonExe = Join-Path $PSScriptRoot '.venv\Scripts\python.exe'
$serverScript = Join-Path $PSScriptRoot 'server.py'
$monitorScript = Join-Path $PSScriptRoot 'live_monitor.py'
$script:bridge = $null
$script:monitor = $null

function Start-Bridge {
  $script:bridge = Start-Process -FilePath $pythonExe -ArgumentList $serverScript -WorkingDirectory $PSScriptRoot -WindowStyle Hidden -PassThru
  $script:monitor = Start-Process -FilePath $pythonExe -ArgumentList $monitorScript -WorkingDirectory $PSScriptRoot -WindowStyle Hidden -PassThru
}

function Stop-Bridge {
  if ($script:bridge -and -not $script:bridge.HasExited) { Stop-Process -Id $script:bridge.Id -Force -ErrorAction SilentlyContinue }
  if ($script:monitor -and -not $script:monitor.HasExited) { Stop-Process -Id $script:monitor.Id -Force -ErrorAction SilentlyContinue }
}

Start-Bridge
& $TailscaleExe cert $dnsName | Out-Null
& $TailscaleExe funnel --bg --https=443 localhost:8765 | Out-Null
Remove-Item Env:GARLIC_WEB_PASSWORD -ErrorAction SilentlyContinue
Remove-Item Env:TAVILY_API_KEY -ErrorAction SilentlyContinue

# --- Tray icon ---
$logoPath = Join-Path $PSScriptRoot 'static\brand.png'
$icon = $null
if (Test-Path -LiteralPath $logoPath) {
  try {
    $srcBmp = [System.Drawing.Bitmap]::new($logoPath)
    $square = [System.Drawing.Bitmap]::new(32, 32)
    $g = [System.Drawing.Graphics]::FromImage($square)
    $g.InterpolationMode = [System.Drawing.Drawing2D.InterpolationMode]::HighQualityBicubic
    $g.DrawImage($srcBmp, 0, 0, 32, 32)
    $g.Dispose()
    $icon = [System.Drawing.Icon]::FromHandle($square.GetHicon())
  } catch { $icon = [System.Drawing.SystemIcons]::Application }
} else {
  $icon = [System.Drawing.SystemIcons]::Application
}

$notifyIcon = New-Object System.Windows.Forms.NotifyIcon
$notifyIcon.Icon = $icon
$notifyIcon.Text = "Vampyre PC bridge - https://$dnsName/"
$notifyIcon.Visible = $true

$menu = New-Object System.Windows.Forms.ContextMenuStrip
[void]$menu.Items.Add("Open workspace")
[void]$menu.Items.Add("Restart server")
[void]$menu.Items.Add("-")
[void]$menu.Items.Add("Close server")
$notifyIcon.ContextMenuStrip = $menu

$menu.Items[0].Add_Click({ Start-Process "https://$dnsName/" })

$menu.Items[1].Add_Click({
  $notifyIcon.ShowBalloonTip(2000, "Vampyre", "Restarting server...", [System.Windows.Forms.ToolTipIcon]::Info)
  Stop-Bridge
  Start-Sleep -Seconds 1
  Start-Bridge
  $notifyIcon.ShowBalloonTip(2000, "Vampyre", "Server restarted.", [System.Windows.Forms.ToolTipIcon]::Info)
})

$menu.Items[3].Add_Click({
  try { & $TailscaleExe funnel --https=443 off } catch {}
  Stop-Bridge
  $notifyIcon.Visible = $false
  $notifyIcon.Dispose()
  [System.Windows.Forms.Application]::Exit()
})

$notifyIcon.Add_DoubleClick({ Start-Process "https://$dnsName/" })

[System.Windows.Forms.Application]::Run()

try { & $TailscaleExe funnel --https=443 off } catch {}
Stop-Bridge
