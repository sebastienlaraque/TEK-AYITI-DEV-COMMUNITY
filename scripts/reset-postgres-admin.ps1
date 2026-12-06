<#
.SYNOPSIS
  Recuperation : redefinit le mot de passe du compte 'postgres' oublie, puis cree la base du projet.
.DESCRIPTION
  A lancer UNE fois dans un PowerShell "Executer en tant qu'administrateur".
  1. Sauvegarde pg_hba.conf (copie horodatee a cote de l'original).
  2. Passe TEMPORAIREMENT les connexions locales (127.0.0.1 et ::1 uniquement) en 'trust'.
  3. Redemarre le service, definit le nouveau mot de passe de 'postgres' (saisie masquee).
  4. Restaure TOUJOURS le pg_hba.conf d'origine (bloc finally) et redemarre le service.
  5. Lance scripts\create-database.ps1 avec ce mot de passe (en memoire seulement).
  Aucun mot de passe n'est ecrit sur disque ni affiche.
#>
param([switch]$GeneratePassword)
$ErrorActionPreference = 'Stop'
. "$PSScriptRoot\_common.ps1"

$principal = [Security.Principal.WindowsPrincipal][Security.Principal.WindowsIdentity]::GetCurrent()
if (-not $principal.IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)) {
    throw "Lancez ce script dans un PowerShell ouvert avec 'Executer en tant qu'administrateur'."
}

$service = Get-Service -Name 'postgresql*' | Select-Object -First 1
if (-not $service) { throw 'Service PostgreSQL introuvable.' }
$imagePath = (Get-CimInstance Win32_Service -Filter "Name='$($service.Name)'").PathName
if ($imagePath -match '-D\s+"([^"]+)"') { $dataDir = $Matches[1] }
elseif ($imagePath -match '-D\s+(\S+)') { $dataDir = $Matches[1] }
else { throw "Dossier de donnees introuvable dans : $imagePath" }
$hba = Join-Path $dataDir 'pg_hba.conf'
if (-not (Test-Path $hba)) { throw "pg_hba.conf introuvable : $hba" }

if ($GeneratePassword) {
    $alphabet = 'ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz23456789-_.!'.ToCharArray()
    $bytes = New-Object byte[] 24
    [Security.Cryptography.RandomNumberGenerator]::Create().GetBytes($bytes)
    $p1 = -join ($bytes | ForEach-Object { $alphabet[$_ % $alphabet.Length] })
    $p2 = $p1
} else {
    $p1 = ConvertTo-PlainText (Read-Host "Nouveau mot de passe pour 'postgres' (12 caracteres min.)" -AsSecureString)
    $p2 = ConvertTo-PlainText (Read-Host 'Confirmez le mot de passe' -AsSecureString)
}
if ($p1 -ne $p2) { throw 'Les deux saisies different.' }
if ($p1.Length -lt 12) { throw 'Mot de passe trop court (12 caracteres minimum).' }

$backup = "$hba.backup-$(Get-Date -Format 'yyyyMMdd-HHmmss')"
Copy-Item $hba $backup
Write-Host "[~] Sauvegarde : $backup"
$original = Get-Content $hba -Raw

try {
    $pattern = '(?m)^(host\s+all\s+all\s+(?:127\.0\.0\.1/32|::1/128)\s+)scram-sha-256\s*$'
    $temporary = [regex]::Replace($original, $pattern, '${1}trust')
    if ($temporary -eq $original) { throw 'Lignes locales attendues absentes de pg_hba.conf : rien modifie.' }
    [IO.File]::WriteAllText($hba, $temporary, (New-Object Text.UTF8Encoding($false)))
    Restart-Service $service.Name
    Write-Host '[~] Mode temporaire actif (connexions locales sans mot de passe).'

    Invoke-Psql -User 'postgres' -Password 'unused' -Sql "alter role postgres with password $(ConvertTo-SqlLiteral $p1);" | Out-Null
    Write-Host "[+] Mot de passe de 'postgres' redefini."
}
finally {
    [IO.File]::WriteAllText($hba, $original, (New-Object Text.UTF8Encoding($false)))
    Restart-Service $service.Name
    Write-Host '[~] pg_hba.conf d''origine restaure (scram-sha-256), service redemarre.'
}

$env:PGADMIN_PASSWORD = $p1
try { & "$PSScriptRoot\create-database.ps1" }
finally {
    Remove-Item Env:PGADMIN_PASSWORD -ErrorAction SilentlyContinue
    if ($GeneratePassword) {
        Write-Host ''
        Write-Host '=================================================================' -ForegroundColor Yellow
        Write-Host " Nouveau mot de passe du compte 'postgres' (affiche une seule fois) :" -ForegroundColor Yellow
        Write-Host "   $p1" -ForegroundColor Green
        Write-Host ' Notez-le dans un gestionnaire de mots de passe. Il n''est enregistre nulle part.' -ForegroundColor Yellow
        Write-Host '=================================================================' -ForegroundColor Yellow
        [void](Read-Host 'Appuyez sur Entree une fois le mot de passe note pour fermer cette fenetre')
        Clear-Host
    }
    $p1 = $null; $p2 = $null
}
