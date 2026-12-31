param(
    [switch]$Purge,
    [switch]$AppOnly,
    [switch]$PauseAfter
)

$ErrorActionPreference = 'Stop'
$installDir = Join-Path $env:LOCALAPPDATA 'Programs\AbookDNXS'
$configDir = Join-Path $env:LOCALAPPDATA 'AbookDNXS'
$shortcutDir = Join-Path ([Environment]::GetFolderPath('Programs')) 'Abook DNXS Upload Poster'

try {
    if (-not $Purge -and -not $AppOnly) {
        $choice = Read-Host 'Remove app only [A], purge app and settings [P], or cancel [C]? [A]'
        switch ($choice) {
            { $_ -match '^(p|purge)$' } { $Purge = $true }
            { $_ -match '^(a|)$' } {}
            default { Write-Host 'Uninstall canceled.'; return }
        }
    }
    if ($Purge) {
        Write-Host "Purge also permanently removes settings, credentials, logs, and the default staging files in $configDir."
        if ((Read-Host 'Type PURGE to continue') -cne 'PURGE') {
            Write-Host 'Uninstall canceled.'
            return
        }
    }
    if (Get-Process python,pythonw -ErrorAction SilentlyContinue |
            Where-Object { $_.Path -and $_.Path.StartsWith("$installDir\", [StringComparison]::OrdinalIgnoreCase) }) {
        throw 'Close Abook before uninstalling it.'
    }
    foreach ($name in @('Abook DNXS Upload Poster', 'Uninstall Abook DNXS Upload Poster')) {
        $shortcut = Join-Path $shortcutDir "$name.lnk"
        if (Test-Path -LiteralPath $shortcut) { Remove-Item -LiteralPath $shortcut -Force }
    }
    if ((Test-Path -LiteralPath $shortcutDir) -and -not (Get-ChildItem -LiteralPath $shortcutDir -Force)) {
        Remove-Item -LiteralPath $shortcutDir
    }
    if (Test-Path -LiteralPath $installDir) { Remove-Item -LiteralPath $installDir -Recurse -Force }
    if ($Purge -and (Test-Path -LiteralPath $configDir)) {
        Remove-Item -LiteralPath $configDir -Recurse -Force
    }
    Write-Host 'Abook removed.'
    if (-not $Purge -and -not $AppOnly) { Write-Host "Settings kept in $configDir" }
} catch {
    Write-Host "Uninstall failed: $($_.Exception.Message)" -ForegroundColor Red
    exit 1
} finally {
    if ($PauseAfter) { Read-Host 'Press Enter to close this window' | Out-Null }
}
