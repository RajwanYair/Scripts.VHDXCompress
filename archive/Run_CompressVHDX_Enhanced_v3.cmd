@echo off
REM =====================================================================
REM Enhanced VHDX Compression Tool Launcher v3.0
REM =====================================================================

setlocal enabledelayedexpansion

echo.
echo ========================================================================
echo                    VHDX Compression Tool v3.0
echo ========================================================================
echo.

REM Check if running as Administrator
net session >nul 2>&1
if %errorLevel% neq 0 (
    echo ERROR: This script must be run as Administrator!
    echo Right-click and select "Run as Administrator"
    echo.
    pause
    exit /b 1
)

REM Get script directory
set "SCRIPT_DIR=%~dp0"

REM Check if PowerShell script exists
set "PS_SCRIPT=%SCRIPT_DIR%Compress-AllVHDX-Enhanced-v3.ps1"
if not exist "%PS_SCRIPT%" (
    echo ERROR: PowerShell script not found: %PS_SCRIPT%
    pause
    exit /b 1
)

REM Configuration menu
:MENU
cls
echo.
echo ========================================================================
echo                    VHDX Compression Tool v3.0
echo ========================================================================
echo.
echo Select compression mode:
echo.
echo 1. Quick Scan (Default settings)
echo 2. Full Scan with Backup
echo 3. Dry Run (Preview only)
echo 4. Custom Parameters
echo 5. Advanced Options
echo 6. Exit
echo.
set /p "choice=Enter your choice (1-6): "

if "%choice%"=="1" goto QUICK
if "%choice%"=="2" goto BACKUP
if "%choice%"=="3" goto DRYRUN
if "%choice%"=="4" goto CUSTOM
if "%choice%"=="5" goto ADVANCED
if "%choice%"=="6" goto EXIT
goto MENU

:QUICK
echo.
echo Starting Quick Scan...
echo.
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%PS_SCRIPT%" -ShowProgress
goto COMPLETE

:BACKUP
echo.
echo Starting Full Scan with Backup Creation...
echo.
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%PS_SCRIPT%" -CreateBackup -ShowProgress -MinFileSizeGB 0.5
goto COMPLETE

:DRYRUN
echo.
echo Starting Dry Run (Preview Mode)...
echo.
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%PS_SCRIPT%" -DryRun -ShowProgress -Verbose
goto COMPLETE

:CUSTOM
cls
echo.
echo ========================================================================
echo                        Custom Parameters
echo ========================================================================
echo.
echo Enter custom parameters (or press Enter for defaults):
echo.
set /p "custom_params=Parameters: "
echo.
echo Starting Custom Scan...
echo.
if "%custom_params%"=="" (
    powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%PS_SCRIPT%" -ShowProgress
) else (
    powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%PS_SCRIPT%" %custom_params%
)
goto COMPLETE

:ADVANCED
cls
echo.
echo ========================================================================
echo                        Advanced Options
echo ========================================================================
echo.
echo Available Advanced Parameters:
echo.
echo -RootPaths "C:\VMs","D:\VirtualMachines"  : Specify custom scan paths
echo -SkipPaths "C:\Temp","D:\Logs"           : Exclude specific paths
echo -MinFileSizeGB 1.0                       : Minimum file size to process
echo -MaxRetries 5                            : Maximum retry attempts
echo -HandleExe "C:\Tools\handle64.exe"       : Path to Sysinternals Handle
echo -Parallel                                : Enable parallel processing
echo -MaxParallelJobs 4                       : Number of parallel jobs
echo -CreateBackup                            : Create backups before compression
echo -DryRun                                  : Preview mode only
echo -IncludeNetwork                          : Include network drives
echo -IncludeRemovable                        : Include USB/removable drives
echo -ShowProgress                            : Show progress bars
echo -Verbose                                 : Enable verbose logging
echo.
echo Example: -RootPaths "C:\VMs" -CreateBackup -Parallel -ShowProgress
echo.
set /p "advanced_params=Enter advanced parameters: "
echo.
echo Starting Advanced Scan...
echo.
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%PS_SCRIPT%" %advanced_params%
goto COMPLETE

:COMPLETE
echo.
echo ========================================================================
echo                        Operation Complete
echo ========================================================================
echo.
echo Check the log file in %TEMP% folder for detailed results.
echo.
set /p "restart=Run again? (y/N): "
if /i "%restart%"=="y" goto MENU
goto EXIT

:EXIT
echo.
echo Goodbye!
echo.
pause
exit /b 0