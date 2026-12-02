# Lien public de démonstration (jury) : serveur de la plateforme + tunnel Cloudflare (lien https, rien à installer
# pour le visiteur). Les visiteurs du lien doivent saisir le code d'accès, puis consultent en lecture seule.
# Les données restent sur cette machine ; le lien fonctionne tant que cette fenêtre reste ouverte.
#
#   powershell -ExecutionPolicy Bypass -File plateforme\lancer_demo.ps1 -Code "un-code-a-donner-au-jury"
#
# Prérequis, une seule fois : installer cloudflared (outil officiel de Cloudflare) :
#   winget install --id Cloudflare.cloudflared
param(
  [Parameter(Mandatory = $true)][string]$Code,
  [int]$Port = 8600
)
$ErrorActionPreference = "Stop"
$racine = Split-Path -Parent $PSScriptRoot

if ($Code.Length -lt 8) { throw "Choisissez un code d'au moins 8 caractères." }
$cf = (Get-Command cloudflared -ErrorAction SilentlyContinue).Source
if (-not $cf) { $cf = Join-Path $racine "tools\cloudflared\cloudflared.exe" }
if (-not (Test-Path $cf)) { throw "cloudflared introuvable : lancez d'abord  winget install --id Cloudflare.cloudflared" }

# 1. serveur de la plateforme, avec le code d'accès (un serveur déjà lancé sans code doit être arrêté avant)
$occupe = Get-NetTCPConnection -LocalPort $Port -State Listen -ErrorAction SilentlyContinue
if ($occupe) { throw "Le port $Port est déjà utilisé : arrêtez le serveur en cours (il n'a pas de code d'accès), puis relancez ce script." }
$env:MOITRACK_CODE_ACCES = $Code
$serveur = Start-Process -FilePath (Join-Path $racine ".venv\Scripts\python.exe") -WorkingDirectory $racine -PassThru -WindowStyle Minimized `
  -ArgumentList "-m", "uvicorn", "plateforme.api.main:app", "--host", "127.0.0.1", "--port", "$Port"
Write-Host "Serveur en cours de démarrage (environ 40 s)..."
for ($i = 0; $i -lt 90; $i++) {
  try { Invoke-WebRequest -UseBasicParsing "http://127.0.0.1:$Port/api/session" -TimeoutSec 2 | Out-Null; break } catch { Start-Sleep 2 }
}

# 2. tunnel : affiche le lien https://xxxx.trycloudflare.com à donner au jury avec le code
Write-Host ""
Write-Host "Ouverture du lien public. Repérez la ligne https://....trycloudflare.com ci-dessous." -ForegroundColor Cyan
Write-Host "À donner au jury : ce lien + le code d'accès. Fermez cette fenêtre (Ctrl+C) pour couper l'accès." -ForegroundColor Cyan
try { & $cf tunnel --no-autoupdate --url "http://127.0.0.1:$Port" }
finally { Stop-Process -Id $serveur.Id -ErrorAction SilentlyContinue }
