<#
.SYNOPSIS
    VHDX Compression Tool - Automated batch processing of VHDX files
    
.DESCRIPTION
    This script automatically discovers and compresses all VHDX files on the system.
    Designed for unattended batch execution with comprehensive logging and error handling.
    
    Features:
    - Automatic VHDX file discovery across all drives
    - Safe VM management (stop/compress/restart)
    - Multiple compression methods with fallback
    - Comprehensive logging and reporting
    - Parallel processing support
    - Built-in safety mechanisms

.PARAMETER ConfigFile
    Path to configuration file (default: .\config\settings.ini)

.PARAMETER LogPath
    Custom log file path (default: .\logs\compress_[timestamp].log)

.PARAMETER DryRun
    Preview mode - shows what would be done without making changes

.PARAMETER MinFileSizeGB
    Minimum file size in GB to process (default: 0.1)

.PARAMETER Parallel
    Enable parallel processing for multiple files

.PARAMETER MaxJobs
    Maximum number of parallel jobs (default: 2)

.PARAMETER IncludeNetwork
    Include network drives in scan

.PARAMETER IncludeRemovable
    Include removable drives in scan

.PARAMETER CreateBackup
    Create backup before compression

.PARAMETER Force
    Skip confirmation prompts (for automated execution)

.EXAMPLE
    .\Compress-VHDX.ps1
    
.EXAMPLE
    .\Compress-VHDX.ps1 -DryRun -Parallel
    
.EXAMPLE
    .\Compress-VHDX.ps1 -CreateBackup -Force -MinFileSizeGB 1.0

.NOTES
    Version: 4.0.2 - Write-Log Empty String Fix
    Author: Enhanced PowerShell VHDX Compression Tool
    Requires: PowerShell 5.1+, Administrator privileges
#>

[CmdletBinding(SupportsShouldProcess)]
param(
    [string]$ConfigFile = (Join-Path $PSScriptRoot "config\settings.ini"),
    [string]$LogPath = (Join-Path $PSScriptRoot "logs\compress_$(Get-Date -Format 'yyyyMMdd_HHmmss').log"),
    [switch]$DryRun,
    [double]$MinFileSizeGB = 0.1,
    [switch]$Parallel,
    [int]$MaxJobs = 2,
    [switch]$IncludeNetwork,
    [switch]$IncludeRemovable,
    [switch]$CreateBackup,
    [switch]$Force
)

#Requires -Version 5.1
#Requires -RunAsAdministrator

# Global configuration
$script:Config = @{
    StartTime = Get-Date
    LogPath = $LogPath
    DryRun = $DryRun
    Force = $Force
    Stats = @{
        FilesFound = 0
        FilesProcessed = 0
        FilesSucceeded = 0
        FilesFailed = 0
        FilesSkipped = 0
        TotalSizeBefore = 0L
        TotalSizeAfter = 0L
        Errors = [System.Collections.ArrayList]::new()
        ProcessedFiles = [System.Collections.ArrayList]::new()
    }
}

# Initialize logging
function Initialize-Logging {
    $logDir = Split-Path $script:Config.LogPath -Parent
    if (-not (Test-Path $logDir)) {
        New-Item -Path $logDir -ItemType Directory -Force | Out-Null
    }
    
    Write-Log "=== VHDX Compression Tool v4.0 Started ===" "INFO"
    Write-Log "Execution Mode: $(if ($DryRun) { 'DRY RUN' } else { 'LIVE' })" "INFO"
    Write-Log "Log File: $($script:Config.LogPath)" "INFO"
    Write-Log "Start Time: $($script:Config.StartTime)" "INFO"
}

# Enhanced logging function
function Write-Log {
    param(
        [Parameter(Mandatory)]
        [AllowEmptyString()]
        [string]$Message,
        
        [ValidateSet('DEBUG', 'INFO', 'WARN', 'ERROR', 'SUCCESS')]
        [string]$Level = 'INFO',
        
        [switch]$NoConsole
    )
    
    # Handle empty strings for blank lines
    if ([string]::IsNullOrEmpty($Message)) {
        $Message = " "
    }
    
    $timestamp = Get-Date -Format 'yyyy-MM-dd HH:mm:ss.fff'
    $logEntry = "[$timestamp] [$Level] $Message"
    
    # Console output with colors
    if (-not $NoConsole) {
        $color = switch ($Level) {
            'SUCCESS' { 'Green' }
            'WARN'    { 'Yellow' }
            'ERROR'   { 'Red' }
            'DEBUG'   { 'Cyan' }
            default   { 'White' }
        }
        Write-Host $logEntry -ForegroundColor $color
    }
    
    # File logging with error handling
    try {
        Add-Content -Path $script:Config.LogPath -Value $logEntry -Encoding UTF8 -ErrorAction Stop
        
        # Track errors for summary
        if ($Level -eq 'ERROR') {
            $script:Config.Stats.Errors.Add($Message) | Out-Null
        }
    }
    catch {
        Write-Warning "Failed to write to log file: $($_.Exception.Message)"
    }
}

