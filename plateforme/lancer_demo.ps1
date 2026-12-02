# Lien public de démonstration (jury) : serveur de la plateforme + tunnel ngrok (lien https, rien à installer pour
# le visiteur). Les visiteurs du lien saisissent le code d'accès, puis consultent en lecture seule.
# Les données restent sur cette machine ; le lien fonctionne tant que cette fenêtre reste ouverte.
#
#   powershell -ExecutionPolicy Bypass -File plateforme\lancer_demo.ps1 -Code 'code-du-jury' -Domaine 'xxxx.ngrok-free.app'
#
# Prérequis, une seule fois (voir plateforme/README.md) : compte ngrok gratuit, ngrok.exe dans tools\ngrok\,
#   tools\ngrok\ngrok.exe config add-authtoken <jeton>
# Pourquoi ngrok : le réseau du labo bloque le port 7844 qu'utilise le tunnel Cloudflare ; ngrok passe par le 443.
param(
  [Parameter(Mandatory = $true)][string]$Code,
  [string]$Domaine = "",          # domaine fixe gratuit donné par ngrok (sinon : lien aléatoire à chaque lancement)
  [int]$Port = 8600
)
$ErrorActionPreference = "Stop"
$racine = Split-Path -Parent $PSScriptRoot

if ($Code.Length -lt 8) { throw "Choisissez un code d'au moins 8 caractères." }
$ng = (Get-Command ngrok -ErrorAction SilentlyContinue).Source
if (-not $ng) { $ng = Join-Path $racine "tools\ngrok\ngrok.exe" }
if (-not (Test-Path $ng)) { throw "ngrok introuvable : voir la marche à suivre dans plateforme\README.md" }

# 1. serveur de la plateforme, avec le code d'accès
$occupe = Get-NetTCPConnection -LocalPort $Port -State Listen -ErrorAction SilentlyContinue
if ($occupe) { throw "Le port $Port est déjà utilisé : arrêtez le serveur en cours, puis relancez ce script." }
$env:MOITRACK_CODE_ACCES = $Code
Write-Host ("Code d'acces pris en compte : [" + $Code + "]  (" + $Code.Length + " caracteres ; majuscules indifferentes)") -ForegroundColor Yellow
Write-Host "Astuce : mettez le code entre apostrophes ('...') : entre guillemets doubles, un `$ est remplace par PowerShell." -ForegroundColor Yellow
$serveur = Start-Process -FilePath (Join-Path $racine ".venv\Scripts\python.exe") -WorkingDirectory $racine -PassThru -WindowStyle Minimized `
  -ArgumentList "-m", "uvicorn", "plateforme.api.main:app", "--host", "127.0.0.1", "--port", "$Port"
Write-Host "Serveur en cours de demarrage (environ 40 s)..."
for ($i = 0; $i -lt 90; $i++) {
  try { Invoke-WebRequest -UseBasicParsing "http://127.0.0.1:$Port/api/session" -TimeoutSec 2 | Out-Null; break } catch { Start-Sleep 2 }
}

# 2. tunnel : la ligne « Forwarding https://... » donne le lien à remettre au jury avec le code
Write-Host ""
Write-Host "Lien public : voir la ligne 'Forwarding https://...' ci-dessous. A donner au jury avec le code." -ForegroundColor Cyan
Write-Host "Fermez cette fenetre (Ctrl+C) pour couper l'acces." -ForegroundColor Cyan
$args_ng = @("http", "$Port")
if ($Domaine) { $args_ng += "--url=https://$($Domaine -replace '^https?://','')" }
try { & $ng @args_ng }
finally { Stop-Process -Id $serveur.Id -ErrorAction SilentlyContinue }
