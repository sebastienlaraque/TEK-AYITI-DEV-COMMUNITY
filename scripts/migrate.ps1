<#
.SYNOPSIS
  Applique les migrations Django puis liste les tables creees.
#>
param([switch]$Check)
. "$PSScriptRoot\_common.ps1"
if (-not (Test-Path $Script:VenvPython)) { throw 'Environnement virtuel absent : voir README (backend\.venv).' }

Push-Location $Script:BackendDir
try {
    if ($Check) {
        & $Script:VenvPython manage.py makemigrations --check --dry-run
        if ($LASTEXITCODE -ne 0) { throw 'Des migrations manquent (makemigrations).' }
    }
    & $Script:VenvPython manage.py migrate --noinput
    if ($LASTEXITCODE -ne 0) { throw 'migrate a echoue.' }
    & $Script:VenvPython manage.py dbcheck
} finally { Pop-Location }