# Load configuration from file
function Get-Configuration {
    $config = @{
        ExcludePaths = @('\$Recycle.Bin\', '\System Volume Information\', '\Windows\CSC\', '\ProgramData\Microsoft\Windows\Containers\')
        HandleExe = ''
        VMShutdownTimeout = 300
        RetryCount = 3
        RetryDelay = 5
    }
    
    if (Test-Path $ConfigFile) {
        try {
            Write-Log "Loading configuration from: $ConfigFile" "INFO"
            $configContent = Get-Content $ConfigFile -ErrorAction Stop
            
            foreach ($line in $configContent) {
                if ($line -match '^\s*([^=]+?)\s*=\s*(.+?)\s*$' -and -not $line.StartsWith('#')) {
                    $key = $matches[1].Trim()
                    $value = $matches[2].Trim()
                    
                    # Remove quotes if present
                    if ($value.StartsWith('"') -and $value.EndsWith('"')) {
                        $value = $value.Substring(1, $value.Length - 2)
                    }
                    
                    switch ($key) {
                        'ExcludePaths' { $config.ExcludePaths = $value -split ',' | ForEach-Object { $_.Trim() } }
                        'HandleExe' { $config.HandleExe = $value }
                        'VMShutdownTimeout' { $config.VMShutdownTimeout = [int]$value }
                        'RetryCount' { $config.RetryCount = [int]$value }
                        'RetryDelay' { $config.RetryDelay = [int]$value }
                        default { Write-Log "Unknown configuration key: $key" "WARN" }
                    }
                }
            }
            Write-Log "Configuration loaded successfully" "SUCCESS"
        }
        catch {
            Write-Log "Failed to load configuration file: $($_.Exception.Message)" "ERROR"
        }
    }
    else {
        Write-Log "Configuration file not found, using defaults: $ConfigFile" "WARN"
    }
    
    return $config
}

# System prerequisites validation
function Test-Prerequisites {
    Write-Log "Validating system prerequisites..." "INFO"
    
    # Check administrator privileges
    $isAdmin = ([Security.Principal.WindowsPrincipal][Security.Principal.WindowsIdentity]::GetCurrent()).IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)
    if (-not $isAdmin) {
        throw "Administrator privileges required. Please run as Administrator."
    }
    
    # Check PowerShell version
    Write-Log "PowerShell Version: $($PSVersionTable.PSVersion)" "INFO"
    
    # Check and import Hyper-V module
    try {
        if (Get-Module -ListAvailable -Name Hyper-V) {
            Import-Module Hyper-V -ErrorAction Stop
            Write-Log "Hyper-V module available" "SUCCESS"
            return $true
        }
        else {
            Write-Log "Hyper-V module not available - using DiskPart fallback" "WARN"
            return $false
        }
    }
    catch {
        Write-Log "Could not load Hyper-V module: $($_.Exception.Message)" "WARN"
        return $false
    }
}

