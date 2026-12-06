<#
.SYNOPSIS
  Charge les donnees de demonstration (idempotent : ne cree que ce qui manque).
.DESCRIPTION
  Les mots de passe des comptes de demonstration viennent de DEMO_PASSWORD (backend\.env).
#>
. "$PSScriptRoot\_common.ps1"
if (-not (Test-Path $Script:VenvPython)) { throw 'Environnement virtuel absent : voir README (backend\.venv).' }
Push-Location $Script:BackendDir
try {
    & $Script:VenvPython manage.py seed_demo
    if ($LASTEXITCODE -ne 0) { throw 'seed_demo a echoue.' }
} finally { Pop-Location }
