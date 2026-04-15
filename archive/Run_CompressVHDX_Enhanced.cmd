@echo off
setlocal enabledelayedexpansion

REM ====================================================================
REM Enhanced VHDX Compression Tool Launcher
REM Provides multiple execution options and parameter validation
REM ====================================================================

:main
echo.
echo ====================================================================
echo Enhanced VHDX Compression Tool Launcher
echo ====================================================================
echo.

REM Check if running as administrator
net session >nul 2>&1
if %errorLevel% == 0 (
    echo [INFO] Running with Administrator privileges
) else (
    echo [WARNING] Not running as Administrator - script will attempt elevation
)

REM Default to enhanced script if available, fallback to original
set "SCRIPT_PATH=%~dp0Compress-AllVHDX-Enhanced.ps1"
if not exist "%SCRIPT_PATH%" (
    set "SCRIPT_PATH=%~dp0Compress-AllVHDX.ps1"
    echo [INFO] Using original script: %SCRIPT_PATH%
) else (
    echo [INFO] Using enhanced script: %SCRIPT_PATH%
)

if not exist "%SCRIPT_PATH%" (
    echo [ERROR] Neither enhanced nor original PowerShell script found!
    echo Expected locations:
    echo   - %~dp0Compress-AllVHDX-Enhanced.ps1
    echo   - %~dp0Compress-AllVHDX.ps1
    pause
    exit /b 1
)

REM Parse command line arguments or show menu
if "%~1"=="" (
    call :show_menu
) else (
    call :run_with_args %*
)

goto :eof

:show_menu
cls
echo.
echo ====================================================================
echo VHDX Compression Tool - Execution Options
echo ====================================================================
echo.
echo 1. Quick Run (scan all drives, default settings)
echo 2. Custom Run (specify parameters)  
echo 3. Dry Run (simulate without changes)
echo 4. Safe Run (with backups enabled)
echo 5. Parallel Run (faster processing)
echo 6. Advanced Options
echo 7. View Help
echo 8. Exit
echo.
set /p choice="Select option (1-8): "

if "%choice%"=="1" goto quick_run
if "%choice%"=="2" goto custom_run
if "%choice%"=="3" goto dry_run
if "%choice%"=="4" goto safe_run
if "%choice%"=="5" goto parallel_run
if "%choice%"=="6" goto advanced_options
if "%choice%"=="7" goto show_help
if "%choice%"=="8" goto exit
echo Invalid choice. Please try again.
pause
goto show_menu

:quick_run
echo.
echo [INFO] Starting Quick Run - scanning all drives with default settings
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%SCRIPT_PATH%"
goto end_execution

:custom_run
echo.
echo ====================================================================
echo Custom Run Configuration
echo ====================================================================
echo.
set /p root_paths="Root paths to scan (comma-separated, or ENTER for all drives): "
set /p min_size="Minimum file size in GB (default 0.1): "
set /p include_network="Include network drives? (y/N): "
set /p include_removable="Include removable drives? (y/N): "

set "custom_args="
if not "%root_paths%"=="" set "custom_args=%custom_args% -RootPaths '%root_paths%'"
if not "%min_size%"=="" set "custom_args=%custom_args% -MinFileSizeGB %min_size%"
if /i "%include_network%"=="y" set "custom_args=%custom_args% -IncludeNetwork"
if /i "%include_removable%"=="y" set "custom_args=%custom_args% -IncludeRemovable"

echo.
echo [INFO] Starting Custom Run with parameters: %custom_args%
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%SCRIPT_PATH%" %custom_args%
goto end_execution

:dry_run
echo.
echo [INFO] Starting Dry Run - no changes will be made
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%SCRIPT_PATH%" -DryRun -ShowProgress
goto end_execution

:safe_run
echo.
echo [INFO] Starting Safe Run with backups enabled
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%SCRIPT_PATH%" -CreateBackup -ShowProgress
goto end_execution

:parallel_run
echo.
echo [INFO] Starting Parallel Run for faster processing
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%SCRIPT_PATH%" -Parallel -ShowProgress
goto end_execution