# Discover VHDX files across the system
function Find-VhdxFiles {
    param(
        [string[]]$ExcludePaths
    )
    
    Write-Log "Starting VHDX file discovery..." "INFO"
    
    # Determine drives to scan
    $driveTypes = @()
    if ($IncludeNetwork) { $driveTypes += 4 }  # Network drives
    if ($IncludeRemovable) { $driveTypes += 5 }  # Removable drives
    $driveTypes += 3  # Always include Fixed drives
    
    Write-Log "Including drive types: $($driveTypes -join ', ') (3=Fixed, 4=Network, 5=Removable)" "DEBUG"
    
    $drives = Get-CimInstance -ClassName Win32_LogicalDisk | 
              Where-Object { $_.DriveType -in $driveTypes } |
              ForEach-Object { 
                  $drivePath = $_.DeviceID + '\'
                  Write-Log "Found drive: $($_.DeviceID) (Type: $($_.DriveType)) -> $drivePath" "DEBUG"
                  $drivePath
              }
    
    # Add specific WSL/UWP search paths for better coverage
    $additionalPaths = @()
    if ($env:USERPROFILE) {
        $wslPath = Join-Path $env:USERPROFILE "AppData\Local\Packages"
        if (Test-Path $wslPath) {
            $additionalPaths += $wslPath
            Write-Log "Added WSL/UWP search path: $wslPath" "DEBUG"
        }
    }
    
    # Combine drives and additional paths
    $searchPaths = @($drives) + $additionalPaths
    Write-Log "Scanning paths: $($searchPaths -join ', ')" "INFO"
    
    $allFiles = @()
    $totalPaths = $searchPaths.Count
    
    for ($i = 0; $i -lt $totalPaths; $i++) {
        $searchPath = $searchPaths[$i]
        Write-Progress -Activity "Discovering VHDX files" -Status "Scanning: $searchPath" -PercentComplete (($i / $totalPaths) * 100)
        
        Write-Log "Testing path accessibility: $searchPath" "DEBUG"
        if (-not (Test-Path $searchPath -PathType Container)) {
            Write-Log "Path not accessible: $searchPath" "WARN"
            continue
        }
        
        Write-Log "Path accessible: $searchPath - Starting scan..." "DEBUG"
        
        try {
            $files = Get-ChildItem -Path $searchPath -Filter "*.vhdx" -Recurse -File -ErrorAction SilentlyContinue |
                     Where-Object {
                         $filePath = $_.FullName
                         $shouldInclude = $true
                         
                         Write-Log "Evaluating file: $filePath" "DEBUG"
                         
                         # Check exclusion patterns
                         foreach ($pattern in $ExcludePaths) {
                             if ($filePath -like "*$pattern*") {
                                 Write-Log "Excluding: $filePath (matches pattern: $pattern)" "DEBUG"
                                 $shouldInclude = $false
                                 break
                             }
                         }
                         
                         # Check minimum file size
                         if ($shouldInclude -and $_.Length -lt ($MinFileSizeGB * 1GB)) {
                             Write-Log "Excluding: $filePath (size: $([math]::Round($_.Length / 1MB, 2)) MB < $($MinFileSizeGB * 1024) MB)" "DEBUG"
                             $shouldInclude = $false
                         }
                         
                         if ($shouldInclude) {
                             Write-Log "Including file: $filePath (size: $([math]::Round($_.Length / 1MB, 2)) MB)" "DEBUG"
                         }
                         
                         $shouldInclude
                     }
            
            $allFiles += $files
            Write-Log "Found $($files.Count) VHDX files in $searchPath" "INFO"
        }
        catch {
            Write-Log "Error scanning $searchPath : $($_.Exception.Message)" "ERROR"
            Write-Log "Stack trace: $($_.ScriptStackTrace)" "DEBUG"
        }
    }
    
    Write-Progress -Activity "Discovering VHDX files" -Completed
    
    $script:Config.Stats.FilesFound = $allFiles.Count
    
    if ($allFiles.Count -eq 0) {
        Write-Log "No VHDX files found matching criteria" "WARN"
    }
    else {
        $totalSizeGB = [math]::Round(($allFiles | Measure-Object -Property Length -Sum).Sum / 1GB, 2)
        Write-Log "Discovery complete: $($allFiles.Count) files found, total size: $totalSizeGB GB" "SUCCESS"
    }
    
    return $allFiles
}

# Check if VHDX file is in use
function Test-VhdxInUse {
    param(
        [Parameter(Mandatory)]
        [string]$FilePath
    )
    
    $result = @{
        IsLocked = $false
        VMs = @()
        CanProcess = $true
        LockReason = ''
    }
    
    # Test file accessibility
    try {
        $fileStream = [System.IO.File]::Open($FilePath, 'Open', 'ReadWrite', 'None')
        $fileStream.Close()
        $fileStream.Dispose()
    }
    catch [System.IO.IOException] {
        $result.IsLocked = $true
        $result.LockReason = "File is locked by another process"
    }
    catch {
        $result.IsLocked = $true
        $result.LockReason = $_.Exception.Message
    }
    
    # Check Hyper-V VMs
    if (Get-Module -Name Hyper-V -ListAvailable) {
        try {
            $vms = @(Get-VM -ErrorAction SilentlyContinue | Where-Object {
                ($_.HardDrives | Where-Object { $_.Path -eq $FilePath }) -or
                ($_.DVDDrives | Where-Object { $_.Path -eq $FilePath })
            })
            
            if ($vms) {
                $result.VMs = $vms
                $runningVMs = @($vms | Where-Object { $_.State -eq 'Running' })
                if ($runningVMs) {
                    $result.CanProcess = $false
                    $result.LockReason = "File is attached to running VM(s): $($runningVMs.Name -join ', ')"
                }
            }
        }
        catch {
            Write-Log "Error checking VM usage: $($_.Exception.Message)" "DEBUG"
        }
    }
    
    return $result
}

