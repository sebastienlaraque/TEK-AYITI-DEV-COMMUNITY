# Fonctions partagees par les scripts PostgreSQL. Ne jamais afficher de mot de passe.
$ErrorActionPreference = 'Stop'

$Script:RepoRoot = Split-Path -Parent $PSScriptRoot
$Script:BackendDir = Join-Path $RepoRoot 'backend'
$Script:EnvFile = Join-Path $BackendDir '.env'
$Script:VenvPython = Join-Path $BackendDir '.venv\Scripts\python.exe'

function Get-PgBin {
    param([string]$Exe = 'psql.exe')
    $cmd = Get-Command $Exe -ErrorAction SilentlyContinue
    if ($cmd) { return $cmd.Source }
    $roots = Get-ChildItem 'C:\Program Files\PostgreSQL' -Directory -ErrorAction SilentlyContinue |
        Sort-Object { [int]($_.Name -replace '\D', '') } -Descending
    foreach ($r in $roots) {
        $candidate = Join-Path $r.FullName "bin\$Exe"
        if (Test-Path $candidate) { return $candidate }
    }
    throw "$Exe introuvable. Installez PostgreSQL ou ajoutez son dossier bin au PATH."
}

function Read-DotEnv {
    param([string]$Path = $Script:EnvFile)
    $values = @{}
    if (-not (Test-Path $Path)) { return $values }
    foreach ($line in Get-Content $Path -Encoding UTF8) {
        if ($line -match '^\s*#' -or $line -notmatch '=') { continue }
        $k, $v = $line -split '=', 2
        $values[$k.Trim()] = $v.Trim().Trim('"').Trim("'")
    }
    return $values
}

function ConvertTo-PlainText {
    param([Security.SecureString]$Secure)
    $ptr = [Runtime.InteropServices.Marshal]::SecureStringToBSTR($Secure)
    try { return [Runtime.InteropServices.Marshal]::PtrToStringBSTR($ptr) }
    finally { [Runtime.InteropServices.Marshal]::ZeroFreeBSTR($ptr) }
}

function Invoke-Psql {
    # Execute du SQL passe sur l'entree standard (jamais en argument : invisible dans la liste des processus).
    param(
        [Parameter(Mandatory)][string]$Sql,
        [Parameter(Mandatory)][string]$User,
        [Parameter(Mandatory)][string]$Password,
        [string]$Database = 'postgres',
        [string]$DbHost = 'localhost',
        [int]$Port = 5432
    )
    $psql = Get-PgBin 'psql.exe'
    $previous = $env:PGPASSWORD
    $previousPref = $ErrorActionPreference
    $env:PGPASSWORD = $Password
    # PowerShell 5.1 transforme chaque ligne stderr (NOTICE/WARNING) en erreur : seul le code de sortie compte.
    $ErrorActionPreference = 'Continue'
    try {
        $out = $Sql | & $psql -h $DbHost -p $Port -U $User -d $Database -v ON_ERROR_STOP=1 -X -q -t -A 2>&1
        $code = $LASTEXITCODE
        $text = ($out | ForEach-Object { "$_" }) -join "`n"
        if ($code -ne 0) { throw "psql a echoue (code $code) : $text" }
        $rows = @($out | Where-Object { $_ -isnot [System.Management.Automation.ErrorRecord] } | ForEach-Object { "$_" })
        return ($rows -join "`n").Trim()
    }
    finally {
        $env:PGPASSWORD = $previous
        $ErrorActionPreference = $previousPref
    }
}

function ConvertTo-SqlLiteral {
    param([string]$Value)
    return "'" + ($Value -replace "'", "''") + "'"
}

function Assert-Identifier {
    param([string]$Name)
    if ($Name -notmatch '^[a-z_][a-z0-9_]{0,62}$') { throw "Identifiant PostgreSQL invalide : $Name" }
}
