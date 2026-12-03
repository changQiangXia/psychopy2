param(
    [string]$PythonExe = "$env:CONDA_PREFIX\python.exe",
    [string]$EntryScript = "grad_cpt.py",
    [string]$AppName = "GradCPT",
    [switch]$CleanFirst
)

$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot

if (-not $PythonExe -or $PythonExe -eq "\python.exe") {
    throw "No active Python environment. Activate psy first: mamba activate psy"
}
if (-not (Test-Path $PythonExe)) {
    throw "Python executable not found: $PythonExe"
}

if (-not (Test-Path $EntryScript)) {
    throw "Entry script not found: $EntryScript"
}

Write-Host "Using Python: $PythonExe"

& $PythonExe -m pip show pyinstaller *> $null
if ($LASTEXITCODE -ne 0) {
    Write-Host "PyInstaller not found. Installing..."
    & $PythonExe -m pip install pyinstaller
}

if ($CleanFirst) {
    if (Test-Path ".\dist") { Remove-Item ".\dist" -Recurse -Force }
    if (Test-Path ".\build") { Remove-Item ".\build" -Recurse -Force }
    if (Test-Path ".\$AppName.spec") { Remove-Item ".\$AppName.spec" -Force }
}

$pyinstallerArgs = @(
    "-m", "PyInstaller",
    "--noconfirm",
    "--clean",
    "--windowed",
    "--onedir",
    "--name", $AppName,
    "--collect-all", "psychopy",
    "--collect-all", "pandas",
    "--collect-all", "numpy",
    "--collect-all", "scipy",
    "--collect-all", "openpyxl",
    "--collect-all", "pyglet",
    "--hidden-import", "wx",
    "--hidden-import", "wx.grid",
    $EntryScript
)

Write-Host "Running PyInstaller..."
& $PythonExe @pyinstallerArgs

if ($LASTEXITCODE -ne 0) {
    throw "PyInstaller build failed with exit code $LASTEXITCODE"
}

$outDir = Join-Path $PSScriptRoot (Join-Path "dist" $AppName)
if (-not (Test-Path $outDir)) {
    throw "Build finished but output folder not found: $outDir"
}

$materialDir = Join-Path $PSScriptRoot "newData"
$materialZip = Get-ChildItem -LiteralPath $materialDir -Filter "*.zip" -File |
    Sort-Object Name |
    Select-Object -First 1
if (-not $materialZip) {
    throw "No material ZIP found in: $materialDir"
}
Copy-Item -LiteralPath $materialZip.FullName -Destination (Join-Path $outDir $materialZip.Name) -Force
Write-Host "Copied material ZIP to output folder."

Write-Host ""
Write-Host "Build done."
Write-Host "Executable folder: $outDir"
Write-Host "Main executable: $(Join-Path $outDir ($AppName + '.exe'))"

