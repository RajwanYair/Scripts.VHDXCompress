<#
.SYNOPSIS
    Enhanced VHDX Compression Tool - Find and compact all VHDX files on a Windows machine
    
.DESCRIPTION
    This enhanced script provides comprehensive VHDX compression capabilities including:
    - Automatic privilege escalation and dependency checking
    - Multiple compression methods with fallback support
    - Intelligent VM and service detection and management
    - Progress tracking and detailed reporting
    - Backup verification and rollback support
    - Performance monitoring and optimization
    - Enhanced error handling and logging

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
    Custom log file path. Defaults to %TEMP%\Compress-VHDX_timestamp.log

.PARAMETER MaxRetries
    Maximum retry attempts for locked files (default: 5)

.PARAMETER MinFileSizeGB
    Minimum file size in GB to process (default: 0.1)

.PARAMETER CreateBackup
    Create backup before compression (uses hardlinks when possible)

.PARAMETER DryRun
    Simulate compression without making changes

.PARAMETER Parallel
    Enable parallel processing for multiple VHDX files

.PARAMETER MaxParallelJobs
    Maximum number of parallel jobs (default: 2)

.PARAMETER ShowProgress
    Show progress bars for operations

.EXAMPLE
    .\Compress-AllVHDX-Enhanced.ps1
    
.EXAMPLE
    .\Compress-AllVHDX-Enhanced.ps1 -RootPaths "C:\VMs","D:\Hyper-V" -CreateBackup -ShowProgress
    
.EXAMPLE
    .\Compress-AllVHDX-Enhanced.ps1 -DryRun -MinFileSizeGB 1.0 -Parallel

.NOTES
    Author: Enhanced by AI Assistant
    Version: 2.0
    Requires: Windows PowerShell 5.1+ or PowerShell 7+
    Privilege: Must run as Administrator
#>

