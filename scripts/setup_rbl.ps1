param([switch]$Demo)
$ErrorActionPreference = 'Stop'
Set-Location (Join-Path $PSScriptRoot '..')
function Check { if ($LASTEXITCODE -ne 0) { throw "Perintah Docker gagal, kode $LASTEXITCODE" } }
if (!(Test-Path .env)) {
  $secret=[Guid]::NewGuid().ToString('N')
  $content=(Get-Content .env.example -Raw) -replace '(?m)^POSTGRES_PASSWORD=[^\r\n]*',"POSTGRES_PASSWORD=$secret"
  [IO.File]::WriteAllText((Join-Path (Get-Location) '.env'),$content)
}
$dbName=(((Get-Content .env | Where-Object {$_ -match '^ODOO_DB_NAME='}) -replace '^ODOO_DB_NAME=','') | Select-Object -First 1)
if (!$dbName) { $dbName='odoo_app' }
docker compose config -q; Check
docker compose up -d --wait db; Check
docker compose stop web; Check
$addon = if (Test-Path 'custom_addons/rbl_monitor/__manifest__.py') { 'rbl_monitor' } else { 'rbl_capacity' }
docker compose run --rm -T web odoo -d $dbName -i $addon --without-demo=all --stop-after-init; Check
if ($Demo) {
  if (!$env:RBL_DEMO_PASSWORD) { $env:RBL_DEMO_PASSWORD='DemoRBL-17-lokal' }
  Get-Content scripts/seed_rbl.py -Raw | docker compose run --rm -T -e RBL_DEMO_PASSWORD web odoo shell -d $dbName --no-http; Check
}
docker compose up -d web; Check
Write-Host 'Buka http://localhost:8069/web/login (sesuaikan port bila diubah).'