# Manage VM state (stop/start)
function Set-VMState {
    param(
        [Parameter(Mandatory)]
        [array]$VMs,
        
        [Parameter(Mandatory)]
        [ValidateSet('Stop', 'Start')]
        [string]$Action,
        
        [int]$TimeoutSeconds = 300
    )
    
    $results = @()
    
    foreach ($vm in $VMs) {
        $result = @{
            VMName = $vm.Name
            Success = $false
            Error = $null
            PreviousState = $vm.State
        }
        
        try {
            Write-Log "$Action VM: $($vm.Name) (Current state: $($vm.State))" "INFO"
            
            if ($script:Config.DryRun) {
                Write-Log "DRY RUN: Would $Action VM: $($vm.Name)" "INFO"
                $result.Success = $true
            }
            else {
                switch ($Action) {
                    'Stop' {
                        if ($vm.State -eq 'Running') {
                            Stop-VM -Name $vm.Name -Force:$false -ErrorAction Stop
                            
                            # Wait for shutdown with timeout
                            $timeout = (Get-Date).AddSeconds($TimeoutSeconds)
                            do {
                                Start-Sleep -Seconds 2
                                $currentVM = Get-VM -Name $vm.Name -ErrorAction Stop
                                if ((Get-Date) -gt $timeout) {
                                    Write-Log "Graceful shutdown timeout, forcing stop: $($vm.Name)" "WARN"
                                    Stop-VM -Name $vm.Name -Force -ErrorAction Stop
                                    break
                                }
                            } while ($currentVM.State -ne 'Off')
                            
                            Write-Log "Successfully stopped VM: $($vm.Name)" "SUCCESS"
                        }
                        $result.Success = $true
                    }
                    
                    'Start' {
                        if ($vm.State -eq 'Off') {
                            Start-VM -Name $vm.Name -ErrorAction Stop
                            Write-Log "Successfully started VM: $($vm.Name)" "SUCCESS"
                        }
                        $result.Success = $true
                    }
                }
            }
        }
        catch {
            $result.Error = $_.Exception.Message
            Write-Log "Failed to $Action VM $($vm.Name): $($_.Exception.Message)" "ERROR"
        }
        
        $results += $result
    }
    
    return $results
}

# Create backup of VHDX file
function New-VhdxBackup {
    param(
        [Parameter(Mandatory)]
        [string]$FilePath
    )
    
    if (-not $CreateBackup) {
        return @{ Success = $true; BackupPath = $null; Method = 'None' }
    }
    
    $fileName = [System.IO.Path]::GetFileNameWithoutExtension($FilePath)
    $directory = [System.IO.Path]::GetDirectoryName($FilePath)
    $extension = [System.IO.Path]::GetExtension($FilePath)
    $timestamp = Get-Date -Format "yyyyMMdd_HHmmss"
    $backupPath = Join-Path $directory "$fileName`_backup_$timestamp$extension"
    
    try {
        Write-Log "Creating backup: $FilePath -> $backupPath" "INFO"
        
        if ($script:Config.DryRun) {
            Write-Log "DRY RUN: Would create backup at: $backupPath" "INFO"
            return @{ Success = $true; BackupPath = $backupPath; Method = 'DryRun' }
        }
        
        # Try hardlink first (faster, space-efficient)
        $hardlinkResult = cmd /c "mklink /H `"$backupPath`" `"$FilePath`"" 2>&1
        if ($LASTEXITCODE -eq 0) {
            Write-Log "Created hardlink backup successfully" "SUCCESS"
            return @{ Success = $true; BackupPath = $backupPath; Method = 'HardLink' }
        }
        else {
            Write-Log "Hardlink creation failed: $hardlinkResult" "DEBUG"
        }
        
        # Fallback to copy
        Copy-Item -Path $FilePath -Destination $backupPath -ErrorAction Stop
        Write-Log "Created copy backup successfully" "SUCCESS"
        return @{ Success = $true; BackupPath = $backupPath; Method = 'Copy' }
    }
    catch {
        Write-Log "Backup creation failed: $($_.Exception.Message)" "ERROR"
        return @{ Success = $false; BackupPath = $null; Method = $null; Error = $_.Exception.Message }
    }
}

