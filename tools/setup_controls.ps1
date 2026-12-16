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

# Pictogrammes des boutons : Kenney Input Prompts 1.5a, CC0 (assets/controls/prompts.md).
# Le site ne donne que des liens signés et éphémères : on en demande un, puis on vérifie l'archive.
$prompts = Join-Path $build.FullName 'kenney-input-prompts'
$archive = Join-Path $build.FullName 'kenney-input-prompts-1.5a.zip'
if (!(Test-Path -LiteralPath $archive)) {
    $page = 'https://kenney.nl/assets/input-prompts'
    Invoke-WebRequest -Uri $page -SessionVariable kenney -UseBasicParsing | Out-Null
    $link = Invoke-RestMethod -Uri 'https://kenney.nl/download-link/6173736574732f696e7075742d70726f6d707473' `
        -WebSession $kenney -Headers @{ Referer = $page }
    Invoke-WebRequest -Uri $link.url -WebSession $kenney -OutFile $archive -UseBasicParsing
}
if ((Get-FileHash -LiteralPath $archive).Hash -ne 'AC2FCF599080B0F3BA2D174C9474DB6DF1A0E96FF0662580E2DA79A122AB78A1') {
    Remove-Item -LiteralPath $archive
    throw 'Archive Kenney Input Prompts inattendue : nouvelle version ? Vérifier sa licence avant de changer l''empreinte.'
}
if (!(Test-Path -LiteralPath (Join-Path $prompts 'License.txt'))) {
    Add-Type -AssemblyName System.IO.Compression.FileSystem
    $zip = [IO.Compression.ZipFile]::OpenRead($archive)
    try {
        foreach ($entry in $zip.Entries) {
            if ($entry.Name -and ($entry.FullName -eq 'License.txt' -or
                $entry.FullName -match '^(Xbox|PlayStation) Series/Vector/[^/]+\.svg$')) {
                $dest = Join-Path $prompts ($entry.FullName -replace '^.*/', '')
                New-Item -ItemType Directory -Force -Path $prompts | Out-Null
                [IO.Compression.ZipFileExtensions]::ExtractToFile($entry, $dest, $true)
            }
        }
    } finally { $zip.Dispose() }
}
