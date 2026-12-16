#requires -Version 7.0
param([string]$Version, [switch]$VerifyOnly)
$ErrorActionPreference = 'Stop'
Set-Location -LiteralPath (Split-Path $PSScriptRoot -Parent)
$env:PYTHONUTF8 = "1"
$py = Join-Path $PWD '.venv\Scripts\python.exe'
$project = & $py -c 'import tomllib; print(tomllib.load(open("pyproject.toml", "rb"))["project"]["version"])'
if ($LASTEXITCODE -or $project -notmatch '^\d+\.\d+\.\d+$') { throw 'Invalid project version' }
if (!$Version) { $Version = "v$project" }
if ($Version -cnotmatch ('^v' + [regex]::Escape($project) + '(-rc\.\d+)?$')) {
    throw "Use v$project or v$project-rc.N"
}
$name = "ds-KM-pet_win64_$Version.zip"
$target = Join-Path $PWD "dist\$name"
if (!$VerifyOnly -and (Test-Path -LiteralPath $target)) { throw 'Choose a new version' }
$run = "$Version-" + (Get-Date -Format 'yyyyMMdd-HHmmss-ffffff')
$report = Join-Path $PWD "reports\runs\$run"
& $py -m tools.verify --report $report
if ($LASTEXITCODE) { throw 'Preflight failed' }
$base = Join-Path $PWD "build\$run"
$app = Join-Path $base "ds-KM-pet"
$zip = Join-Path $base $name
$env:PYINSTALLER_CONFIG_DIR = "$base\installer"
& $py -m PyInstaller --onedir --windowed --name ds-KM-pet --distpath $base --specpath "$base\spec" --workpath "$base\work" --paths . packaging\entry.py
if ($LASTEXITCODE) { throw 'Build failed' }
$packs = (Get-Content -Raw -Encoding utf8 packaging/skins.json | ConvertFrom-Json -AsHashtable).Keys
New-Item -ItemType Directory -Path "$app\assets","$app\licenses" | Out-Null
foreach ($id in $packs) {
    Copy-Item -LiteralPath "assets\$id" -Destination "$app\assets" -Recurse
}
Copy-Item -LiteralPath '皮肤包说明_v1.md','使用说明_v2.md' -Destination $app
@('@echo off','start "" "%~dp0ds-KM-pet.exe" --demo') | Set-Content -Encoding ascii -LiteralPath "$app\演示.cmd"
$pythonRoot = & $py -c 'import sys; print(sys.base_prefix)'
if (Test-Path -LiteralPath "$pythonRoot\LICENSE_PYTHON.txt") {
    Copy-Item -LiteralPath "$pythonRoot\LICENSE_PYTHON.txt" -Destination "$app\licenses"
} elseif (Test-Path -LiteralPath "$pythonRoot\LICENSE.txt") {
    Copy-Item -LiteralPath "$pythonRoot\LICENSE.txt" -Destination "$app\licenses\LICENSE_PYTHON.txt"
}
Copy-Item -Path '.venv\Lib\site-packages\pillow-*.dist-info\licenses\LICENSE' -Destination "$app\licenses\Pillow.txt"
Copy-Item -Path '.venv\Lib\site-packages\pyinstaller-*.dist-info\licenses\COPYING.txt' -Destination "$app\licenses\PyInstaller.txt"
foreach ($lib in 'pyside6_essentials','shiboken6') {
    Get-Content ".venv\Lib\site-packages\$lib-*.dist-info\METADATA" | Select-String '^(Name|Version|License-Expression|Project-URL):' | ForEach-Object Line | Set-Content "$app\licenses\$lib.txt"
}
[IO.Compression.ZipFile]::CreateFromDirectory($app, $zip, [IO.Compression.CompressionLevel]::Optimal, $true)
$verify = Join-Path $base '中文 路径验证'
[IO.Compression.ZipFile]::ExtractToDirectory($zip,$verify)
$exe = Join-Path $verify 'ds-KM-pet\ds-KM-pet.exe'
$checks = @('--check-assets','--smoke-test','--demo --smoke-test') + @($packs | ForEach-Object { "--skin $_ --smoke-test" })
foreach ($params in $checks) {
    $proc = Start-Process -FilePath $exe -ArgumentList $params -WindowStyle Hidden -WorkingDirectory "$PWD\build" -PassThru
    if (-not $proc.WaitForExit(20000)) { throw "Timeout $params" }
    "$params exit $($proc.ExitCode)" | Tee-Object -FilePath "$report/portable.log" -Append
    if ($proc.ExitCode -ne 0) { throw "Failed $params" }
}
$hash = (Get-FileHash -LiteralPath $zip).Hash
"$hash  $name" | Set-Content -LiteralPath "$report\SHA256SUMS" -Encoding ascii
if (!$VerifyOnly) {
    New-Item -ItemType Directory -Force -Path dist | Out-Null
    [IO.File]::Move($zip, $target)
    Write-Output $target
}
Write-Output "$hash  $name"