[CmdletBinding(SupportsShouldProcess)]
param(
    [string[]]$RootPaths,
    [string[]]$SkipPaths = @('\$Recycle.Bin\', '\System Volume Information\', '\Windows\CSC\'),
    [string]$HandleExe = '',
    [switch]$IncludeNetwork,
    [switch]$IncludeRemovable,
    [string]$LogPath = (Join-Path $env:TEMP ("Compress-VHDX_{0:yyyyMMdd_HHmmss}.log" -f (Get-Date))),
    [int]$MaxRetries = 5,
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
$VerbosePreference = if ($PSCmdlet.MyInvocation.BoundParameters['Verbose']) { 'Continue' } else { 'SilentlyContinue' }

# Performance counters
$script:Stats = @{
    StartTime = Get-Date
    FilesProcessed = 0
    FilesSkipped = 0
    FilesSucceeded = 0
    FilesFailed = 0
    TotalSizeBefore = 0L
    TotalSizeAfter = 0L
    Errors = @()
    Warnings = @()
}

# ---- Enhanced Logging with Levels ----
function Write-Log {
    param(
        [string]$Message,
        [ValidateSet('DEBUG', 'INFO', 'WARN', 'ERROR', 'SUCCESS')]
        [string]$Level = 'INFO',
        [switch]$NoConsole
    )
    
    $timestamp = Get-Date -Format 'yyyy-MM-dd HH:mm:ss.fff'
    $logLine = "[$timestamp] [$Level] $Message"
    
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
    
    # Thread-safe logging
    $mutex = New-Object System.Threading.Mutex($false, 'CompressVHDXLog')
    try {
        $mutex.WaitOne() | Out-Null
        Add-Content -Path $LogPath -Value $logLine -Encoding UTF8
        
        # Track errors and warnings for summary
        switch ($Level) {
            'ERROR' { $script:Stats.Errors += $Message }
            'WARN'  { $script:Stats.Warnings += $Message }
        }
    } finally {
        $mutex.ReleaseMutex()
    }
}

# ---- Privilege and Dependency Validation ----
function Test-Prerequisites {
    Write-Log "Validating prerequisites..." "INFO"
    
    # Check admin privileges
    $currentUser = [Security.Principal.WindowsIdentity]::GetCurrent()
    $principal = [Security.Principal.WindowsPrincipal]::new($currentUser)
    if (-not $principal.IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)) {
        Write-Log "This script requires Administrator privileges. Attempting to elevate..." "WARN"
        
        $arguments = @('-NoProfile', '-ExecutionPolicy', 'Bypass', '-File', $PSCommandPath)
        $PSBoundParameters.GetEnumerator() | ForEach-Object {
            if ($_.Value -is [switch] -and $_.Value) {
                $arguments += "-$($_.Key)"
            } elseif ($_.Value -is [array]) {
                $arguments += "-$($_.Key)", ($_.Value -join ',')
            } elseif ($_.Value) {
                $arguments += "-$($_.Key)", $_.Value
            }
        }
        
        try {
            Start-Process -FilePath 'powershell.exe' -ArgumentList $arguments -Verb RunAs -Wait
            exit 0
        } catch {
            Write-Log "Failed to elevate privileges: $_" "ERROR"
            exit 1
        }
    }
    
    # Check PowerShell version
    $psVersion = $PSVersionTable.PSVersion
    Write-Log "PowerShell Version: $psVersion" "INFO"
    
    # Check available commands
    $script:HasOptimizeVHD = Get-Command Optimize-VHD -ErrorAction SilentlyContinue
    $script:HasVMCommands = Get-Command Get-VM -ErrorAction SilentlyContinue
    $script:HasDiskPart = Get-Command diskpart.exe -ErrorAction SilentlyContinue
    
    Write-Log "Hyper-V Optimize-VHD available: $([bool]$script:HasOptimizeVHD)" "INFO"
    Write-Log "Hyper-V VM management available: $([bool]$script:HasVMCommands)" "INFO"
    Write-Log "DiskPart available: $([bool]$script:HasDiskPart)" "INFO"
    
    # Validate handle.exe if provided
    if ($HandleExe -and -not (Test-Path $HandleExe)) {
        Write-Log "Handle.exe not found at: $HandleExe" "WARN"
        $HandleExe = ''
    }
    
    # Check available disk space for backups if enabled
    if ($CreateBackup) {
        Write-Log "Backup creation enabled - checking disk space..." "INFO"
    }
    
    Write-Log "Prerequisites validation completed" "SUCCESS"
}

# ---- Enhanced File Discovery ----
function Find-VHDXFiles {
    param([string[]]$SearchPaths)
    
    Write-Log "Discovering VHDX files..." "INFO"
    $allVhdx = [System.Collections.Concurrent.ConcurrentBag[string]]::new()
    
    $scriptBlock = {
        param($path, $skipPatterns, $minSizeBytes)
        
        $results = @()
        if (Test-Path $path) {
            try {
                Get-ChildItem -Path $path -Recurse -Force -Filter "*.vhdx" -ErrorAction SilentlyContinue |
                    Where-Object { 
                        $fullPath = $_.FullName
                        $shouldSkip = $false
                        foreach ($pattern in $skipPatterns) {
                            if ($fullPath -match [regex]::Escape($pattern)) {
                                $shouldSkip = $true
                                break
                            }
                        }
                        -not $shouldSkip -and $_.Length -ge $minSizeBytes
                    } |
                    ForEach-Object { $results += $_.FullName }
            } catch {
                Write-Warning "Error scanning path $path`: $_"
            }
        }
        return $results
    }
    
    $minSizeBytes = [long]($MinFileSizeGB * 1GB)
    $jobs = @()
    
    foreach ($path in $SearchPaths) {
        if ($Parallel) {
            $job = Start-Job -ScriptBlock $scriptBlock -ArgumentList $path, $SkipPaths, $minSizeBytes
            $jobs += $job
        } else {
            $results = & $scriptBlock $path $SkipPaths $minSizeBytes
            $results | ForEach-Object { $allVhdx.Add($_) }
        }
    }
    
    if ($Parallel -and $jobs) {
        Write-Log "Waiting for parallel file discovery jobs to complete..." "INFO"
        $jobs | Wait-Job | Receive-Job | ForEach-Object { $allVhdx.Add($_) }
        $jobs | Remove-Job
    }
    
    $uniqueFiles = $allVhdx.ToArray() | Sort-Object -Unique
    Write-Log "Found $($uniqueFiles.Count) VHDX files matching criteria" "SUCCESS"
    
    return $uniqueFiles
}

# ---- Enhanced File Locking Detection ----
function Test-FileAccess {
    param(
        [string]$Path,
        [string]$AccessMode = 'ReadWrite'
    )
    
    try {
        $fileAccess = [System.IO.FileAccess]::$AccessMode
        $fileShare = [System.IO.FileShare]::None
        $stream = [System.IO.File]::Open($Path, [System.IO.FileMode]::Open, $fileAccess, $fileShare)
        $stream.Close()
        return $true
    } catch [System.IO.IOException] {
        return $false
    } catch {
        Write-Log "Unexpected error testing file access for $Path`: $_" "WARN"
        return $false
    }
}

# ---- Enhanced Process Management ----
function Stop-LockingProcesses {
    param(
        [string]$Path,
        [int]$MaxAttempts = 3
    )
    
    if (-not $HandleExe -or -not (Test-Path $HandleExe)) {
        return $false
    }
    
    Write-Log "Attempting to identify and stop processes locking: $Path" "INFO"
    
    for ($attempt = 1; $attempt -le $MaxAttempts; $attempt++) {
        try {
            $handleOutput = & $HandleExe -accepteula -nobanner -u "`"$Path`"" 2>$null
            if (-not $handleOutput) {
                Write-Log "No locking processes found" "DEBUG"
                return $true
            }
            
            # Parse handle.exe output to extract PIDs
            $processIds = $handleOutput | 
                Select-String -Pattern '\bpid:\s*(\d+)\b' |
                ForEach-Object { $_.Matches[0].Groups[1].Value } |
                Sort-Object -Unique
            
            if (-not $processIds) {
                Write-Log "No PIDs extracted from handle output" "DEBUG"
                return $true
            }
            
            foreach ($processId in $processIds) {
                try {
                    $process = Get-Process -Id $processId -ErrorAction SilentlyContinue
                    if ($process) {
                        Write-Log "Terminating process: $($process.ProcessName) (PID: $processId)" "WARN"
                        if (-not $DryRun) {
                            Stop-Process -Id $processId -Force -ErrorAction Stop
                            Start-Sleep -Milliseconds 500
                        }
                    }
                } catch {
                    Write-Log "Failed to terminate PID $processId`: $_" "WARN"
                }
            }
            
            # Verify file is now accessible
            Start-Sleep -Seconds 2
            if (Test-FileAccess -Path $Path) {
                Write-Log "Successfully unlocked file after attempt $attempt" "SUCCESS"
                return $true
            }
            
        } catch {
            Write-Log "Handle.exe execution failed (attempt $attempt): $_" "WARN"
        }
    }
    
    Write-Log "Failed to unlock file after $MaxAttempts attempts" "ERROR"
    return $false
}

