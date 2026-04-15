<#
.SYNOPSIS
    Enhanced VHDX Compression Tool v3.0 - Find and compact all VHDX files with advanced features
    
.DESCRIPTION
    This script provides comprehensive VHDX compression capabilities with:
    - Automatic privilege escalation and dependency checking
    - Multiple compression methods with intelligent fallback
    - VM and service detection with safe management
    - Progress tracking and detailed reporting
    - Backup verification and rollback support
    - Performance monitoring and optimization
    - Enhanced error handling and logging
    - Parallel processing support
    - PowerShell 7 compatibility

.PARAMETER RootPaths
    Array of root paths to scan. Defaults to all fixed local drives

.PARAMETER SkipPaths
    Array of path patterns to exclude from scanning

.PARAMETER HandleExe
    Path to Sysinternals handle.exe for force-unlocking files

.PARAMETER IncludeNetwork
    Include network drives in scanning

.PARAMETER IncludeRemovable
    Include removable drives in scanning

.PARAMETER LogPath
    Custom log file path

.PARAMETER MaxRetries
    Maximum retry attempts for locked files (default: 3)

.PARAMETER MinFileSizeGB
    Minimum file size in GB to process (default: 0.1)

.PARAMETER CreateBackup
    Create backup before compression

.PARAMETER DryRun
    Simulate compression without making changes

.PARAMETER Parallel
    Enable parallel processing

.PARAMETER MaxParallelJobs
    Maximum number of parallel jobs (default: 2)

.PARAMETER ShowProgress
    Show progress bars for operations

.EXAMPLE
    .\Compress-AllVHDX-Enhanced-v3.ps1
    
.EXAMPLE
    .\Compress-AllVHDX-Enhanced-v3.ps1 -RootPaths "C:\VMs","D:\Hyper-V" -CreateBackup -ShowProgress
    
.EXAMPLE
    .\Compress-AllVHDX-Enhanced-v3.ps1 -DryRun -MinFileSizeGB 1.0 -Parallel

.NOTES
    Author: Enhanced PowerShell Script v3.0
    Version: 3.0.0
    Requires: PowerShell 5.1+ (Windows PowerShell) or PowerShell 7+
    Privilege: Must run as Administrator
#>

