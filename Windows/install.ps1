param(
    [switch]$SkipUploadTools,
    [switch]$InstallUploadTools,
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
    Nyuu = @{
        File = 'nyuu-v0.4.2-win32.7z'
        Url = 'https://github.com/animetosho/Nyuu/releases/download/v0.4.2/nyuu-v0.4.2-win32.7z'
        Hash = 'b14eb105e064ec2bd8f6d872c1c652a9943ea54d767c80554617f4eff6c801b8'
    }
    ParPar = @{
        File = 'parpar-v0.4.6-win64.7z'
        Url = 'https://github.com/animetosho/ParPar/releases/download/v0.4.6/parpar-v0.4.6-win64.7z'
        Hash = '9a7d9f50b8a519e0a49263d80b62ce9c4312eecf6723311211824b5facf73c6d'
    }
}

function Expand-AbookAsset($Asset, [string]$Destination) {
    New-Item -ItemType Directory -Path $Destination -Force | Out-Null
    $download = Join-Path $staging $Asset.File
    $localArchive = if ($ArchiveDirectory) { Join-Path $ArchiveDirectory $Asset.File }
    if ($localArchive -and (Test-Path -LiteralPath $localArchive -PathType Leaf)) {
        Copy-Item -LiteralPath $localArchive -Destination $download
    } else {
        Write-Host "Downloading $($Asset.File)"
        Invoke-WebRequest -UseBasicParsing -Uri $Asset.Url -OutFile $download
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
    Expand-AbookAsset $assets.Python $runtimeExtract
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
    if (-not $SkipUploadTools -and
            ($InstallUploadTools -or (Read-Host 'Install the optional Nyuu and ParPar upload tools? [y/N]') -match '^(y|yes)$')) {
        $toolExtract = Join-Path $staging 'upload-extract'
        try {
            Expand-AbookAsset $assets.Nyuu (Join-Path $toolExtract 'nyuu')
            Expand-AbookAsset $assets.ParPar (Join-Path $toolExtract 'parpar')
            foreach ($tool in @('nyuu', 'parpar')) {
                $file = Join-Path $toolExtract "$tool\$tool.exe"
                if (-not (Test-Path -LiteralPath $file -PathType Leaf)) { throw "Missing $tool.exe in the archive." }
            }
            foreach ($tool in @('nyuu', 'parpar')) {
                Copy-Item -LiteralPath (Join-Path $toolExtract "$tool\$tool.exe") -Destination $toolsDir -Force
            }
        } catch {
            Write-Warning "Optional upload tools could not be installed. $($_.Exception.Message)"
        } finally {
            if (Test-Path -LiteralPath $toolExtract) { Remove-Item -LiteralPath $toolExtract -Recurse -Force }
        }
    }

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
    Write-Host 'For uploads, install WinRAR separately. See Windows/README.md for Rar.exe setup and WebView2.'
} catch {
    Write-Host "Installation failed: $($_.Exception.Message)" -ForegroundColor Red
    exit 1
} finally {
    if (Test-Path -LiteralPath $staging) { Remove-Item -LiteralPath $staging -Force -Recurse }
}
