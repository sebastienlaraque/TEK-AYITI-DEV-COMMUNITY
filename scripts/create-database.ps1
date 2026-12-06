<#
.SYNOPSIS
  Cree (si absents) le role applicatif et la base de TEK-AYITI DevCommunity. Idempotent.
.DESCRIPTION
  A lancer une fois avec un compte administrateur PostgreSQL (par defaut : postgres).
  - Le mot de passe administrateur est demande de facon masquee, jamais stocke.
  - Le role applicatif est NOSUPERUSER NOCREATEROLE. Avec -AllowTestDatabase (defaut en dev),
    il recoit CREATEDB : pytest-django en a besoin pour creer la base de test temporaire.
  - Ne supprime et ne reinitialise jamais rien.
  Les valeurs DB_NAME, DB_USER, DB_PASSWORD sont lues dans backend\.env.
.EXAMPLE
  .\scripts\create-database.ps1
  .\scripts\create-database.ps1 -AdminUser postgres -AllowTestDatabase:$false
#>
param(
    [string]$AdminUser = 'postgres',
    [bool]$AllowTestDatabase = $true
)
. "$PSScriptRoot\_common.ps1"

$envValues = Read-DotEnv
foreach ($k in 'DB_NAME', 'DB_USER', 'DB_PASSWORD') {
    if (-not $envValues[$k]) { throw "Variable $k absente de backend\.env (copiez backend\.env.example)." }
}
$dbName = $envValues['DB_NAME']; $appUser = $envValues['DB_USER']
$dbHost = if ($envValues['DB_HOST']) { $envValues['DB_HOST'] } else { 'localhost' }
$port = if ($envValues['DB_PORT']) { [int]$envValues['DB_PORT'] } else { 5432 }
Assert-Identifier $dbName; Assert-Identifier $appUser
if ($appUser -eq 'postgres') { throw "Le compte applicatif ne doit pas etre 'postgres'." }

# Mode non interactif : PGADMIN_PASSWORD (variable du processus uniquement, jamais ecrite sur disque).
if ($env:PGADMIN_PASSWORD) {
    $adminPassword = $env:PGADMIN_PASSWORD
} else {
    $adminPassword = ConvertTo-PlainText (Read-Host "Mot de passe de l'administrateur PostgreSQL '$AdminUser'" -AsSecureString)
}
$admin = @{ User = $AdminUser; Password = $adminPassword; DbHost = $dbHost; Port = $port }

# 1. Role applicatif
$roleExists = Invoke-Psql @admin -Sql "select 1 from pg_roles where rolname = $(ConvertTo-SqlLiteral $appUser);"
if ($roleExists -eq '1') {
    Write-Host "[=] Role $appUser deja present (mot de passe inchange)."
} else {
    Invoke-Psql @admin -Sql "create role $appUser login nosuperuser nocreaterole noinherit password $(ConvertTo-SqlLiteral $envValues['DB_PASSWORD']);" | Out-Null
    Write-Host "[+] Role $appUser cree."
}
$isSuper = Invoke-Psql @admin -Sql "select rolsuper from pg_roles where rolname = $(ConvertTo-SqlLiteral $appUser);"
if ($isSuper -eq 't') { throw "$appUser est SUPERUSER : refuse. Retirez ce droit (ALTER ROLE $appUser NOSUPERUSER)." }

if ($AllowTestDatabase) {
    Invoke-Psql @admin -Sql "alter role $appUser createdb;" | Out-Null
    Write-Host "[~] $appUser peut creer des bases (necessaire a la base de test pytest)."
}

# 2. Base
$dbExists = Invoke-Psql @admin -Sql "select 1 from pg_database where datname = $(ConvertTo-SqlLiteral $dbName);"
if ($dbExists -eq '1') {
    Write-Host "[=] Base $dbName deja presente : aucune modification de ses donnees."
} else {
    Invoke-Psql @admin -Sql "create database $dbName owner $appUser encoding 'UTF8' template template0;" | Out-Null
    Write-Host "[+] Base $dbName creee (proprietaire : $appUser)."
}

# 3. Droits : seul le compte applicatif (et les administrateurs) se connecte a la base
Invoke-Psql @admin -Sql "revoke connect on database $dbName from public; grant connect, temporary on database $dbName to $appUser;" | Out-Null
Invoke-Psql @admin -Database $dbName -Sql "grant usage, create on schema public to $appUser;" | Out-Null
Write-Host "[~] Droits de connexion limites a $appUser."

$adminPassword = $null
Write-Host 'Termine. Verifiez avec : .\scripts\check-postgres.ps1'