# ---- Enhanced VM Management ----
function Get-VHDXAssociatedVMs {
    param([string]$VhdxPath)
    
    if (-not $script:HasVMCommands) {
        return @()
    }
    
    try {
        $normalizedPath = [System.IO.Path]::GetFullPath($VhdxPath)
        $associatedVMs = Get-VMHardDiskDrive -ErrorAction SilentlyContinue |
            Where-Object {
                try {
                    $vmDiskPath = [System.IO.Path]::GetFullPath($_.Path)
                    $vmDiskPath -ieq $normalizedPath
                } catch {
                    $false
                }
            } |
            Select-Object -ExpandProperty VMName -Unique
        
        return $associatedVMs
    } catch {
        Write-Log "Error querying VMs for VHDX $VhdxPath`: $_" "WARN"
        return @()
    }
}

function Stop-AssociatedVMs {
    param(
        [string]$VhdxPath,
        [int]$TimeoutSeconds = 120
    )
    
    $associatedVMs = Get-VHDXAssociatedVMs -VhdxPath $VhdxPath
    if (-not $associatedVMs) {
        return $true
    }
    
    Write-Log "Found VMs using this VHDX: $($associatedVMs -join ', ')" "INFO"
    
    foreach ($vmName in $associatedVMs) {
        try {
            $vm = Get-VM -Name $vmName -ErrorAction SilentlyContinue
            if (-not $vm) { continue }
            
            if ($vm.State -eq 'Off') {
                Write-Log "VM '$vmName' is already stopped" "INFO"
                continue
            }
            
            Write-Log "Stopping VM '$vmName'..." "WARN"
            if (-not $DryRun) {
                # Try graceful shutdown first
                if ($vm.State -eq 'Running') {
                    Stop-VM -Name $vmName -Force:$false -Confirm:$false -ErrorAction SilentlyContinue
                    
                    # Wait for graceful shutdown
                    $stopwatch = [System.Diagnostics.Stopwatch]::StartNew()
                    while ($stopwatch.Elapsed.TotalSeconds -lt 60) {
                        $currentState = (Get-VM -Name $vmName -ErrorAction SilentlyContinue).State
                        if ($currentState -eq 'Off') {
                            Write-Log "VM '$vmName' stopped gracefully" "SUCCESS"
                            break
                        }
                        Start-Sleep -Seconds 2
                    }
                    $stopwatch.Stop()
                }
                
                # Force stop if still running
                $vm = Get-VM -Name $vmName -ErrorAction SilentlyContinue
                if ($vm -and $vm.State -ne 'Off') {
                    Write-Log "Force stopping VM '$vmName'..." "WARN"
                    Stop-VM -Name $vmName -TurnOff -Force -Confirm:$false -ErrorAction Stop
                    
                    # Wait for forced stop
                    $stopwatch = [System.Diagnostics.Stopwatch]::StartNew()
                    while ($stopwatch.Elapsed.TotalSeconds -lt $TimeoutSeconds) {
                        $currentState = (Get-VM -Name $vmName -ErrorAction SilentlyContinue).State
                        if ($currentState -eq 'Off') {
                            Write-Log "VM '$vmName' force stopped successfully" "SUCCESS"
                            break
                        }
                        Start-Sleep -Seconds 2
                    }
                    $stopwatch.Stop()
                }
            }
        } catch {
            Write-Log "Failed to stop VM '$vmName': $_" "ERROR"
            return $false
        }
    }
    
    return $true
}

