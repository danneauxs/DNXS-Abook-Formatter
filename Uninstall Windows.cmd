@echo off
setlocal DisableDelayedExpansion
"%SystemRoot%\System32\WindowsPowerShell\v1.0\powershell.exe" -NoProfile -ExecutionPolicy Bypass -File "%~dp0Windows\uninstall.ps1" %*
set "ABOOK_STATUS=%ERRORLEVEL%"
echo.
pause
exit /b %ABOOK_STATUS%