:advanced_options
cls
echo.
echo ====================================================================
echo Advanced Options
echo ====================================================================
echo.
echo 1. Run with Handle.exe (force unlock files)
echo 2. Custom log path
echo 3. Exclude specific paths
echo 4. All advanced options
echo 5. Back to main menu
echo.
set /p adv_choice="Select option (1-5): "

if "%adv_choice%"=="1" goto handle_option
if "%adv_choice%"=="2" goto log_option
if "%adv_choice%"=="3" goto exclude_option
if "%adv_choice%"=="4" goto all_advanced
if "%adv_choice%"=="5" goto show_menu
echo Invalid choice.
pause
goto advanced_options

:handle_option
set /p handle_path="Enter path to handle.exe (or ENTER to skip): "
set "adv_args=-ShowProgress"
if not "%handle_path%"=="" set "adv_args=%adv_args% -HandleExe '%handle_path%'"
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%SCRIPT_PATH%" %adv_args%
goto end_execution

:log_option
set /p log_path="Enter custom log file path: "
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%SCRIPT_PATH%" -LogPath "%log_path%" -ShowProgress
goto end_execution

:exclude_option
set /p exclude_paths="Enter paths to exclude (comma-separated): "
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%SCRIPT_PATH%" -SkipPaths "%exclude_paths%" -ShowProgress
goto end_execution

:all_advanced
echo.
echo Configure all advanced options:
set /p handle_path="Handle.exe path (optional): "
set /p log_path="Custom log path (optional): "
set /p exclude_paths="Exclude paths (optional): "
set /p max_retries="Max retry attempts (default 5): "
set /p max_jobs="Max parallel jobs (default 2): "

set "adv_args=-ShowProgress"
if not "%handle_path%"=="" set "adv_args=%adv_args% -HandleExe '%handle_path%'"
if not "%log_path%"=="" set "adv_args=%adv_args% -LogPath '%log_path%'"
if not "%exclude_paths%"=="" set "adv_args=%adv_args% -SkipPaths '%exclude_paths%'"
if not "%max_retries%"=="" set "adv_args=%adv_args% -MaxRetries %max_retries%"
if not "%max_jobs%"=="" set "adv_args=%adv_args% -MaxParallelJobs %max_jobs%"

powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%SCRIPT_PATH%" %adv_args%
goto end_execution

:run_with_args
echo [INFO] Running with provided arguments: %*
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%SCRIPT_PATH%" %*
goto end_execution

:show_help
echo.
echo ====================================================================
echo VHDX Compression Tool Help
echo ====================================================================
echo.
echo This tool helps compress VHDX files to reclaim disk space.
echo.
echo Key Features:
echo - Automatic VM shutdown and disk unmounting
echo - Multiple compression methods (Optimize-VHD, DiskPart)
echo - Parallel processing support
echo - Backup creation and restoration
echo - Comprehensive logging and error handling
echo - Dry run mode for testing
echo.
echo Command Line Usage:
echo   %~nx0 [options]
echo.
echo Examples:
echo   %~nx0                           # Interactive menu
echo   %~nx0 -DryRun                   # Simulate without changes
echo   %~nx0 -CreateBackup             # Enable backups
echo   %~nx0 -Parallel                 # Use parallel processing
echo.
echo For complete parameter list, see the PowerShell script help:
powershell.exe -NoProfile -ExecutionPolicy Bypass -Command "Get-Help '%SCRIPT_PATH%' -Detailed"
echo.
pause
goto show_menu

:end_execution
echo.
echo ====================================================================
echo Execution Complete
echo ====================================================================
echo.
echo Check the log file for detailed results.
echo.
set /p view_logs="Open log folder? (y/N): "
if /i "%view_logs%"=="y" (
    explorer "%TEMP%"
)

:exit
echo.
echo Thank you for using the Enhanced VHDX Compression Tool!
pause
endlocal
exit /b 0

REM Error handling
:error
echo.
echo [ERROR] An error occurred during execution.
echo Check the log files in %TEMP% for details.
pause
exit /b 1