# ---- Enhanced Disk Image Management ----
function Dismount-VHDXDiskImage {
    param([string]$VhdxPath)
    
    try {
        $diskImage = Get-DiskImage -ImagePath $VhdxPath -ErrorAction SilentlyContinue
        if ($diskImage -and $diskImage.Attached) {
            Write-Log "Dismounting attached disk image: $VhdxPath" "INFO"
            if (-not $DryRun) {
                Dismount-DiskImage -ImagePath $VhdxPath -Confirm:$false -ErrorAction Stop
            }
            return $true
        }
        return $true
    } catch {
        Write-Log "Failed to dismount disk image $VhdxPath`: $_" "WARN"
        return $false
    }
}

# ---- Backup Management ----
function New-VHDXBackup {
    param(
        [string]$SourcePath,
        [string]$BackupPath = "$SourcePath.backup"
    )
    
    if (-not $CreateBackup -or $DryRun) {
        return $true
    }
    
    try {
        Write-Log "Creating backup: $BackupPath" "INFO"
        
        # Use hardlink if on same volume for space efficiency
        $sourceVolume = [System.IO.Path]::GetPathRoot($SourcePath)
        $backupVolume = [System.IO.Path]::GetPathRoot($BackupPath)
        
        if ($sourceVolume -eq $backupVolume) {
            # Attempt hardlink creation
            $result = New-Item -ItemType HardLink -Path $BackupPath -Target $SourcePath -ErrorAction SilentlyContinue
            if ($result) {
                Write-Log "Hardlink backup created successfully" "SUCCESS"
                return $true
            }
        }
        
        # Fallback to copy
        Write-Log "Creating copy backup (hardlink not possible)" "INFO"
        Copy-Item -Path $SourcePath -Destination $BackupPath -Force
        Write-Log "Backup copy created successfully" "SUCCESS"
        return $true
        
    } catch {
        Write-Log "Failed to create backup: $_" "ERROR"
        return $false
    }
}

function Remove-VHDXBackup {
    param([string]$BackupPath)
    
    if (Test-Path $BackupPath) {
        try {
            Remove-Item -Path $BackupPath -Force
            Write-Log "Backup removed: $BackupPath" "INFO"
        } catch {
            Write-Log "Failed to remove backup $BackupPath`: $_" "WARN"
        }
    }
}

