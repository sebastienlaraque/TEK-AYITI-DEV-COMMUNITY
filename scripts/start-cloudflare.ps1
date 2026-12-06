<#
.SYNOPSIS
  Met le site en ligne via un tunnel Cloudflare rapide (https://xxxx.trycloudflare.com, nouvelle adresse a chaque lancement).
.DESCRIPTION
  - API Django en mode public (DEBUG=false, cookies Secure) servie par waitress sur 127.0.0.1:8001
  - Frontend compile, servi par 'vite preview' sur 127.0.0.1:5173 (proxy /api -> 8001)
  - Tunnel cloudflared vers 127.0.0.1:5173 (l'adresse publique s'affiche dans sa fenetre)
  Tout ecoute uniquement en local : seul le tunnel est expose. Fermez les trois fenetres pour arreter.
  Le port 8000 est laisse a l'ancien projet tek-ayiti.
#>
. "$PSScriptRoot\_common.ps1"
$frontend = Join-Path $Script:RepoRoot 'frontend'

Push-Location $frontend
try {
    npm run build
    if ($LASTEXITCODE -ne 0) { throw 'Echec du build du frontend.' }
} finally { Pop-Location }

$api = "`$env:DJANGO_SETTINGS_MODULE='config.settings.public'; Set-Location '$Script:BackendDir'; " +
       "& '$Script:VenvPython' -m waitress --listen=127.0.0.1:8001 --trusted-proxy=127.0.0.1 " +
       "--trusted-proxy-headers=x-forwarded-proto config.wsgi:application"
Start-Process powershell -ArgumentList '-NoExit', '-Command', $api
Start-Process powershell -ArgumentList '-NoExit', '-Command', "Set-Location '$frontend'; npx vite preview"

$cloudflared = (Get-Command cloudflared -ErrorAction SilentlyContinue).Source
if (-not $cloudflared) { $cloudflared = 'C:\Program Files (x86)\cloudflared\cloudflared.exe' }
Start-Process powershell -ArgumentList '-NoExit', '-Command', "& '$cloudflared' tunnel --no-autoupdate --url http://127.0.0.1:5173"
Write-Host "L'adresse publique https://....trycloudflare.com s'affiche dans la fenetre cloudflared."
