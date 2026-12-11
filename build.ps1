$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $MyInvocation.MyCommand.Path
Set-Location $Root

Write-Host "==> Cleaning previous build outputs..." -ForegroundColor Cyan
Remove-Item -Path (Join-Path $Root "build") -Recurse -Force -ErrorAction SilentlyContinue
Remove-Item -Path (Join-Path $Root "dist") -Recurse -Force -ErrorAction SilentlyContinue
New-Item -ItemType Directory -Path (Join-Path $Root "dist") -Force | Out-Null

Write-Host "==> Building standalone CPSMacro.exe with PyInstaller..." -ForegroundColor Cyan
python -m PyInstaller `
    --noconfirm `
    --clean `
    --windowed `
    --onefile `
    --name "CPSMacro" `
    --icon (Join-Path $Root "icon.ico") `
    --add-data "$(Join-Path $Root 'icon.ico');." `
    --version-file (Join-Path $Root "version_info.txt") `
    --distpath (Join-Path $Root "dist") `
    --workpath (Join-Path $Root "build\work") `
    --specpath (Join-Path $Root "build") `
    (Join-Path $Root "cps_macro.pyw")

if ($LASTEXITCODE -ne 0) {
    throw "PyInstaller build failed with exit code $LASTEXITCODE"
}

Write-Host "==> Generating SHA256SUMS.txt..." -ForegroundColor Cyan
$ExePath = Join-Path $Root "dist\CPSMacro.exe"
$Hash = (Get-FileHash -Path $ExePath -Algorithm SHA256).Hash.ToLowerInvariant()
"$Hash  CPSMacro.exe" | Set-Content -Path (Join-Path $Root "dist\SHA256SUMS.txt") -Encoding ascii

Write-Host "`nBuild completed successfully:" -ForegroundColor Green
Get-ChildItem (Join-Path $Root "dist") | Format-Table Name, Length -AutoSize
