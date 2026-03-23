param(
    [switch]$Clean = $true
)

$ErrorActionPreference = "Stop"
Set-StrictMode -Version Latest

$iconPath = "assets/app.ico"
$versionInfoPath = "version_info.txt"

if (-not (Test-Path $iconPath)) {
    throw "Missing icon file: $iconPath"
}

if (-not (Test-Path $versionInfoPath)) {
    throw "Missing version file: $versionInfoPath"
}

Write-Host "[1/4] Installing build dependencies..."
python -m pip install --upgrade pip
python -m pip install -r requirements-build.txt

if ($Clean) {
    Write-Host "[2/4] Cleaning previous build outputs..."
    if (Test-Path build) {
        Remove-Item -Recurse -Force build
    }
    if (Test-Path dist) {
        Remove-Item -Recurse -Force dist
    }
}

Write-Host "[3/4] Building one-file GUI executable with PyInstaller..."
python -m PyInstaller --noconfirm --clean thucloud-getlink-ui.spec

Write-Host "[4/4] Preparing release folder..."
$releaseDir = "release"
if (Test-Path $releaseDir) {
    Remove-Item -Recurse -Force $releaseDir
}
New-Item -ItemType Directory -Path $releaseDir | Out-Null

Copy-Item "dist/thucloud-getlink-ui.exe" "$releaseDir/thucloud-getlink-ui.exe"
Copy-Item "README.md" "$releaseDir/README.md"
Copy-Item $iconPath "$releaseDir/app.ico"
Copy-Item $versionInfoPath "$releaseDir/version_info.txt"

Write-Host "Build completed. Files are in ./$releaseDir"