# Compress VHDX file using available methods
function Compress-VhdxFile {
    param(
        [Parameter(Mandatory)]
        [string]$FilePath
    )
    
    $result = @{
        Success = $false
        Method = 'None'
        SizeBefore = 0L
        SizeAfter = 0L
        SpaceSaved = 0L
        CompressionRatio = 0.0
        Duration = [TimeSpan]::Zero
        Error = $null
    }
    
    $startTime = Get-Date
    
    try {
        # Get initial file size
        $fileInfo = Get-Item $FilePath
        $result.SizeBefore = $fileInfo.Length
        $sizeMB = [math]::Round($fileInfo.Length / 1MB, 2)
        
        Write-Log "Starting compression: $FilePath ($sizeMB MB)" "INFO"
        
        if ($script:Config.DryRun) {
            Write-Log "DRY RUN: Would compress $FilePath" "INFO"
            $result.Success = $true
            $result.Method = 'DryRun'
            $result.SizeAfter = $result.SizeBefore
            return $result
        }
        
        # Method 1: Hyper-V PowerShell cmdlet
        if (Get-Command Optimize-VHD -ErrorAction SilentlyContinue) {
            try {
                Write-Log "Using Hyper-V Optimize-VHD cmdlet" "INFO"
                Optimize-VHD -Path $FilePath -Mode Full -ErrorAction Stop
                $result.Method = 'Hyper-V'
                $result.Success = $true
                Write-Log "Hyper-V compression completed successfully" "SUCCESS"
            }
            catch {
                Write-Log "Hyper-V method failed: $($_.Exception.Message)" "WARN"
            }
        }
        
        # Method 2: DiskPart fallback
        if (-not $result.Success) {
            Write-Log "Using DiskPart compression method" "INFO"
            $tempScript = Join-Path $env:TEMP "diskpart_$(Get-Random).txt"
            
            try {
                $diskPartScript = @"
select vdisk file="$FilePath"
attach vdisk readonly
compact vdisk
detach vdisk
exit
"@
                Set-Content -Path $tempScript -Value $diskPartScript -Encoding ASCII
                
                $diskPartOutput = cmd /c "diskpart /s `"$tempScript`"" 2>&1
                $outputText = $diskPartOutput -join "`n"
                
                if ($outputText -match "successfully|completed" -and $outputText -notmatch "error|failed") {
                    $result.Method = 'DiskPart'
                    $result.Success = $true
                    Write-Log "DiskPart compression completed successfully" "SUCCESS"
                }
                else {
                    throw "DiskPart failed: $outputText"
                }
            }
            finally {
                if (Test-Path $tempScript) {
                    Remove-Item $tempScript -Force -ErrorAction SilentlyContinue
                }
            }
        }
        
        # Calculate compression results
        if ($result.Success) {
            Start-Sleep -Seconds 1
            $newFileInfo = Get-Item $FilePath
            $result.SizeAfter = $newFileInfo.Length
            $result.SpaceSaved = $result.SizeBefore - $result.SizeAfter
            
            if ($result.SizeBefore -gt 0) {
                $result.CompressionRatio = [math]::Round((1 - ($result.SizeAfter / $result.SizeBefore)) * 100, 2)
            }
            
            $savedMB = [math]::Round($result.SpaceSaved / 1MB, 2)
            Write-Log "Compression successful! Saved: $savedMB MB ($($result.CompressionRatio)%)" "SUCCESS"
        }
    }
    catch {
        $result.Error = $_.Exception.Message
        Write-Log "Compression failed: $($_.Exception.Message)" "ERROR"
    }
    finally {
        $result.Duration = (Get-Date) - $startTime
    }
    
    return $result
}

