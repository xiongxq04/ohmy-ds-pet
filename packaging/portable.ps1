#requires -Version 7.0
param([string]$Version, [switch]$VerifyOnly, [switch]$WithSingleFile)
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
$stem = "ds-KM-pet_win64_$Version"
$outputs = @("$stem.zip")
if ($WithSingleFile) { $outputs += "$stem.exe" }
foreach ($name in $outputs) {
    if (!$VerifyOnly -and (Test-Path -LiteralPath "dist\$name")) { throw "Already exists: $name" }
}
$run = "$Version-" + (Get-Date -Format 'yyyyMMdd-HHmmss-ffffff')
$report = Join-Path $PWD "reports\runs\$run"
& $py -m tools.verify --report $report
if ($LASTEXITCODE) { throw 'Preflight failed' }
$base = Join-Path $PWD "build\$run"
$app = Join-Path $base "ds-KM-pet"
$zip = Join-Path $base "$stem.zip"
$env:PYINSTALLER_CONFIG_DIR = "$base\installer"
New-Item -ItemType Directory -Path $base | Out-Null
$numbers = $project.Replace('.', ',') + ',0'
@"
VSVersionInfo(
  ffi=FixedFileInfo(filevers=($numbers), prodvers=($numbers), OS=0x40004, fileType=1),
  kids=[StringFileInfo([StringTable('080404B0', [
    StringStruct('ProductName', 'ds-KM-pet'),
    StringStruct('FileDescription', 'ds-KM-pet 键鼠互动桌宠'),
    StringStruct('FileVersion', '$Version'),
    StringStruct('ProductVersion', '$Version')
  ])]), VarFileInfo([VarStruct('Translation', [2052, 1200])])])
"@ | Set-Content -LiteralPath "$base\version.txt" -Encoding utf8
$common = @('--windowed', '--distpath', $base, '--specpath', "$base\spec", '--workpath', "$base\work",
            '--paths', '.', '--icon', "$PWD\assets\whale\whale_keyboard_v1.png", '--version-file', "$base\version.txt")
& $py -m PyInstaller @common --onedir --name ds-KM-pet packaging\entry.py
if ($LASTEXITCODE) { throw 'Build failed' }
$packs = (Get-Content -Raw -Encoding utf8 packaging/skins.json | ConvertFrom-Json -AsHashtable).Keys
New-Item -ItemType Directory -Path "$app\assets","$app\licenses" | Out-Null
foreach ($id in $packs) {
    Copy-Item -LiteralPath "assets\$id" -Destination "$app\assets" -Recurse
}
Copy-Item -LiteralPath '皮肤包说明_v1.md','使用说明_v3.md' -Destination $app
Copy-Item -LiteralPath 'voice' -Destination $app -Recurse
Copy-Item -LiteralPath 'accessories' -Destination $app -Recurse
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
function Test-PetBundle([string]$Exe, [string]$Log) {
    $checks = @('--check-assets','--smoke-test','--demo --smoke-test') + @($packs | ForEach-Object { "--skin $_ --smoke-test" })
    foreach ($params in $checks) {
        $proc = Start-Process -FilePath $Exe -ArgumentList $params -WindowStyle Hidden -WorkingDirectory "$PWD\build" -PassThru
        if (-not $proc.WaitForExit(30000)) {
            $proc.Kill($true)
            throw "Timeout $params"
        }
        "$params exit $($proc.ExitCode)" | Tee-Object -FilePath $Log -Append
        if ($proc.ExitCode -ne 0) { throw "Failed $params" }
    }
}
Test-PetBundle "$verify\ds-KM-pet\ds-KM-pet.exe" "$report\portable.log"
if ($WithSingleFile) {
    # Reuse the curated payload, excluding the onedir runtime and launcher.
    & $py -m PyInstaller @common --onefile --name $stem --add-data "$app\assets:assets" `
        --add-data "$app\licenses:licenses" --add-data "$app\皮肤包说明_v1.md:." `
        --add-data "$app\accessories:accessories" --add-data "$app\voice:voice" --add-data "$app\使用说明_v3.md:." packaging\entry.py
    if ($LASTEXITCODE) { throw 'Single-file build failed' }
    Copy-Item -LiteralPath "$base\$stem.exe" -Destination $verify
    Test-PetBundle "$verify\$stem.exe" "$report\singlefile.log"
}
foreach ($name in $outputs) {
    $hash = (Get-FileHash -LiteralPath "$base\$name").Hash
    "$hash  $name" | Tee-Object -FilePath "$report\SHA256SUMS" -Append
}
if (!$VerifyOnly) {
    New-Item -ItemType Directory -Force -Path dist | Out-Null
    foreach ($name in $outputs) {
        [IO.File]::Move("$base\$name", "$PWD\dist\$name")
        Write-Output "$PWD\dist\$name"
    }
}
