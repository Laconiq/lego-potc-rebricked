# Illustration du ponton sans texte, référencée par LaunchBox (image 1349076).
$ErrorActionPreference = 'Stop'
$root = Split-Path $PSScriptRoot
$build = New-Item -ItemType Directory -Force -Path (Join-Path $root 'build')
$source = Join-Path $build.FullName 'controls-background.jpg'
$url = 'https://images.launchbox-app.com/fbf80bf3-4855-4467-b196-b4c6759522a7.jpg'
if (!(Test-Path -LiteralPath $source)) {
    Invoke-WebRequest -Uri $url -OutFile $source
}
if ((Get-FileHash -LiteralPath $source).Hash -ne '7A6CB664BC94390B0AA94EADA89D9B25477B2A591965E1212822D175B5C03D16') {
    throw 'Image du ponton inattendue'
}
$engine = Join-Path $build.FullName 'realesrgan/realesrgan-ncnn-vulkan.exe'
$hd = Join-Path $build.FullName 'controls-background-x4.png'
if ((Test-Path -LiteralPath $engine) -and !(Test-Path -LiteralPath $hd)) {
    Push-Location (Split-Path $engine)
    try {
        & $engine -i $source -o $hd -n realesrgan-x4plus -s 4 -t 256 -f png
        if ($LASTEXITCODE -ne 0) { throw "Échec de l'agrandissement local du fond" }
    } finally { Pop-Location }
}