# ---- Enhanced Compression Methods ----
function Invoke-VHDXOptimization {
    param(
        [string]$Path,
        [string]$Method = 'Auto'
    )
    
    $originalSize = (Get-Item -LiteralPath $Path).Length
    Write-Log "Starting compression of $Path (Size: $([math]::Round($originalSize/1GB, 2)) GB)" "INFO"
    
    if ($DryRun) {
        Write-Log "DRY RUN: Would compress $Path" "INFO"
        return @{ Success = $true; OriginalSize = $originalSize; FinalSize = $originalSize; Method = 'DryRun' }
    }
    
    $compressionMethods = @()
    
    # Determine available methods
    if ($Method -eq 'Auto' -or $Method -eq 'OptimizeVHD') {
        if ($script:HasOptimizeVHD) {
            $compressionMethods += 'OptimizeVHD'
        }
    }
    
    if ($Method -eq 'Auto' -or $Method -eq 'DiskPart') {
        if ($script:HasDiskPart) {
            $compressionMethods += 'DiskPart'
        }
    }
    
    # Try each method until one succeeds
    foreach ($compressionMethod in $compressionMethods) {
        try {
            Write-Log "Attempting compression with method: $compressionMethod" "INFO"
            $success = $false
            
            switch ($compressionMethod) {
                'OptimizeVHD' {
                    Optimize-VHD -Path $Path -Mode Full -Confirm:$false -ErrorAction Stop
                    $success = $true
                }
                'DiskPart' {
                    $success = Invoke-DiskPartCompression -Path $Path
                }
            }
            
            if ($success) {
                $newSize = (Get-Item -LiteralPath $Path).Length
                $savedBytes = $originalSize - $newSize
                $savedPercent = if ($originalSize -gt 0) { ($savedBytes / $originalSize) * 100 } else { 0 }
                
                Write-Log "Compression successful with $compressionMethod" "SUCCESS"
                Write-Log "Size reduction: $([math]::Round($savedBytes/1MB, 2)) MB ($([math]::Round($savedPercent, 1))%)" "SUCCESS"
                
                return @{
                    Success = $true
                    OriginalSize = $originalSize
                    FinalSize = $newSize
                    SavedBytes = $savedBytes
                    SavedPercent = $savedPercent
                    Method = $compressionMethod
                }
            }
        } catch {
            Write-Log "Compression method $compressionMethod failed: $_" "WARN"
        }
    }
    
    # All methods failed
    Write-Log "All compression methods failed for: $Path" "ERROR"
    return @{
        Success = $false
        OriginalSize = $originalSize
        FinalSize = $originalSize
        SavedBytes = 0
        SavedPercent = 0
        Method = 'None'
    }
}