# Process individual VHDX file
function Invoke-VhdxProcessing {
    param(
        [Parameter(Mandatory)]
        [System.IO.FileInfo]$File,
        
        [hashtable]$Config
    )
    
    $fileResult = @{
        FilePath = $File.FullName
        Success = $false
        Skipped = $false
        BackupCreated = $false
        BackupPath = $null
        CompressionResult = $null
        VMsManaged = @()
        Error = $null
        Duration = [TimeSpan]::Zero
    }
    
    $startTime = Get-Date
    
    try {
        Write-Log "Processing: $($File.FullName)" "INFO"
        $script:Config.Stats.FilesProcessed++
        
        # Check if file is in use
        $usageInfo = Test-VhdxInUse -FilePath $File.FullName
        
        if (-not $usageInfo.CanProcess -and -not $script:Config.Force) {
            Write-Log "Skipping file (in use): $($usageInfo.LockReason)" "WARN"
            $fileResult.Skipped = $true
            $script:Config.Stats.FilesSkipped++
            return $fileResult
        }
        
        # Stop VMs if necessary
        $stoppedVMs = @()
        if ($usageInfo.VMs) {
            $runningVMs = @($usageInfo.VMs | Where-Object { $_.State -eq 'Running' })
            if ($runningVMs) {
                Write-Log "Stopping $($runningVMs.Count) running VMs" "INFO"
                $stopResults = Set-VMState -VMs $runningVMs -Action 'Stop' -TimeoutSeconds $Config.VMShutdownTimeout
                $stoppedVMs = $stopResults | Where-Object { $_.Success }
                $fileResult.VMsManaged = $stopResults
                
                # Check if all VMs were stopped successfully
                if ($stopResults | Where-Object { -not $_.Success }) {
                    $failedStops = ($stopResults | Where-Object { -not $_.Success }).VMName -join ', '
                    throw "Failed to stop VMs: $failedStops"
                }
            }
        }
        
        # Create backup if requested
        $backupResult = New-VhdxBackup -FilePath $File.FullName
        if ($backupResult.Success) {
            $fileResult.BackupCreated = $true
            $fileResult.BackupPath = $backupResult.BackupPath
            if ($backupResult.Method -ne 'None' -and $backupResult.Method -ne 'DryRun') {
                Write-Log "Backup created: $($backupResult.BackupPath)" "SUCCESS"
            }
        }
        
        # Compress the file
        $compressionResult = Compress-VhdxFile -FilePath $File.FullName
        $fileResult.CompressionResult = $compressionResult
        
        if ($compressionResult.Success) {
            $fileResult.Success = $true
            $script:Config.Stats.FilesSucceeded++
            $script:Config.Stats.TotalSizeBefore += $compressionResult.SizeBefore
            $script:Config.Stats.TotalSizeAfter += $compressionResult.SizeAfter
            
            # Add to processed files tracking
            $script:Config.Stats.ProcessedFiles.Add(@{
                Path = $File.FullName
                SizeBefore = $compressionResult.SizeBefore
                SizeAfter = $compressionResult.SizeAfter
                SpaceSaved = $compressionResult.SpaceSaved
                CompressionRatio = $compressionResult.CompressionRatio
                Method = $compressionResult.Method
                Duration = $compressionResult.Duration
                Timestamp = Get-Date
            }) | Out-Null
        }
        else {
            $script:Config.Stats.FilesFailed++
            throw "Compression failed: $($compressionResult.Error)"
        }
        
        # Restart VMs
        if ($stoppedVMs -and -not $script:Config.DryRun) {
            Write-Log "Restarting $($stoppedVMs.Count) VMs" "INFO"
            $restartVMs = $stoppedVMs | ForEach-Object {
                @{ Name = $_.VMName; State = 'Off' }  # Simplified VM object for restart
            }
            $restartResults = Set-VMState -VMs $restartVMs -Action 'Start'
            
            $failedRestarts = $restartResults | Where-Object { -not $_.Success }
            if ($failedRestarts) {
                $failedNames = ($failedRestarts).VMName -join ', '
                Write-Log "Warning: Failed to restart VMs: $failedNames" "WARN"
            }
        }
        
        Write-Log "Successfully processed: $($File.FullName)" "SUCCESS"
    }
    catch {
        $fileResult.Error = $_.Exception.Message
        Write-Log "Processing failed for $($File.FullName): $($_.Exception.Message)" "ERROR"
        $script:Config.Stats.FilesFailed++
        
        # Emergency VM restart attempt
        if ($stoppedVMs -and -not $script:Config.DryRun) {
            try {
                Write-Log "Emergency restart of VMs after failure..." "WARN"
                $emergencyVMs = $stoppedVMs | ForEach-Object {
                    @{ Name = $_.VMName; State = 'Off' }
                }
                Set-VMState -VMs $emergencyVMs -Action 'Start' | Out-Null
            }
            catch {
                Write-Log "Emergency VM restart also failed: $($_.Exception.Message)" "ERROR"
            }
        }
    }
    finally {
        $fileResult.Duration = (Get-Date) - $startTime
    }
    
    return $fileResult
}

