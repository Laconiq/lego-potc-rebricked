# SDK officiel pour le test x86. Seuls la DLL et son fichier de licence sont distribués.
$ErrorActionPreference = 'Stop'
$root = Split-Path $PSScriptRoot
$version = '3.4.22'
$hash = '8e2abf2c6a0d91593b1cc9af6da5368f916da7fc8defae1bb1921247ba30954b'
$build = Join-Path $root 'build'
New-Item -ItemType Directory -Force -Path $build | Out-Null
$zip = Join-Path $build "SDL3-devel-$version-VC.zip"
if (!(Test-Path -LiteralPath $zip)) {
    Invoke-WebRequest "https://github.com/libsdl-org/SDL/releases/download/release-$version/SDL3-devel-$version-VC.zip" -OutFile $zip
}
if ((Get-FileHash -LiteralPath $zip).Hash -ne $hash) { throw "SHA256 incorrect pour $zip" }
Expand-Archive -LiteralPath $zip -DestinationPath $build -Force
$src = Join-Path $build "SDL3-$version"
Copy-Item -LiteralPath "$src/lib/x86/SDL3.dll" -Destination $build
Copy-Item -LiteralPath "$src/LICENSE.txt" -Destination "$build/SDL3-LICENSE.txt"
Write-Output "SDL3 $version x86 dans $build"