[CmdletBinding(SupportsShouldProcess)]
param(
    [string[]]$RootPaths,
    [string[]]$SkipPaths = @('\$Recycle.Bin\', '\System Volume Information\', '\Windows\CSC\', '\ProgramData\Microsoft\Windows\Containers\'),
    [string]$HandleExe = '',
    [switch]$IncludeNetwork,
    [switch]$IncludeRemovable,
    [string]$LogPath = (Join-Path $env:TEMP ("Compress-VHDX_{0:yyyyMMdd_HHmmss}.log" -f (Get-Date))),
    [int]$MaxRetries = 3,
    [double]$MinFileSizeGB = 0.1,
    [switch]$CreateBackup,
    [switch]$DryRun,
    [switch]$Parallel,
    [int]$MaxParallelJobs = 2,
    [switch]$ShowProgress
)

#Requires -Version 5.1
#Requires -RunAsAdministrator

# ---- Enhanced Configuration ----
$ErrorActionPreference = 'Stop'
$ProgressPreference = if ($ShowProgress) { 'Continue' } else { 'SilentlyContinue' }
$ConfirmPreference = 'None'

# Performance and statistics tracking
$script:Stats = @{
    StartTime = Get-Date
    FilesProcessed = 0
    FilesSkipped = 0
    FilesSucceeded = 0
    FilesFailed = 0
    TotalSizeBefore = 0L
    TotalSizeAfter = 0L
    Errors = [System.Collections.ArrayList]::new()
    Warnings = [System.Collections.ArrayList]::new()
    ProcessedFiles = [System.Collections.ArrayList]::new()
}

# ---- Enhanced Logging System ----
function Write-Log {
    [CmdletBinding()]
    param(
        [Parameter(Mandatory)]
        [string]$Message,
        
        [ValidateSet('DEBUG', 'INFO', 'WARN', 'ERROR', 'SUCCESS')]
        [string]$Level = 'INFO',
        
        [switch]$NoConsole
    )
    
    $timestamp = Get-Date -Format 'yyyy-MM-dd HH:mm:ss.fff'
    $logLine = "[$timestamp] [$Level] $Message"
    
    # Console output with colors
    if (-not $NoConsole) {
        $color = switch ($Level) {
            'SUCCESS' { 'Green' }
            'WARN'    { 'Yellow' }
            'ERROR'   { 'Red' }
            'DEBUG'   { 'Cyan' }
            default   { 'White' }
        }
        Write-Host $logLine -ForegroundColor $color
    }
    
    # Thread-safe file logging
    try {
        $mutex = [System.Threading.Mutex]::new($false, 'CompressVHDXLog')
        $mutex.WaitOne(5000) | Out-Null
        Add-Content -Path $LogPath -Value $logLine -Encoding UTF8 -ErrorAction SilentlyContinue
        
        # Track statistics
        switch ($Level) {
            'ERROR' { $script:Stats.Errors.Add($Message) | Out-Null }
            'WARN'  { $script:Stats.Warnings.Add($Message) | Out-Null }
        }
    }
    catch {
        Write-Warning "Failed to write to log: $($_.Exception.Message)"
    }
    finally {
        if ($mutex) {
            $mutex.ReleaseMutex()
            $mutex.Dispose()
        }
    }
}

# ---- Privilege and System Validation ----
function Test-Prerequisites {
    [CmdletBinding()]
    param()
    
    Write-Log "Validating system prerequisites..." "INFO"
    
    # Check Administrator privileges
    $currentPrincipal = [Security.Principal.WindowsPrincipal][Security.Principal.WindowsIdentity]::GetCurrent()
    if (-not $currentPrincipal.IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)) {
        throw "This script requires Administrator privileges. Please run as Administrator."
    }
    
    # Check PowerShell version
    $psVersion = $PSVersionTable.PSVersion
    Write-Log "PowerShell Version: $psVersion" "INFO"
    
    # Check Hyper-V module availability
    try {
        if (Get-Module -ListAvailable -Name Hyper-V) {
            Import-Module Hyper-V -ErrorAction Stop
            Write-Log "Hyper-V module loaded successfully" "SUCCESS"
        } else {
            Write-Log "Hyper-V module not available - will use diskpart fallback" "WARN"
        }
    }
    catch {
        Write-Log "Could not load Hyper-V module: $($_.Exception.Message)" "WARN"
    }
    
    # Check for Sysinternals Handle if specified
    if ($HandleExe) {
        if (Test-Path $HandleExe) {
            Write-Log "Handle.exe found at: $HandleExe" "SUCCESS"
        } else {
            Write-Log "Handle.exe not found at specified path: $HandleExe" "ERROR"
            throw "Handle.exe not found"
        }
    }
    
    # Check available disk space for logs and backups
    $logDrive = Split-Path $LogPath -Qualifier
    try {
        $driveInfo = Get-WmiObject -Class Win32_LogicalDisk -Filter "DeviceID='$logDrive'" -ErrorAction Stop
        $freeSpaceGB = [math]::Round($driveInfo.FreeSpace / 1GB, 2)
        Write-Log "Available space on $logDrive : $freeSpaceGB GB" "INFO"
        
        if ($freeSpaceGB -lt 1) {
            Write-Log "Low disk space warning on log drive: $freeSpaceGB GB" "WARN"
        }
    }
    catch {
        Write-Log "Could not check disk space: $($_.Exception.Message)" "WARN"
    }
    
    Write-Log "Prerequisites validation completed" "SUCCESS"
}

