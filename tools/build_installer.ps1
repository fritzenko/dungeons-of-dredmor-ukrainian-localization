$ErrorActionPreference = "Stop"
$ScriptsDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$Root = Split-Path -Parent $ScriptsDir
$GameDir = Split-Path -Parent $Root
$ReleaseDir = Join-Path $Root "release"
$InstDir = Join-Path $Root "installer"
$Csc = "C:\Windows\Microsoft.NET\Framework64\v4.0.30319\csc.exe"

Push-Location $GameDir
try {
    Write-Host "=== 1/5 Building & validating all 34 localized XMLs ==="
    python (Join-Path $ScriptsDir "build_and_validate.py")
    if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

    Write-Host "`n=== 2/5 Building patched Dungeons of Dredmor.exe ==="
    python (Join-Path $ScriptsDir "patch_exe.py")
    if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

    Write-Host "`n=== 3/5 Building compact Ukrainian payload & icon ==="
    python (Join-Path $ScriptsDir "build_installer_payload.py")
    if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

    Write-Host "`n=== 4/5 Compiling Dredmor_UK_Installer_v1.0.exe ==="
    New-Item -ItemType Directory -Force -Path $ReleaseDir | Out-Null
    $OutExe = Join-Path $ReleaseDir "Dredmor_UK_Installer_v1.0.exe"
    & $Csc /nologo /target:winexe /platform:anycpu /optimize+ `
        "/win32icon:$InstDir\dredmor_uk.ico" `
        "/resource:$InstDir\uk_patch_payload.dat,uk_patch_payload.dat" `
        /reference:System.Windows.Forms.dll `
        /reference:System.Drawing.dll `
        "/out:$OutExe" `
        "$InstDir\DredmorUkInstaller.cs"
    if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

    Write-Host "`n=== 5/5 Packaging ZIP archive & SHA-256 checksums ==="
    $ReadmeTxt = Join-Path $ReleaseDir "README_UK.txt"
    $OutZip = Join-Path $ReleaseDir "Dredmor_UK_Installer_v1.0.zip"
    if (Test-Path $OutZip) { Remove-Item $OutZip -Force }
    Compress-Archive -Path $OutExe, $ReadmeTxt -DestinationPath $OutZip -CompressionLevel Optimal

    $hExe = (Get-FileHash $OutExe -Algorithm SHA256).Hash
    $hZip = (Get-FileHash $OutZip -Algorithm SHA256).Hash
    $szExe = (Get-Item $OutExe).Length
    $szZip = (Get-Item $OutZip).Length

    $shaText = @"
SHA-256 контрольні суми (Dungeons of Dredmor — Українізатор v1.0)
Dredmor_UK_Installer_v1.0.exe ($szExe байт): $hExe
Dredmor_UK_Installer_v1.0.zip ($szZip байт): $hZip
"@
    Set-Content -Path (Join-Path $ReleaseDir "SHA256.txt") -Value $shaText -Encoding UTF8
    Write-Host $shaText
    Write-Host "`n[DONE] Release artifacts ready in: $ReleaseDir"
}
finally {
    Pop-Location
}
