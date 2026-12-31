param(
    [string]$ArchiveDirectory
)

$ErrorActionPreference = 'Stop'
$ProgressPreference = 'SilentlyContinue'
$sourceDir = Split-Path -Parent $PSScriptRoot
$programsDir = Join-Path $env:LOCALAPPDATA 'Programs'
$installDir = Join-Path $programsDir 'AbookDNXS'
$configDir = Join-Path $env:LOCALAPPDATA 'AbookDNXS'
$shortcutDir = Join-Path ([Environment]::GetFolderPath('Programs')) 'Abook DNXS Upload Poster'
$staging = Join-Path $programsDir ('.abook-install-' + [guid]::NewGuid())
$backup = Join-Path $programsDir ('.abook-previous-' + [guid]::NewGuid())
$assets = @{
    Python = @{
        File = 'cpython-3.12.16+20261215-x86_64-pc-windows-msvc-install_only.tar.gz'
        Url = 'https://github.com/astral-sh/python-build-standalone/releases/download/20261215/cpython-3.12.16%2B20261215-x86_64-pc-windows-msvc-install_only.tar.gz'
        Hash = 'b5bd28026facbca690b9bd546d98e638a1fa9351298de0896f0d31073c4e7a81'
    }

}

function Get-AbookToolAsset([string]$Repository, [string[]]$AssetPatterns) {
    Write-Host "Looking up the latest compatible release of $Repository"
    $request = @{
        Uri = "https://api.github.com/repos/$Repository/releases?per_page=10"
        Headers = @{ Accept = 'application/vnd.github+json' }
        TimeoutSec = 30
    }
    $releases = Invoke-RestMethod @request
    foreach ($release in $releases) {
        if ($release.draft -or $release.prerelease) { continue }
        foreach ($pattern in $AssetPatterns) {
            $asset = $release.assets | Where-Object { $_.name -match $pattern } | Select-Object -First 1
            if (-not $asset) { continue }

            $url = [uri]$asset.browser_download_url
            if ($url.Scheme -ne 'https' -or $url.Host -ne 'github.com' -or
                    -not $url.AbsolutePath.StartsWith("/$Repository/releases/download/", [StringComparison]::Ordinal)) {
                throw "Unexpected download URL for $($asset.name)."
            }
            if ($asset.digest -match '^sha256:([0-9a-fA-F]{64})$') {
                $hash = $Matches[1]
            } elseif ($url.AbsolutePath -ceq '/animetosho/Nyuu/releases/download/v0.4.2/nyuu-v0.4.2-win32.7z') {
                # This older release predates GitHub's asset digests.
                $hash = 'b14eb105e064ec2bd8f6d872c1c652a9943ea54d767c80554617f4eff6c801b8'
            } else {
                throw "No SHA-256 checksum is published for $($asset.name)."
            }
            return @{ File = $asset.name; Url = $url.AbsoluteUri; Hash = $hash }
        }
    }
    throw "No compatible Windows release was found for $Repository."
}

function Expand-AbookAsset($Asset, [string]$Destination, [switch]$AllowLocalArchive) {
    New-Item -ItemType Directory -Path $Destination -Force | Out-Null
    $download = Join-Path $staging $Asset.File
    $localArchive = if ($AllowLocalArchive -and $ArchiveDirectory) { Join-Path $ArchiveDirectory $Asset.File }
    if ($localArchive -and (Test-Path -LiteralPath $localArchive -PathType Leaf)) {
        Copy-Item -LiteralPath $localArchive -Destination $download
    } else {
        Write-Host "Downloading $($Asset.File)"
        Invoke-WebRequest -UseBasicParsing -Uri $Asset.Url -OutFile $download -TimeoutSec 120
    }
    if ((Get-FileHash -LiteralPath $download -Algorithm SHA256).Hash -ne $Asset.Hash) {
        throw "Checksum verification failed for $($Asset.File)."
    }
    & $tarExe -xf $download -C $Destination
    if ($LASTEXITCODE -ne 0) { throw "Could not extract $($Asset.File)." }
    Remove-Item -LiteralPath $download
}

function New-AbookShortcut([string]$Name, [string]$Target, [string]$Arguments) {
    $shortcut = $shell.CreateShortcut((Join-Path $shortcutDir "$Name.lnk"))
    $shortcut.TargetPath = $Target
    $shortcut.Arguments = $Arguments
    $shortcut.WorkingDirectory = $env:LOCALAPPDATA
    $shortcut.Save()
}

