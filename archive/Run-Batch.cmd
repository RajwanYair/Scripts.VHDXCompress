@echo off
REM =====================================================================
REM VHDX Compression Tool - Batch Mode Launcher
REM =====================================================================
REM This batch file runs the PowerShell script in fully automated mode
REM with no user interaction required.
REM =====================================================================

setlocal enabledelayedexpansion

echo VHDX Compression Tool - Batch Mode
echo ==================================

REM Check if running as Administrator
net session >nul 2>&1
if %errorLevel% neq 0 (
    echo ERROR: This script must be run as Administrator!
    echo Right-click and select "Run as Administrator"
    echo.
    pause
    exit /b 1
)

REM Get script directory and set paths
set "SCRIPT_DIR=%~dp0"
set "PS_SCRIPT=%SCRIPT_DIR%Compress-VHDX.ps1"
set "LOG_DIR=%SCRIPT_DIR%logs"

REM Check if PowerShell script exists
if not exist "%PS_SCRIPT%" (
    echo ERROR: PowerShell script not found: %PS_SCRIPT%
    pause
    exit /b 1
)

REM Create logs directory if it doesn't exist
if not exist "%LOG_DIR%" (
    mkdir "%LOG_DIR%"
)

echo Starting VHDX compression in batch mode...
echo Script: %PS_SCRIPT%
echo Log Directory: %LOG_DIR%
echo.

REM Run the PowerShell script with Force flag for no prompts
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%PS_SCRIPT%" -Force

REM Check exit code
if %errorLevel% equ 0 (
    echo.
    echo ================================================================
    echo VHDX compression completed successfully!
    echo Check the log file in the logs folder for detailed results.
    echo ================================================================
) else (
    echo.
    echo ================================================================
    echo VHDX compression failed with error code: %errorLevel%
    echo Check the log file in the logs folder for error details.
    echo ================================================================
)

echo.
echo Batch execution completed at %DATE% %TIME%

REM Auto-exit after 10 seconds if running in automated mode
REM Comment out the next two lines if you want the window to stay open
timeout /t 10 /nobreak >nul
exit /b %errorLevel%