# Generate final execution report
function Write-ExecutionReport {
    $duration = (Get-Date) - $script:Config.StartTime
    $stats = $script:Config.Stats
    
    $totalSpaceSaved = $stats.TotalSizeBefore - $stats.TotalSizeAfter
    $overallRatio = if ($stats.TotalSizeBefore -gt 0) {
        [math]::Round((1 - ($stats.TotalSizeAfter / $stats.TotalSizeBefore)) * 100, 2)
    } else { 0 }
    
    Write-Log "================================================================" "INFO"
    Write-Log "                    EXECUTION SUMMARY" "INFO"
    Write-Log "================================================================" "INFO"
    Write-Log "Execution Time: $($duration.ToString('hh\:mm\:ss'))" "INFO"
    Write-Log "Mode: $(if ($script:Config.DryRun) { 'DRY RUN' } else { 'LIVE EXECUTION' })" "INFO"
    Write-Log "" "INFO"
    Write-Log "FILES SUMMARY:" "INFO"
    Write-Log "  Found: $($stats.FilesFound)" "INFO"
    Write-Log "  Processed: $($stats.FilesProcessed)" "INFO"
    Write-Log "  Succeeded: $($stats.FilesSucceeded)" "$(if ($stats.FilesSucceeded -gt 0) { 'SUCCESS' } else { 'INFO' })"
    Write-Log "  Failed: $($stats.FilesFailed)" "$(if ($stats.FilesFailed -gt 0) { 'ERROR' } else { 'INFO' })"
    Write-Log "  Skipped: $($stats.FilesSkipped)" "INFO"
    
    if ($stats.TotalSizeBefore -gt 0 -and -not $script:Config.DryRun) {
        Write-Log "" "INFO"
        Write-Log "COMPRESSION RESULTS:" "INFO"
        Write-Log "  Size Before: $([math]::Round($stats.TotalSizeBefore / 1GB, 2)) GB" "INFO"
        Write-Log "  Size After: $([math]::Round($stats.TotalSizeAfter / 1GB, 2)) GB" "INFO"
        Write-Log "  Space Saved: $([math]::Round($totalSpaceSaved / 1GB, 2)) GB" "SUCCESS"
        Write-Log "  Compression Ratio: $overallRatio%" "SUCCESS"
    }
    
    if ($stats.Errors.Count -gt 0) {
        Write-Log "" "INFO"
        Write-Log "ERRORS ENCOUNTERED ($($stats.Errors.Count)):" "ERROR"
        $stats.Errors | ForEach-Object { Write-Log "  - $_" "ERROR" }
    }
    
    if ($stats.ProcessedFiles.Count -gt 0 -and -not $script:Config.DryRun) {
        Write-Log "" "INFO"
        Write-Log "DETAILED RESULTS:" "INFO"
        foreach ($file in $stats.ProcessedFiles) {
            $savedMB = [math]::Round($file.SpaceSaved / 1MB, 2)
            Write-Log "  $(Split-Path $file.Path -Leaf): $savedMB MB saved ($($file.CompressionRatio)%) - $($file.Method)" "SUCCESS"
        }
    }
    
    Write-Log "================================================================" "INFO"
    Write-Log "Execution completed at: $(Get-Date)" "INFO"
    Write-Log "Log file saved to: $($script:Config.LogPath)" "INFO"
    Write-Log "================================================================" "INFO"
}

