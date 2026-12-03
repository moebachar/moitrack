# Relancer le site moitrack en une commande (depuis X:\moi_track) :
#
#   .\site.ps1            site pour l'équipe, sur cette machine : http://localhost:8600
#   .\site.ps1 -Public    + lien public pour le jury (ngrok, code d'accès, lecture seule)
#   .\site.ps1 -Public -Changer    changer le code ou le domaine mémorisés
#
# Arrête d'abord le serveur de la plateforme s'il tourne déjà. Ctrl+C dans cette fenêtre arrête tout.
# Le code et le domaine du lien public sont mémorisés dans plateforme\demo.local (hors de git).
param([switch]$Public, [switch]$Changer, [int]$Port = 8600)
$ErrorActionPreference = "Stop"
$racine = $PSScriptRoot
Set-Location $racine
$python = Join-Path $racine ".venv\Scripts\python.exe"

# 1. arrêter le serveur de la plateforme déjà lancé (seulement lui : uvicorn plateforme.api.main sur ce port)
$ecoute = Get-NetTCPConnection -LocalPort $Port -State Listen -ErrorAction SilentlyContinue
foreach ($c in $ecoute) {
  $p = Get-CimInstance Win32_Process -Filter "ProcessId=$($c.OwningProcess)"
  if ($p.CommandLine -like "*plateforme.api.main*") {
    Write-Host "Arret du serveur deja lance (processus $($p.ProcessId))..."
    Stop-Process -Id $p.ProcessId -Force
    Start-Sleep -Seconds 1
  } else {
    throw "Le port $Port est pris par un autre programme : $($p.CommandLine)"
  }
}
Get-CimInstance Win32_Process -Filter "Name='ngrok.exe'" | ForEach-Object { Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue }

# 2. interface construite ? (sinon : construction, environ 1 minute)
if (-not (Test-Path (Join-Path $racine "plateforme\web\dist\index.html"))) {
  Write-Host "Construction de l'interface..."
  Push-Location (Join-Path $racine "plateforme\web"); npm install --no-audit --no-fund; npm run build; Pop-Location
}

# 3. lien public : code et domaine mémorisés (demandés la première fois)
$conf = Join-Path $racine "plateforme\demo.local"
if ($Public) {
  if ($Changer -or -not (Test-Path $conf)) {
    $code = Read-Host "Code d'acces pour le jury (8 caracteres minimum)"
    $dom = Read-Host "Domaine ngrok (ex. xxxx.ngrok-free.dev)"
    @{ code = $code.Trim(); domaine = ($dom.Trim() -replace '^https?://', '').TrimEnd('/') } | ConvertTo-Json | Set-Content -Encoding utf8 $conf
  }
  $d = Get-Content $conf -Raw | ConvertFrom-Json
  if ($d.code.Length -lt 8) { throw "Code trop court : relancez avec  .\site.ps1 -Public -Changer" }
  $ng = Join-Path $racine "tools\ngrok\ngrok.exe"
  if (-not (Test-Path $ng)) { throw "ngrok introuvable dans tools\ngrok (voir plateforme\README.md)" }
  $env:MOITRACK_CODE_ACCES = $d.code
} else {
  Remove-Item Env:MOITRACK_CODE_ACCES -ErrorAction SilentlyContinue
}

# 4. serveur
$serveur = Start-Process -FilePath $python -WorkingDirectory $racine -PassThru -WindowStyle Minimized `
  -ArgumentList "-m", "uvicorn", "plateforme.api.main:app", "--host", "127.0.0.1", "--port", "$Port"
Write-Host "Demarrage du serveur (environ 40 s)..."
$pret = $false
for ($i = 0; $i -lt 90 -and -not $pret; $i++) {
  try { Invoke-WebRequest -UseBasicParsing "http://127.0.0.1:$Port/api/session" -TimeoutSec 2 | Out-Null; $pret = $true } catch { Start-Sleep 2 }
}
if (-not $pret) { Stop-Process -Id $serveur.Id -ErrorAction SilentlyContinue; throw "Le serveur n'a pas demarre (lancez-le a la main pour voir l'erreur)." }

Write-Host ""
Write-Host "Site pour l'equipe : http://localhost:$Port" -ForegroundColor Green
try {
  if ($Public) {
    Write-Host "Lien jury : https://$($d.domaine)   Code : $($d.code)" -ForegroundColor Green
    Write-Host "(premiere visite : cliquer « Visit Site » sur la page ngrok). Ctrl+C pour tout arreter." -ForegroundColor Cyan
    & $ng http "$Port" "--url=https://$($d.domaine)"
  } else {
    Write-Host "Ctrl+C pour arreter le serveur." -ForegroundColor Cyan
    Wait-Process -Id $serveur.Id
  }
} finally {
  Stop-Process -Id $serveur.Id -ErrorAction SilentlyContinue
}