try {
    $architecture = if ($env:PROCESSOR_ARCHITEW6432) { $env:PROCESSOR_ARCHITEW6432 } else { $env:PROCESSOR_ARCHITECTURE }
    if ($architecture -ne 'AMD64') { throw 'This package targets 64-bit Intel or AMD Windows.' }
    $tarExe = (Get-Command tar.exe -ErrorAction Stop).Source
    if (Get-Process python,pythonw -ErrorAction SilentlyContinue |
            Where-Object { $_.Path -and $_.Path.StartsWith("$installDir\", [StringComparison]::OrdinalIgnoreCase) }) {
        throw 'Close Abook before installing or updating it.'
    }
    [Net.ServicePointManager]::SecurityProtocol = [Net.ServicePointManager]::SecurityProtocol -bor [Net.SecurityProtocolType]::Tls12

    New-Item -ItemType Directory -Path $staging -Force | Out-Null
    $runtimeExtract = Join-Path $staging 'runtime-extract'
    Expand-AbookAsset $assets.Python $runtimeExtract -AllowLocalArchive
    Move-Item -LiteralPath (Join-Path $runtimeExtract 'python') -Destination (Join-Path $staging 'runtime')
    Remove-Item -LiteralPath $runtimeExtract
    $python = Join-Path $staging 'runtime\python.exe'
    if (-not (Test-Path -LiteralPath $python -PathType Leaf)) { throw 'The Windows runtime did not contain python.exe.' }

    foreach ($asset in @('abook.py', 'requirements.txt', 'themes', 'userscripts', 'USER-MANUAL.md')) {
        Copy-Item -LiteralPath (Join-Path $sourceDir $asset) -Destination $staging -Recurse
    }
    $windowsDocs = Join-Path $staging 'Windows'
    New-Item -ItemType Directory -Path $windowsDocs | Out-Null
    Copy-Item -LiteralPath (Join-Path $PSScriptRoot 'README.md') -Destination $windowsDocs
    Copy-Item -LiteralPath (Join-Path $PSScriptRoot 'Launch Abook.cmd') -Destination $staging
    Copy-Item -LiteralPath (Join-Path $PSScriptRoot 'uninstall.ps1') -Destination $staging
    & $python -I -m pip --disable-pip-version-check install --no-cache-dir -r (Join-Path $staging 'requirements.txt')
    if ($LASTEXITCODE -ne 0) { throw 'Installing Python packages failed.' }
    & $python -I -c 'import tkinter, requests, bs4, mutagen, PIL, tkinterdnd2, webview'
    if ($LASTEXITCODE -ne 0) { throw 'The installed runtime failed its dependency check.' }

    $toolsDir = Join-Path $staging 'tools'
    $existingTools = Join-Path $installDir 'tools'
    if (Test-Path -LiteralPath $existingTools -PathType Container) {
        Copy-Item -LiteralPath $existingTools -Destination $toolsDir -Recurse
    } else {
        New-Item -ItemType Directory -Path $toolsDir | Out-Null
    }
    $toolExtract = Join-Path $staging 'upload-extract'
    $nyuuAsset = Get-AbookToolAsset 'animetosho/Nyuu' @(
        '^nyuu-[a-zA-Z0-9.]+-(win64|windows-x64|win-x64)\.7z$',
        '^nyuu-[a-zA-Z0-9.]+-win32\.7z$'
    )
    $parparAsset = Get-AbookToolAsset 'animetosho/ParPar' @(
        '^parpar-[a-zA-Z0-9.]+-(win64|windows-x64|win-x64)\.7z$'
    )
    Expand-AbookAsset $nyuuAsset (Join-Path $toolExtract 'nyuu')
    Expand-AbookAsset $parparAsset (Join-Path $toolExtract 'parpar')
    foreach ($tool in @('nyuu', 'parpar')) {
        $file = Join-Path $toolExtract "$tool\$tool.exe"
        if (-not (Test-Path -LiteralPath $file -PathType Leaf)) {
            throw "Missing $tool.exe in the archive."
        }
        & $file --version
        if ($LASTEXITCODE -ne 0) { throw "$tool.exe did not start on this Windows installation." }
        Copy-Item -LiteralPath $file -Destination $toolsDir -Force
    }
    Remove-Item -LiteralPath $toolExtract -Recurse -Force

    if (Test-Path -LiteralPath $installDir) {
        Move-Item -LiteralPath $installDir -Destination $backup
    }
    try {
        Move-Item -LiteralPath $staging -Destination $installDir
    } catch {
        if (Test-Path -LiteralPath $backup) {
            Move-Item -LiteralPath $backup -Destination $installDir
        }
        throw
    }
    if (Test-Path -LiteralPath $backup) { Remove-Item -LiteralPath $backup -Recurse -Force }

    New-Item -ItemType Directory -Path $shortcutDir -Force | Out-Null
    $shell = New-Object -ComObject WScript.Shell
    New-AbookShortcut 'Abook DNXS Upload Poster' (Join-Path $installDir 'runtime\pythonw.exe') ("-I `"{0}`"" -f (Join-Path $installDir 'abook.py'))
    $uninstallScript = Join-Path $installDir 'uninstall.ps1'
    $windowsPowerShell = Join-Path $env:SystemRoot 'System32\WindowsPowerShell\v1.0\powershell.exe'
    New-AbookShortcut 'Uninstall Abook DNXS Upload Poster' $windowsPowerShell "-NoProfile -ExecutionPolicy Bypass -File `"$uninstallScript`" -PauseAfter"

    Write-Host "Installed. Open Abook DNXS Upload Poster from Start, or run $installDir\Launch Abook.cmd"
    Write-Host "Settings and logs: $configDir"
    Write-Host 'Nyuu and ParPar installed. For RAR creation, install WinRAR separately. See Windows/README.md for Rar.exe setup and WebView2.'
} catch {
    Write-Host "Installation failed: $($_.Exception.Message)" -ForegroundColor Red
    exit 1
} finally {
    if (Test-Path -LiteralPath $staging) { Remove-Item -LiteralPath $staging -Force -Recurse }
}
