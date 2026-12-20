# Fetches the compiler the viewer is built with into tools\llvm-mingw: Clang with the Windows headers, one pinned release,
# checked against its known hash. Nothing is installed; delete the folder to be rid of it.
$ErrorActionPreference = 'Stop'
$ProgressPreference = 'SilentlyContinue'  # its progress bar makes the download many times slower

$name = 'llvm-mingw-20261202-ucrt-x86_64'
$url = "https://github.com/mstorsjo/llvm-mingw/releases/download/20261202/$name.zip"
$sha256 = '89853CEEAE5863C9E69B13576D0DA910B586AFF5B250A3A4C2951CD71B497158'

$target = Join-Path $PSScriptRoot 'llvm-mingw'
$partial = Join-Path $PSScriptRoot 'llvm-mingw.partial'
if (Test-Path $target) { Write-Host "The compiler is already in $target"; exit 0 }
if (Test-Path $partial) { Remove-Item -Recurse -Force $partial }
New-Item -ItemType Directory $partial | Out-Null

$zip = Join-Path $partial 'download.zip'
Write-Host "Fetching $url (190 MB)"
[Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12
Invoke-WebRequest -UseBasicParsing $url -OutFile $zip
$got = (Get-FileHash -Algorithm SHA256 $zip).Hash
if ($got -ne $sha256) { throw "The download is not the expected file: its SHA-256 is $got, not $sha256" }

Write-Host 'Unpacking (740 MB)'
& "$env:SystemRoot\System32\tar.exe" -xf $zip -C $partial
if ($LASTEXITCODE -ne 0) { throw 'Unpacking failed' }
Move-Item (Join-Path $partial $name) $target
Remove-Item -Recurse -Force $partial
Write-Host "The compiler is in $target"
