<#
.SYNOPSIS
  Verifie l'environnement PostgreSQL de TEK-AYITI DevCommunity (lecture seule).
.DESCRIPTION
  psql, version, service Windows, port, connexion du compte applicatif (backend\.env),
  existence de la base et nombre de tables. Ne modifie rien.
#>
. "$PSScriptRoot\_common.ps1"

$envValues = Read-DotEnv
$dbHost = if ($envValues['DB_HOST']) { $envValues['DB_HOST'] } else { 'localhost' }
$port = if ($envValues['DB_PORT']) { [int]$envValues['DB_PORT'] } else { 5432 }
$ok = $true

function Write-Check([string]$Label, [bool]$Pass, [string]$Detail = '') {
    $mark = if ($Pass) { '[OK]  ' } else { '[ECHEC]' }
    Write-Host ("{0} {1} {2}" -f $mark, $Label, $Detail)
    if (-not $Pass) { $Script:ok = $false }
}

try {
    $psql = Get-PgBin 'psql.exe'
    Write-Check 'psql disponible' $true "($psql)"
    Write-Check 'Version' $true ((& $psql --version) -join '')
} catch { Write-Check 'psql disponible' $false $_.Exception.Message; exit 1 }

$services = @(Get-Service -Name 'postgresql*' -ErrorAction SilentlyContinue)
$running = @($services | Where-Object Status -eq 'Running')
Write-Check 'Service Windows' ($running.Count -gt 0) (($services | ForEach-Object { "$($_.Name)=$($_.Status)" }) -join ', ')

$ready = & (Get-PgBin 'pg_isready.exe') -h $dbHost -p $port
Write-Check "Serveur sur ${dbHost}:$port" ($LASTEXITCODE -eq 0) "$ready"

if (-not (Test-Path $Script:EnvFile)) {
    Write-Check 'backend\.env' $false '(copiez backend\.env.example vers backend\.env)'
    exit 1
}
foreach ($k in 'DB_NAME', 'DB_USER', 'DB_PASSWORD') {
    Write-Check "Variable $k" ([bool]$envValues[$k])
}
if (-not $ok) { exit 1 }

try {
    $who = Invoke-Psql -Sql "select current_user || ' superuser=' || (select rolsuper from pg_roles where rolname = current_user);" `
        -User $envValues['DB_USER'] -Password $envValues['DB_PASSWORD'] -Database $envValues['DB_NAME'] -DbHost $dbHost -Port $port
    Write-Check "Connexion a $($envValues['DB_NAME'])" $true "($who)"
    if ($who -match 'superuser=t') { Write-Check 'Compte applicatif non SUPERUSER' $false '' }
    $tables = Invoke-Psql -Sql "select count(*) from information_schema.tables where table_schema = 'public';" `
        -User $envValues['DB_USER'] -Password $envValues['DB_PASSWORD'] -Database $envValues['DB_NAME'] -DbHost $dbHost -Port $port
    Write-Check 'Tables dans public' $true "$tables"
} catch {
    Write-Check "Connexion a $($envValues['DB_NAME'])" $false '(base absente ou identifiants refuses : lancez scripts\create-database.ps1)'
}

if ($ok) { Write-Host 'PostgreSQL pret.'; exit 0 } else { exit 1 }
