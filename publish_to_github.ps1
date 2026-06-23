# Publish to GitHub with privacy paths anonymized. Local files are restored after push.
param(
    [string]$Message = "Update"
)

$ErrorActionPreference = "Stop"
$Root = $PSScriptRoot
$Git = "C:\Program Files\Git\bin\git.exe"
$BackupDir = Join-Path $Root ".publish-backup"
$Sanitize = Join-Path $Root "scripts\sanitize_for_github.py"
$Python = $env:DEMETER_PYTHON
if (-not $Python -or -not (Test-Path $Python)) {
    $Python = "D:\anaconda3\python.exe"
}
if (-not (Test-Path $Python)) { $Python = "python" }

$Tracked = @(
    "README.md",
    "config.example.toml",
    "demeter_env.py",
    "server.py",
    "scripts/generate_enot10_fit_data.pl",
    "scripts/render_enot10_latex.py"
)

Push-Location $Root
try {
    if (Test-Path $BackupDir) { Remove-Item $BackupDir -Recurse -Force }
    New-Item -ItemType Directory -Path $BackupDir | Out-Null

    foreach ($rel in $Tracked) {
        $src = Join-Path $Root ($rel -replace "/", "\")
        if (Test-Path $src) {
            $dest = Join-Path $BackupDir ($rel -replace "/", "\")
            $parent = Split-Path $dest -Parent
            if (-not (Test-Path $parent)) { New-Item -ItemType Directory -Path $parent -Force | Out-Null }
            Copy-Item $src $dest -Force
        }
    }

    & $Python $Sanitize
    if ($LASTEXITCODE -ne 0) { throw "sanitize_for_github.py failed" }

    & $Git add README.md config.example.toml demeter_env.py server.py `
        scripts/generate_enot10_fit_data.pl scripts/render_enot10_latex.py `
        scripts/sanitize_for_github.py publish_to_github.ps1
    & $Git diff --cached --quiet
    if ($LASTEXITCODE -eq 0) {
        Write-Host "No publishable changes after sanitization."
    } else {
        & $Git commit -m $Message
        & $Git push origin main
        Write-Host "Pushed sanitized version to GitHub."
    }
}
finally {
    foreach ($rel in $Tracked) {
        $bak = Join-Path $BackupDir ($rel -replace "/", "\")
        $dst = Join-Path $Root ($rel -replace "/", "\")
        if (Test-Path $bak) {
            Copy-Item $bak $dst -Force
        }
    }
    Pop-Location
    Write-Host "Local files restored with your real paths."
}