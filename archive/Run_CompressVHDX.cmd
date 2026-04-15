@echo off
setlocal
REM Runs the PowerShell script non-interactively, bypassing policy.
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0Compress-AllVHDX.ps1" %*
endlocal