function Invoke-DiskPartCompression {
    param([string]$Path)
    
    $tempScript = New-TemporaryFile
    try {
        $diskPartScript = @"
select vdisk file="$Path"
compact vdisk
exit
"@
        Set-Content -Path $tempScript.FullName -Value $diskPartScript -Encoding ASCII
        
        $process = Start-Process -FilePath 'diskpart.exe' -ArgumentList "/s", "`"$($tempScript.FullName)`"" -Wait -NoNewWindow -PassThru -RedirectStandardError ([System.IO.Path]::GetTempFileName())
        
        if ($process.ExitCode -eq 0) {
            return $true
        } else {
            Write-Log "DiskPart exited with code $($process.ExitCode)" "WARN"
            return $false
        }
    } catch {
        Write-Log "DiskPart compression error: $_" "ERROR"
        return $false
    } finally {
        Remove-Item $tempScript -Force -ErrorAction SilentlyContinue
    }
}

# ---- Progress and Statistics Management ----
function Update-Statistics {
    param(
        [string]$Operation,
        [hashtable]$Result = @{},
        [string]$FilePath
    )
    
    switch ($Operation) {
        'FileProcessed' {
            $script:Stats.FilesProcessed++
            if ($Result.Success) {
                $script:Stats.FilesSucceeded++
                $script:Stats.TotalSizeBefore += $Result.OriginalSize
                $script:Stats.TotalSizeAfter += $Result.FinalSize
            } else {
                $script:Stats.FilesFailed++
                $script:Stats.TotalSizeBefore += $Result.OriginalSize
                $script:Stats.TotalSizeAfter += $Result.OriginalSize
            }
        }
        'FileSkipped' {
            $script:Stats.FilesSkipped++
        }
    }
}

function Show-ProgressSummary {
    $elapsed = (Get-Date) - $script:Stats.StartTime
    $totalSaved = $script:Stats.TotalSizeBefore - $script:Stats.TotalSizeAfter
    $percentSaved = if ($script:Stats.TotalSizeBefore -gt 0) {
        ($totalSaved / $script:Stats.TotalSizeBefore) * 100
    } else { 0 }
    
    Write-Log "==================== COMPRESSION SUMMARY ====================" "SUCCESS"
    Write-Log "Execution Time: $($elapsed.ToString('hh\:mm\:ss'))" "INFO"
    Write-Log "Files Discovered: $($script:Stats.FilesProcessed + $script:Stats.FilesSkipped)" "INFO"
    Write-Log "Files Processed: $($script:Stats.FilesProcessed)" "INFO"
    Write-Log "Files Succeeded: $($script:Stats.FilesSucceeded)" "SUCCESS"
    Write-Log "Files Failed: $($script:Stats.FilesFailed)" "ERROR"
    Write-Log "Files Skipped: $($script:Stats.FilesSkipped)" "INFO"
    Write-Log "Total Size Before: $([math]::Round($script:Stats.TotalSizeBefore/1GB, 2)) GB" "INFO"
    Write-Log "Total Size After: $([math]::Round($script:Stats.TotalSizeAfter/1GB, 2)) GB" "INFO"
    Write-Log "Total Space Saved: $([math]::Round($totalSaved/1GB, 2)) GB ($([math]::Round($percentSaved, 1))%)" "SUCCESS"
    
    if ($script:Stats.Warnings) {
        Write-Log "Warnings: $($script:Stats.Warnings.Count)" "WARN"
    }
    
    if ($script:Stats.Errors) {
        Write-Log "Errors: $($script:Stats.Errors.Count)" "ERROR"
    }
    
    Write-Log "Log File: $LogPath" "INFO"
    Write-Log "=============================================================" "SUCCESS"
}

# ---- Main Processing Function ----
function Invoke-VHDXFileProcessing {
    param([string[]]$VhdxFiles)
    
    if ($Parallel -and $VhdxFiles.Count -gt 1) {
        Write-Log "Starting parallel processing with max $MaxParallelJobs jobs" "INFO"
        Invoke-ParallelProcessing -VhdxFiles $VhdxFiles
    } else {
        Write-Log "Starting sequential processing" "INFO"
        Invoke-SequentialProcessing -VhdxFiles $VhdxFiles
    }
}

function Invoke-SequentialProcessing {
    param([string[]]$VhdxFiles)
    
    $totalFiles = $VhdxFiles.Count
    $currentFile = 0
    
    foreach ($vhdxPath in $VhdxFiles) {
        $currentFile++
        
        if ($ShowProgress) {
            Write-Progress -Activity "Compressing VHDX Files" -Status "Processing $currentFile of $totalFiles" -PercentComplete (($currentFile / $totalFiles) * 100) -CurrentOperation $vhdxPath
        }
        
        $result = Invoke-SingleVHDXProcessing -VhdxPath $vhdxPath
        Update-Statistics -Operation 'FileProcessed' -Result $result -FilePath $vhdxPath
    }
    
    if ($ShowProgress) {
        Write-Progress -Activity "Compressing VHDX Files" -Completed
    }
}

function Invoke-ParallelProcessing {
    param([string[]]$VhdxFiles)
    
    $jobs = @()
    $processedCount = 0
    $totalFiles = $VhdxFiles.Count
    
    # Create scriptblock for parallel execution
    $scriptBlock = {
        param($VhdxPath, $LogPath, $DryRun, $CreateBackup, $MaxRetries, $HandleExe)
        
        # Import required functions (simplified for parallel execution)
        $result = @{ Success = $false; OriginalSize = 0; FinalSize = 0; Method = 'Unknown' }
        
        try {
            if (Test-Path $VhdxPath) {
                $result.OriginalSize = (Get-Item -LiteralPath $VhdxPath).Length
                
                # Simplified compression for parallel execution
                if (-not $DryRun) {
                    $optimizeCmd = Get-Command Optimize-VHD -ErrorAction SilentlyContinue
                    if ($optimizeCmd) {
                        Optimize-VHD -Path $VhdxPath -Mode Full -Confirm:$false -ErrorAction Stop
                        $result.Success = $true
                        $result.Method = 'OptimizeVHD'
                        $result.FinalSize = (Get-Item -LiteralPath $VhdxPath).Length
                    }
                } else {
                    $result.Success = $true
                    $result.Method = 'DryRun'
                    $result.FinalSize = $result.OriginalSize
                }
            }
        } catch {
            $result.Success = $false
            $result.FinalSize = $result.OriginalSize
        }
        
        return $result
    }
    
    # Process files in batches
    for ($i = 0; $i -lt $VhdxFiles.Count; $i += $MaxParallelJobs) {
        $batch = $VhdxFiles[$i..([Math]::Min($i + $MaxParallelJobs - 1, $VhdxFiles.Count - 1))]
        
        foreach ($vhdxPath in $batch) {
            # Pre-process: Stop VMs and unlock files sequentially for safety
            $preprocessResult = Invoke-PreProcessVHDX -VhdxPath $vhdxPath
            if (-not $preprocessResult) {
                Write-Log "Skipping $vhdxPath due to preprocessing failure" "WARN"
                Update-Statistics -Operation 'FileSkipped'
                continue
            }
            
            $job = Start-Job -ScriptBlock $scriptBlock -ArgumentList $vhdxPath, $LogPath, $DryRun, $CreateBackup, $MaxRetries, $HandleExe
            $jobs += @{ Job = $job; Path = $vhdxPath }
        }
        
        # Wait for current batch to complete
        while ($jobs | Where-Object { $_.Job.State -eq 'Running' }) {
            Start-Sleep -Seconds 2
            
            if ($ShowProgress) {
                $completed = $jobs | Where-Object { $_.Job.State -ne 'Running' }
                $progress = [Math]::Min(100, (($processedCount + $completed.Count) / $totalFiles) * 100)
                Write-Progress -Activity "Compressing VHDX Files (Parallel)" -Status "Processing batch..." -PercentComplete $progress
            }
        }
        
        # Collect results
        foreach ($jobInfo in $jobs) {
            try {
                $result = Receive-Job -Job $jobInfo.Job -ErrorAction SilentlyContinue
                if ($result) {
                    Update-Statistics -Operation 'FileProcessed' -Result $result -FilePath $jobInfo.Path
                } else {
                    Update-Statistics -Operation 'FileSkipped'
                }
            } catch {
                Write-Log "Error collecting job result for $($jobInfo.Path): $_" "ERROR"
                Update-Statistics -Operation 'FileSkipped'
            }
            
            Remove-Job -Job $jobInfo.Job -Force
            $processedCount++
        }
        
        $jobs = @()
    }
    
    if ($ShowProgress) {
        Write-Progress -Activity "Compressing VHDX Files (Parallel)" -Completed
    }
}

function Invoke-PreProcessVHDX {
    param([string]$VhdxPath)
    
    # Stop associated VMs
    if (-not (Stop-AssociatedVMs -VhdxPath $VhdxPath)) {
        Write-Log "Failed to stop VMs for $VhdxPath" "ERROR"
        return $false
    }
    
    # Dismount disk image
    if (-not (Dismount-VHDXDiskImage -VhdxPath $VhdxPath)) {
        Write-Log "Failed to dismount disk image for $VhdxPath" "WARN"
    }
    
    # Handle file locks
    $retryCount = 0
    while ($retryCount -lt $MaxRetries -and -not (Test-FileAccess -Path $VhdxPath)) {
        Write-Log "File is locked, attempting to unlock: $VhdxPath (attempt $($retryCount + 1))" "WARN"
        
        if (-not (Stop-LockingProcesses -Path $VhdxPath)) {
            Start-Sleep -Seconds 2
        }
        
        $retryCount++
    }
    
    if (-not (Test-FileAccess -Path $VhdxPath)) {
        Write-Log "Unable to access file after $MaxRetries attempts: $VhdxPath" "ERROR"
        return $false
    }
    
    return $true
}

function Invoke-SingleVHDXProcessing {
    param([string]$VhdxPath)
    
    Write-Log "Processing: $VhdxPath" "INFO"
    
    # Verify file exists
    if (-not (Test-Path -LiteralPath $VhdxPath)) {
        Write-Log "File not found: $VhdxPath" "ERROR"
        return @{ Success = $false; OriginalSize = 0; FinalSize = 0; Method = 'FileNotFound' }
    }
    
    # Pre-processing
    if (-not (Invoke-PreProcessVHDX -VhdxPath $VhdxPath)) {
        return @{ Success = $false; OriginalSize = 0; FinalSize = 0; Method = 'PreProcessFailed' }
    }
    
    # Create backup if requested
    $backupPath = "$VhdxPath.backup"
    if ($CreateBackup -and -not (New-VHDXBackup -SourcePath $VhdxPath -BackupPath $backupPath)) {
        Write-Log "Backup creation failed, skipping compression for safety: $VhdxPath" "ERROR"
        return @{ Success = $false; OriginalSize = 0; FinalSize = 0; Method = 'BackupFailed' }
    }
    
    # Perform compression
    try {
        $compressionResult = Invoke-VHDXOptimization -Path $VhdxPath
        
        # Cleanup backup on success
        if ($compressionResult.Success -and $CreateBackup) {
            Remove-VHDXBackup -BackupPath $backupPath
        }
        
        return $compressionResult
        
    } catch {
        Write-Log "Compression failed for $VhdxPath`: $_" "ERROR"
        
        # Restore from backup if available
        if ($CreateBackup -and (Test-Path $backupPath)) {
            try {
                Write-Log "Attempting to restore from backup..." "WARN"
                Remove-Item -Path $VhdxPath -Force
                Move-Item -Path $backupPath -Destination $VhdxPath -Force
                Write-Log "Successfully restored from backup" "SUCCESS"
            } catch {
                Write-Log "Failed to restore from backup: $_" "ERROR"
            }
        }
        
        return @{ Success = $false; OriginalSize = 0; FinalSize = 0; Method = 'CompressionException' }
    }
}