# Main execution function
function Start-VhdxCompression {
    try {
        # Initialize
        Initialize-Logging
        $hyperVAvailable = Test-Prerequisites
        $config = Get-Configuration
        
        Write-Log "Starting VHDX compression process..." "INFO"
        Write-Log "Configuration loaded: $(if ($hyperVAvailable) { 'Hyper-V available' } else { 'DiskPart only' })" "INFO"
        
        # Discover VHDX files
        $vhdxFiles = Find-VhdxFiles -ExcludePaths $config.ExcludePaths
        
        if ($vhdxFiles.Count -eq 0) {
            Write-Log "No VHDX files found to process. Exiting." "WARN"
            return
        }
        
        if (-not $Force -and -not $DryRun) {
            Write-Host ""
            Write-Host "Found $($vhdxFiles.Count) VHDX files to process." -ForegroundColor Yellow
            Write-Host "This operation will:" -ForegroundColor Yellow
            Write-Host "  - Stop running VMs if necessary" -ForegroundColor Yellow
            Write-Host "  - Compress VHDX files" -ForegroundColor Yellow
            Write-Host "  - Restart VMs after compression" -ForegroundColor Yellow
            if ($CreateBackup) {
                Write-Host "  - Create backups before compression" -ForegroundColor Yellow
            }
            Write-Host ""
            $confirm = Read-Host "Continue? (y/N)"
            if ($confirm -notmatch '^[Yy]') {
                Write-Log "Operation cancelled by user." "WARN"
                return
            }
        }
        
        Write-Log "Processing $($vhdxFiles.Count) VHDX files..." "INFO"
        
        # Process files
        if ($Parallel -and $vhdxFiles.Count -gt 1) {
            Write-Log "Using parallel processing with maximum $MaxJobs jobs" "INFO"
            
            # Process in batches to control resource usage
            for ($i = 0; $i -lt $vhdxFiles.Count; $i += $MaxJobs) {
                $batch = $vhdxFiles[$i..([math]::Min($i + $MaxJobs - 1, $vhdxFiles.Count - 1))]
                Write-Log "Processing batch $([math]::Floor($i / $MaxJobs) + 1) with $($batch.Count) files" "INFO"
                
                $jobs = @()
                foreach ($file in $batch) {
                    $jobs += Start-Job -ScriptBlock {
                        param($FilePath, $ConfigData, $Functions)
                        
                        # Load functions in job context
                        . ([ScriptBlock]::Create($Functions))
                        
                        # Process the file
                        $fileInfo = Get-Item $FilePath
                        Invoke-VhdxProcessing -File $fileInfo -Config $ConfigData
                    } -ArgumentList $file.FullName, $config, (Get-Content $PSCommandPath -Raw)
                }
                
                # Wait for batch completion
                $results = $jobs | Wait-Job | Receive-Job
                $jobs | Remove-Job
                
                foreach ($result in $results) {
                    if ($result.Success) {
                        Write-Log "Parallel job completed: $(Split-Path $result.FilePath -Leaf)" "SUCCESS"
                    }
                    elseif ($result.Skipped) {
                        Write-Log "Parallel job skipped: $(Split-Path $result.FilePath -Leaf)" "WARN"
                    }
                    else {
                        Write-Log "Parallel job failed: $(Split-Path $result.FilePath -Leaf) - $($result.Error)" "ERROR"
                    }
                }
            }
        }
        else {
            # Sequential processing
            for ($i = 0; $i -lt $vhdxFiles.Count; $i++) {
                $file = $vhdxFiles[$i]
                $progress = [math]::Round(($i / $vhdxFiles.Count) * 100, 1)
                
                Write-Log "Processing file $($i + 1)/$($vhdxFiles.Count) ($progress%): $(Split-Path $file.FullName -Leaf)" "INFO"
                
                $result = Invoke-VhdxProcessing -File $file -Config $config
                
                if ($result.Success) {
                    Write-Log "File completed successfully: $(Split-Path $file.FullName -Leaf)" "SUCCESS"
                }
                elseif ($result.Skipped) {
                    Write-Log "File skipped: $(Split-Path $file.FullName -Leaf)" "WARN"
                }
                else {
                    Write-Log "File failed: $(Split-Path $file.FullName -Leaf) - $($result.Error)" "ERROR"
                }
            }
        }
        
        # Generate final report
        Write-ExecutionReport
        
        Write-Log "VHDX compression process completed!" "SUCCESS"
    }
    catch {
        Write-Log "Critical error in main execution: $($_.Exception.Message)" "ERROR"
        Write-Log "Stack trace: $($_.ScriptStackTrace)" "DEBUG"
        throw
    }
}

# Script entry point - only run if not being dot-sourced
if ($MyInvocation.InvocationName -ne '.') {
    try {
        Start-VhdxCompression
        exit 0
    }
    catch {
        Write-Error "Execution failed: $($_.Exception.Message)"
        exit 1
    }
}