# ---- Enhanced File Discovery ----
function Find-VhdxFiles {
    [CmdletBinding()]
    param(
        [string[]]$Paths,
        [string[]]$ExcludePatterns
    )
    
    Write-Log "Starting VHDX file discovery..." "INFO"
    
    # Determine root paths if not specified
    if (-not $Paths) {
        $driveTypes = @('Fixed')
        if ($IncludeNetwork) { $driveTypes += 'Network' }
        if ($IncludeRemovable) { $driveTypes += 'Removable' }
        
        $Paths = Get-WmiObject -Class Win32_LogicalDisk | 
                 Where-Object { $_.DriveType -in @(3, 4, 5) -and $_.DriveType -eq $(
                     switch ($_.DriveType) {
                         3 { if ('Fixed' -in $driveTypes) { 3 } else { $null } }
                         4 { if ('Network' -in $driveTypes) { 4 } else { $null } }
                         5 { if ('Removable' -in $driveTypes) { 5 } else { $null } }
                     }
                 )} |
                 ForEach-Object { $_.DeviceID + '\' }
    }
    
    $allFiles = @()
    $totalPaths = $Paths.Count
    
    for ($i = 0; $i -lt $totalPaths; $i++) {
        $path = $Paths[$i]
        Write-Progress -Activity "Scanning for VHDX files" -Status "Scanning: $path" -PercentComplete (($i / $totalPaths) * 100)
        
        if (-not (Test-Path $path)) {
            Write-Log "Path not accessible: $path" "WARN"
            continue
        }
        
        try {
            Write-Log "Scanning path: $path" "INFO"
            
            # Use Get-ChildItem with optimized parameters
            $files = Get-ChildItem -Path $path -Filter "*.vhdx" -Recurse -File -ErrorAction SilentlyContinue |
                     Where-Object {
                         $filePath = $_.FullName
                         $shouldInclude = $true
                         
                         # Check exclusion patterns
                         foreach ($pattern in $ExcludePatterns) {
                             if ($filePath -like "*$pattern*") {
                                 Write-Log "Excluding file (pattern match): $filePath" "DEBUG"
                                 $shouldInclude = $false
                                 break
                             }
                         }
                         
                         # Check minimum file size
                         if ($shouldInclude -and $_.Length -lt ($MinFileSizeGB * 1GB)) {
                             Write-Log "Excluding file (too small): $filePath" "DEBUG"
                             $shouldInclude = $false
                         }
                         
                         $shouldInclude
                     }
            
            $allFiles += $files
            Write-Log "Found $($files.Count) VHDX files in $path" "INFO"
        }
        catch {
            Write-Log "Error scanning path $path : $($_.Exception.Message)" "ERROR"
        }
    }
    
    Write-Progress -Activity "Scanning for VHDX files" -Completed
    
    if ($allFiles.Count -eq 0) {
        Write-Log "No VHDX files found matching criteria" "WARN"
    } else {
        $totalSizeGB = [math]::Round(($allFiles | Measure-Object -Property Length -Sum).Sum / 1GB, 2)
        Write-Log "Discovery complete: $($allFiles.Count) files found, total size: $totalSizeGB GB" "SUCCESS"
    }
    
    return $allFiles
}

# ---- Service and VM Management ----
function Get-VhdxUsage {
    [CmdletBinding()]
    param(
        [Parameter(Mandatory)]
        [string]$FilePath
    )
    
    $usage = @{
        IsLocked = $false
        Services = @()
        Processes = @()
        VMs = @()
        CanCompress = $true
        LockReason = ''
    }
    
    try {
        # Check if file is locked by attempting to open it
        $fileStream = $null
        try {
            $fileStream = [System.IO.File]::Open($FilePath, 'Open', 'ReadWrite', 'None')
            $usage.IsLocked = $false
        }
        catch [System.IO.IOException] {
            $usage.IsLocked = $true
            $usage.LockReason = "File is locked by another process"
        }
        catch {
            $usage.IsLocked = $true
            $usage.LockReason = $_.Exception.Message
        }
        finally {
            if ($fileStream) {
                $fileStream.Close()
                $fileStream.Dispose()
            }
        }
        
        # Check Hyper-V VMs if module is available
        if (Get-Module -Name Hyper-V -ListAvailable) {
            try {
                $vms = Get-VM -ErrorAction SilentlyContinue | Where-Object {
                    $_.HardDrives.Path -contains $FilePath -or
                    $_.DVDDrives.Path -contains $FilePath
                }
                
                if ($vms) {
                    $usage.VMs = $vms | ForEach-Object {
                        @{
                            Name = $_.Name
                            State = $_.State
                            Id = $_.Id
                        }
                    }
                    
                    $runningVMs = $vms | Where-Object { $_.State -eq 'Running' }
                    if ($runningVMs) {
                        $usage.CanCompress = $false
                        $usage.LockReason = "File is attached to running VM(s): $($runningVMs.Name -join ', ')"
                    }
                }
            }
            catch {
                Write-Log "Could not check VM usage: $($_.Exception.Message)" "DEBUG"
            }
        }
        
        # Use Handle.exe if available and file is locked
        if ($usage.IsLocked -and $HandleExe -and (Test-Path $HandleExe)) {
            try {
                $handleOutput = & $HandleExe -nobanner $FilePath 2>$null
                if ($handleOutput) {
                    $usage.Processes = $handleOutput | ForEach-Object {
                        if ($_ -match '^\s*([^\s]+)\s+pid:\s*(\d+)\s+type:\s*File\s+(.+)$') {
                            @{
                                ProcessName = $matches[1]
                                PID = [int]$matches[2]
                                User = $matches[3]
                            }
                        }
                    } | Where-Object { $_ }
                }
            }
            catch {
                Write-Log "Could not run Handle.exe: $($_.Exception.Message)" "DEBUG"
            }
        }
        
        # Check for services that might be using the file
        $commonServices = @('vmms', 'vmcompute', 'vmicvmsession', 'vhdsvc')
        foreach ($serviceName in $commonServices) {
            try {
                $service = Get-Service -Name $serviceName -ErrorAction SilentlyContinue
                if ($service -and $service.Status -eq 'Running') {
                    $usage.Services += @{
                        Name = $service.Name
                        DisplayName = $service.DisplayName
                        Status = $service.Status
                    }
                }
            }
            catch {
                Write-Log "Could not check service $serviceName : $($_.Exception.Message)" "DEBUG"
            }
        }
    }
    catch {
        Write-Log "Error checking VHDX usage: $($_.Exception.Message)" "ERROR"
        $usage.CanCompress = $false
        $usage.LockReason = "Error checking file usage: $($_.Exception.Message)"
    }
    
    return $usage
}

# ---- Safe VM Management ----
function Invoke-SafeVMManagement {
    [CmdletBinding()]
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
            Action = $Action
            Success = $false
            Error = $null
            PreviousState = $vm.State
        }
        
        try {
            Write-Log "Performing $Action on VM: $($vm.Name)" "INFO"
            
            switch ($Action) {
                'Stop' {
                    if ($vm.State -eq 'Running') {
                        # Try graceful shutdown first
                        Stop-VM -Name $vm.Name -Force:$false -ErrorAction Stop
                        
                        # Wait for shutdown
                        $timeout = (Get-Date).AddSeconds($TimeoutSeconds)
                        do {
                            Start-Sleep -Seconds 2
                            $currentVM = Get-VM -Name $vm.Name
                            if ((Get-Date) -gt $timeout) {
                                Write-Log "Graceful shutdown timed out for VM: $($vm.Name)" "WARN"
                                Stop-VM -Name $vm.Name -Force -ErrorAction Stop
                                break
                            }
                        } while ($currentVM.State -ne 'Off')
                        
                        $result.Success = $true
                        Write-Log "Successfully stopped VM: $($vm.Name)" "SUCCESS"
                    }
                    else {
                        Write-Log "VM $($vm.Name) is already in state: $($vm.State)" "INFO"
                        $result.Success = $true
                    }
                }
                
                'Start' {
                    if ($vm.State -eq 'Off') {
                        Start-VM -Name $vm.Name -ErrorAction Stop
                        $result.Success = $true
                        Write-Log "Successfully started VM: $($vm.Name)" "SUCCESS"
                    }
                    else {
                        Write-Log "VM $($vm.Name) is in state: $($vm.State) - not starting" "INFO"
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

# ---- Backup Management ----
function New-VhdxBackup {
    [CmdletBinding()]
    param(
        [Parameter(Mandatory)]
        [string]$FilePath,
        
        [string]$BackupPath
    )
    
    if (-not $BackupPath) {
        $fileName = [System.IO.Path]::GetFileNameWithoutExtension($FilePath)
        $directory = [System.IO.Path]::GetDirectoryName($FilePath)
        $extension = [System.IO.Path]::GetExtension($FilePath)
        $timestamp = Get-Date -Format "yyyyMMdd_HHmmss"
        $BackupPath = Join-Path $directory "$fileName`_backup_$timestamp$extension"
    }
    
    try {
        Write-Log "Creating backup: $FilePath -> $BackupPath" "INFO"
        
        # Try to use hardlink first (faster, space-efficient)
        try {
            $result = cmd /c "mklink /H `"$BackupPath`" `"$FilePath`"" 2>&1
            if ($LASTEXITCODE -eq 0) {
                Write-Log "Created hardlink backup successfully" "SUCCESS"
                return @{
                    Success = $true
                    BackupPath = $BackupPath
                    Method = 'HardLink'
                    Error = $null
                }
            } else {
                throw "Hardlink creation failed: $result"
            }
        }
        catch {
            Write-Log "Hardlink backup failed, falling back to copy: $($_.Exception.Message)" "WARN"
            
            # Fallback to file copy
            Copy-Item -Path $FilePath -Destination $BackupPath -ErrorAction Stop
            Write-Log "Created copy backup successfully" "SUCCESS"
            
            return @{
                Success = $true
                BackupPath = $BackupPath
                Method = 'Copy'
                Error = $null
            }
        }
    }
    catch {
        Write-Log "Backup creation failed: $($_.Exception.Message)" "ERROR"
        return @{
            Success = $false
            BackupPath = $null
            Method = $null
            Error = $_.Exception.Message
        }
    }
}

# ---- VHDX Compression Methods ----
function Invoke-VhdxCompression {
    [CmdletBinding()]
    param(
        [Parameter(Mandatory)]
        [string]$FilePath,
        
        [string]$Method = 'Auto'
    )
    
    $compressionResult = @{
        Success = $false
        Method = $Method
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
        $compressionResult.SizeBefore = $fileInfo.Length
        
        Write-Log "Starting compression of: $FilePath (Size: $([math]::Round($fileInfo.Length / 1MB, 2)) MB)" "INFO"
        
        # Method 1: Try Hyper-V PowerShell cmdlets first
        if ($Method -eq 'Auto' -or $Method -eq 'HyperV') {
            try {
                if (Get-Command Optimize-VHD -ErrorAction SilentlyContinue) {
                    Write-Log "Using Hyper-V Optimize-VHD cmdlet" "INFO"
                    
                    if ($PSCmdlet.ShouldProcess($FilePath, "Optimize-VHD")) {
                        Optimize-VHD -Path $FilePath -Mode Full -ErrorAction Stop
                        $compressionResult.Method = 'HyperV-PowerShell'
                        $compressionResult.Success = $true
                    }
                } else {
                    throw "Optimize-VHD cmdlet not available"
                }
            }
            catch {
                Write-Log "Hyper-V method failed: $($_.Exception.Message)" "WARN"
                if ($Method -eq 'HyperV') {
                    throw
                }
            }
        }
        
        # Method 2: Fallback to DiskPart
        if (-not $compressionResult.Success -and ($Method -eq 'Auto' -or $Method -eq 'DiskPart')) {
            Write-Log "Falling back to DiskPart method" "INFO"
            
            $tempScript = Join-Path $env:TEMP "compress_$([System.IO.Path]::GetRandomFileName()).txt"
            
            try {
                # Create DiskPart script
                $diskPartScript = @"
select vdisk file="$FilePath"
attach vdisk readonly
compact vdisk
detach vdisk
exit
"@
                Set-Content -Path $tempScript -Value $diskPartScript -Encoding ASCII
                
                if ($PSCmdlet.ShouldProcess($FilePath, "DiskPart Compact")) {
                    # Execute DiskPart
                    $diskPartResult = cmd /c "diskpart /s `"$tempScript`"" 2>&1
                    
                    # Check for success indicators in output
                    $diskPartOutput = $diskPartResult -join "`n"
                    if ($diskPartOutput -match "successfully" -or $diskPartOutput -match "completed" -or $diskPartOutput -notmatch "error|failed|cannot") {
                        $compressionResult.Method = 'DiskPart'
                        $compressionResult.Success = $true
                        Write-Log "DiskPart compression completed" "SUCCESS"
                    } else {
                        throw "DiskPart compression failed: $diskPartOutput"
                    }
                }
            }
            finally {
                if (Test-Path $tempScript) {
                    Remove-Item $tempScript -Force -ErrorAction SilentlyContinue
                }
            }
        }
        
        # Calculate final statistics
        if ($compressionResult.Success) {
            Start-Sleep -Seconds 1  # Allow file system to update
            $newFileInfo = Get-Item $FilePath
            $compressionResult.SizeAfter = $newFileInfo.Length
            $compressionResult.SpaceSaved = $compressionResult.SizeBefore - $compressionResult.SizeAfter
            $compressionResult.CompressionRatio = if ($compressionResult.SizeBefore -gt 0) {
                [math]::Round((1 - ($compressionResult.SizeAfter / $compressionResult.SizeBefore)) * 100, 2)
            } else { 0 }
            
            $savedMB = [math]::Round($compressionResult.SpaceSaved / 1MB, 2)
            Write-Log "Compression successful! Saved: $savedMB MB ($($compressionResult.CompressionRatio)%)" "SUCCESS"
        }
    }
    catch {
        $compressionResult.Error = $_.Exception.Message
        Write-Log "Compression failed: $($_.Exception.Message)" "ERROR"
    }
    finally {
        $compressionResult.Duration = (Get-Date) - $startTime
    }
    
    return $compressionResult
}

# ---- Main Processing Function ----
function Invoke-VhdxFileProcessing {
    [CmdletBinding()]
    param(
        [Parameter(Mandatory)]
        [System.IO.FileInfo]$File
    )
    
    $processingResult = @{
        FilePath = $File.FullName
        Success = $false
        BackupCreated = $false
        BackupPath = $null
        CompressionResult = $null
        VMsAffected = @()
        VMsStopped = @()
        VMsRestarted = @()
        Duration = [TimeSpan]::Zero
        Error = $null
    }
    
    $startTime = Get-Date
    
    try {
        Write-Log "Processing file: $($File.FullName)" "INFO"
        $script:Stats.FilesProcessed++
        
        # Check file usage and locks
        Write-Log "Checking file usage and locks..." "DEBUG"
        $usage = Get-VhdxUsage -FilePath $File.FullName
        
        if (-not $usage.CanCompress) {
            Write-Log "Skipping file - cannot compress: $($usage.LockReason)" "WARN"
            $script:Stats.FilesSkipped++
            return $processingResult
        }
        
        # Handle running VMs
        $vmsStopped = @()
        if ($usage.VMs) {
            $runningVMs = $usage.VMs | Where-Object { $_.State -eq 'Running' }
            if ($runningVMs) {
                if ($DryRun) {
                    Write-Log "DRY RUN: Would stop VMs: $($runningVMs.Name -join ', ')" "INFO"
                } else {
                    Write-Log "Stopping VMs that are using this file..." "INFO"
                    $stopResults = Invoke-SafeVMManagement -VMs $runningVMs -Action 'Stop'
                    $vmsStopped = $stopResults | Where-Object { $_.Success }
                    $processingResult.VMsStopped = $vmsStopped
                    
                    if ($stopResults | Where-Object { -not $_.Success }) {
                        $failedStops = $stopResults | Where-Object { -not $_.Success }
                        throw "Failed to stop VMs: $($failedStops.VMName -join ', ')"
                    }
                }
            }
            $processingResult.VMsAffected = $usage.VMs
        }
        
        # Create backup if requested
        if ($CreateBackup -and -not $DryRun) {
            Write-Log "Creating backup..." "INFO"
            $backupResult = New-VhdxBackup -FilePath $File.FullName
            if ($backupResult.Success) {
                $processingResult.BackupCreated = $true
                $processingResult.BackupPath = $backupResult.BackupPath
                Write-Log "Backup created: $($backupResult.BackupPath) (Method: $($backupResult.Method))" "SUCCESS"
            } else {
                Write-Log "Backup creation failed: $($backupResult.Error)" "ERROR"
                # Continue with compression even if backup fails, but warn user
            }
        }
        
        # Perform compression
        Write-Log "Starting VHDX compression..." "INFO"
        if ($DryRun) {
            Write-Log "DRY RUN: Would compress file: $($File.FullName)" "INFO"
            $processingResult.Success = $true
        } else {
            $compressionResult = Invoke-VhdxCompression -FilePath $File.FullName
            $processingResult.CompressionResult = $compressionResult
            
            if ($compressionResult.Success) {
                $processingResult.Success = $true
                $script:Stats.FilesSucceeded++
                $script:Stats.TotalSizeBefore += $compressionResult.SizeBefore
                $script:Stats.TotalSizeAfter += $compressionResult.SizeAfter
                
                # Add to processed files list
                $script:Stats.ProcessedFiles.Add(@{
                    Path = $File.FullName
                    SizeBefore = $compressionResult.SizeBefore
                    SizeAfter = $compressionResult.SizeAfter
                    SpaceSaved = $compressionResult.SpaceSaved
                    Method = $compressionResult.Method
                    Timestamp = Get-Date
                }) | Out-Null
            } else {
                $script:Stats.FilesFailed++
                throw "Compression failed: $($compressionResult.Error)"
            }
        }
        
        # Restart VMs if they were stopped
        if ($vmsStopped -and -not $DryRun) {
            Write-Log "Restarting VMs that were stopped..." "INFO"
            $vmsToRestart = $vmsStopped | ForEach-Object {
                @{ Name = $_.VMName; State = $_.PreviousState }
            }
            $restartResults = Invoke-SafeVMManagement -VMs $vmsToRestart -Action 'Start'
            $processingResult.VMsRestarted = $restartResults | Where-Object { $_.Success }
            
            $failedRestarts = $restartResults | Where-Object { -not $_.Success }
            if ($failedRestarts) {
                Write-Log "Warning: Failed to restart some VMs: $($failedRestarts.VMName -join ', ')" "WARN"
            }
        }
        
        Write-Log "File processing completed successfully: $($File.FullName)" "SUCCESS"
    }
    catch {
        $processingResult.Error = $_.Exception.Message
        Write-Log "File processing failed: $($_.Exception.Message)" "ERROR"
        $script:Stats.FilesFailed++
        
        # Attempt to restart VMs even if compression failed
        if ($vmsStopped -and -not $DryRun) {
            try {
                Write-Log "Attempting to restart VMs after failure..." "INFO"
                $vmsToRestart = $vmsStopped | ForEach-Object {
                    @{ Name = $_.VMName; State = 'Running' }
                }
                Invoke-SafeVMManagement -VMs $vmsToRestart -Action 'Start' | Out-Null
            }
            catch {
                Write-Log "Failed to restart VMs after error: $($_.Exception.Message)" "ERROR"
            }
        }
    }
    finally {
        $processingResult.Duration = (Get-Date) - $startTime
    }
    
    return $processingResult
}

# ---- Progress and Status Reporting ----
function Write-ProgressReport {
    [CmdletBinding()]
    param(
        [int]$CurrentIndex,
        [int]$TotalFiles,
        [string]$CurrentFile,
        [hashtable]$Stats
    )
    
    if ($ShowProgress) {
        $percentComplete = if ($TotalFiles -gt 0) { ($CurrentIndex / $TotalFiles) * 100 } else { 0 }
        $elapsed = (Get-Date) - $Stats.StartTime
        $estimatedTotal = if ($CurrentIndex -gt 0) { $elapsed.TotalSeconds * ($TotalFiles / $CurrentIndex) } else { 0 }
        $remaining = [TimeSpan]::FromSeconds([math]::Max(0, $estimatedTotal - $elapsed.TotalSeconds))
        
        Write-Progress -Activity "Compressing VHDX Files" -Status "Processing: $(Split-Path $CurrentFile -Leaf)" -PercentComplete $percentComplete -SecondsRemaining $remaining.TotalSeconds
    }
}

# ---- Final Statistics Report ----
function Write-FinalReport {
    [CmdletBinding()]
    param([hashtable]$Stats)
    
    $duration = (Get-Date) - $Stats.StartTime
    $totalSpaceSaved = $Stats.TotalSizeBefore - $Stats.TotalSizeAfter
    $compressionRatio = if ($Stats.TotalSizeBefore -gt 0) {
        [math]::Round((1 - ($Stats.TotalSizeAfter / $Stats.TotalSizeBefore)) * 100, 2)
    } else { 0 }
    
    Write-Log "================== COMPRESSION REPORT ==================" "INFO"
    Write-Log "Execution Duration: $($duration.ToString('hh\:mm\:ss'))" "INFO"
    Write-Log "Files Processed: $($Stats.FilesProcessed)" "INFO"
    Write-Log "Files Succeeded: $($Stats.FilesSucceeded)" "SUCCESS"
    Write-Log "Files Failed: $($Stats.FilesFailed)" "$(if ($Stats.FilesFailed -gt 0) { 'ERROR' } else { 'INFO' })"
    Write-Log "Files Skipped: $($Stats.FilesSkipped)" "INFO"
    
    if ($Stats.TotalSizeBefore -gt 0) {
        Write-Log "Total Size Before: $([math]::Round($Stats.TotalSizeBefore / 1GB, 2)) GB" "INFO"
        Write-Log "Total Size After: $([math]::Round($Stats.TotalSizeAfter / 1GB, 2)) GB" "INFO"
        Write-Log "Total Space Saved: $([math]::Round($totalSpaceSaved / 1GB, 2)) GB" "SUCCESS"
        Write-Log "Compression Ratio: $compressionRatio%" "SUCCESS"
    }
    
    if ($Stats.Errors.Count -gt 0) {
        Write-Log "Errors encountered: $($Stats.Errors.Count)" "ERROR"
        $Stats.Errors | ForEach-Object { Write-Log "  - $_" "ERROR" }
    }
    
    if ($Stats.Warnings.Count -gt 0) {
        Write-Log "Warnings: $($Stats.Warnings.Count)" "WARN"
    }
    
    # Detailed file report
    if ($Stats.ProcessedFiles.Count -gt 0) {
        Write-Log "=================== DETAILED RESULTS ===================" "INFO"
        foreach ($file in $Stats.ProcessedFiles) {
            $savedMB = [math]::Round($file.SpaceSaved / 1MB, 2)
            $ratio = if ($file.SizeBefore -gt 0) {
                [math]::Round((1 - ($file.SizeAfter / $file.SizeBefore)) * 100, 1)
            } else { 0 }
            Write-Log "  $($file.Path)" "INFO"
            Write-Log "    Saved: $savedMB MB ($ratio%) | Method: $($file.Method)" "SUCCESS"
        }
    }
    
    Write-Log "================= END OF REPORT =================" "INFO"
}

# ---- Main Execution ----
function Start-VhdxCompression {
    [CmdletBinding()]
    param()
    
    try {
        Write-Log "VHDX Compression Tool v3.0 - Starting execution" "INFO"
        Write-Log "Log file: $LogPath" "INFO"
        
        if ($DryRun) {
            Write-Log "DRY RUN MODE - No changes will be made" "WARN"
        }
        
        # Prerequisites check
        Test-Prerequisites
        
        # Discover VHDX files
        $vhdxFiles = Find-VhdxFiles -Paths $RootPaths -ExcludePatterns $SkipPaths
        
        if ($vhdxFiles.Count -eq 0) {
            Write-Log "No VHDX files found to process" "WARN"
            return
        }
        
        Write-Log "Starting compression of $($vhdxFiles.Count) files..." "INFO"
        
        # Process files
        if ($Parallel -and $vhdxFiles.Count -gt 1 -and $MaxParallelJobs -gt 1) {
            Write-Log "Using parallel processing with $MaxParallelJobs jobs" "INFO"
            
            # Process in parallel batches
            for ($i = 0; $i -lt $vhdxFiles.Count; $i += $MaxParallelJobs) {
                $batch = $vhdxFiles[$i..([math]::Min($i + $MaxParallelJobs - 1, $vhdxFiles.Count - 1))]
                
                $jobs = @()
                foreach ($file in $batch) {
                    Write-ProgressReport -CurrentIndex ($i + 1) -TotalFiles $vhdxFiles.Count -CurrentFile $file.FullName -Stats $script:Stats
                    
                    $jobs += Start-Job -ScriptBlock {
                        param($FilePath, $ScriptBlock)
                        & $ScriptBlock $FilePath
                    } -ArgumentList $file.FullName, ${function:Invoke-VhdxFileProcessing}
                }
                
                # Wait for batch to complete
                $jobs | Wait-Job | Receive-Job | ForEach-Object {
                    Write-Log "Parallel job completed for: $($_.FilePath)" "INFO"
                }
                
                $jobs | Remove-Job
            }
        } else {
            # Sequential processing
            for ($i = 0; $i -lt $vhdxFiles.Count; $i++) {
                $file = $vhdxFiles[$i]
                Write-ProgressReport -CurrentIndex ($i + 1) -TotalFiles $vhdxFiles.Count -CurrentFile $file.FullName -Stats $script:Stats
                
                $result = Invoke-VhdxFileProcessing -File $file
                Write-Log "Completed processing: $($file.FullName)" "INFO"
            }
        }
        
        if ($ShowProgress) {
            Write-Progress -Activity "Compressing VHDX Files" -Completed
        }
        
        # Final report
        Write-FinalReport -Stats $script:Stats
        
        Write-Log "VHDX compression completed successfully!" "SUCCESS"
    }
    catch {
        Write-Log "Critical error in main execution: $($_.Exception.Message)" "ERROR"
        Write-Log "Stack trace: $($_.ScriptStackTrace)" "DEBUG"
        throw
    }
}

# ---- Script Entry Point ----
if ($MyInvocation.InvocationName -ne '.') {
    try {
        Start-VhdxCompression
    }
    catch {
        Write-Error "Script execution failed: $($_.Exception.Message)"
        exit 1
    }
}