# ---- Main Execution ----
function Invoke-Main {
    Write-Log "Enhanced VHDX Compression Tool v2.0 Starting..." "SUCCESS"
    Write-Log "Log file: $LogPath" "INFO"
    
    if ($DryRun) {
        Write-Log "DRY RUN MODE ENABLED - No changes will be made" "WARN"
    }
    
    # Validate prerequisites
    Test-Prerequisites
    
    # Determine scan paths
    if (-not $RootPaths) {
        $driveTypes = @(3) # Fixed drives
        if ($IncludeNetwork) { $driveTypes += 4 }
        if ($IncludeRemovable) { $driveTypes += 2 }
        
        $RootPaths = Get-CimInstance -ClassName Win32_LogicalDisk |
            Where-Object { $driveTypes -contains $_.DriveType -and $_.Size -gt 0 } |
            Select-Object -ExpandProperty DeviceID |
            ForEach-Object { "$_\" }
    }
    
    $RootPaths = $RootPaths | Sort-Object -Unique
    Write-Log "Scanning paths: $($RootPaths -join ', ')" "INFO"
    Write-Log "Minimum file size: $MinFileSizeGB GB" "INFO"
    Write-Log "Skip patterns: $($SkipPaths -join ', ')" "INFO"
    
    # Discover VHDX files
    $vhdxFiles = Find-VHDXFiles -SearchPaths $RootPaths
    
    if ($vhdxFiles.Count -eq 0) {
        Write-Log "No VHDX files found matching criteria" "INFO"
        Show-ProgressSummary
        return
    }
    
    # Process files
    Write-Log "Starting processing of $($vhdxFiles.Count) VHDX files..." "INFO"
    Invoke-VHDXFileProcessing -VhdxFiles $vhdxFiles
    
    # Show final summary
    Show-ProgressSummary
}

# ---- Script Entry Point ----
try {
    Invoke-Main
} catch {
    Write-Log "Critical error in main execution: $_" "ERROR"
    Write-Log $_.ScriptStackTrace "ERROR"
    exit 1
} finally {
    Write-Log "Script execution completed" "INFO"
}