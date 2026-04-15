<#
.SYNOPSIS
    Find and compact all VHDX files on a Windows 11 machine, non-interactively.
    - Stops Hyper-V VMs that use those VHDX files
    - Dismounts attached disk images
    - Optionally kills any other locking processes via Sysinternals handle.exe
    - Compacts with Optimize-VHD -Mode Full (if available) or DiskPart COMPACT VDISK
    - Logs to %TEMP%\Compress-VHDX_yyyyMMdd_HHmmss.log

.NOTES
    Run as Administrator. The script will relaunch itself elevated if needed.
    Tested on Windows 11 with/without Hyper-V PowerShell module.
#>

[CmdletBinding()]
param(
    # Root paths to scan. Default = all fixed local drives (e.g., C:\, D:\ ...)
    [string[]]$RootPaths,

    # Paths (substrings/regex) to skip among discovered VHDX files
    [string[]]$SkipPaths = @('\$Recycle.Bin\', '\System Volume Information\'),

    # Optional: full path to Sysinternals handle.exe. If supplied, script will kill any PIDs locking a VHDX after stopping VMs & dismounting.
    [string]$HandleExe = '',

    # Include network drives (DriveType 4) for scanning
    [switch]$IncludeNetwork,

    # Include removable drives (DriveType 2) for scanning
    [switch]$IncludeRemovable,

    # Log file path
    [string]$LogPath = (Join-Path $env:TEMP ("Compress-VHDX_{0:yyyyMMdd_HHmmss}.log" -f (Get-Date)))
)

# ---- Non-interactive mode, strict & quiet progress ----
$ErrorActionPreference = 'Stop'
$ProgressPreference    = 'SilentlyContinue'
$ConfirmPreference     = 'None'

function Test-Elevation {
    $wi = [Security.Principal.WindowsIdentity]::GetCurrent()
    $wp = [Security.Principal.WindowsPrincipal]::new($wi)
    if (-not $wp.IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)) {
        # Re-launch elevated with same file and pass only simple parameters
        $argsList = @()
        if ($PSBoundParameters.ContainsKey('RootPaths'))    { $argsList += "-RootPaths `"$($RootPaths -join '","')`"" }
        if ($PSBoundParameters.ContainsKey('SkipPaths'))    { $argsList += "-SkipPaths `"$($SkipPaths -join '","')`"" }
        if ($PSBoundParameters.ContainsKey('HandleExe'))    { $argsList += "-HandleExe `"$HandleExe`"" }
        if ($IncludeNetwork.IsPresent)                      { $argsList += "-IncludeNetwork" }
        if ($IncludeRemovable.IsPresent)                    { $argsList += "-IncludeRemovable" }
        if ($PSBoundParameters.ContainsKey('LogPath'))      { $argsList += "-LogPath `"$LogPath`"" }
        Start-Process -FilePath "powershell.exe" -ArgumentList @("-NoProfile","-ExecutionPolicy","Bypass","-File","`"$PSCommandPath`"",($argsList -join ' ')) -Verb RunAs | Out-Null
        exit
    }
}
Test-Elevation

# ---- Logging helper ----
function Write-Log {
    param([string]$Message, [string]$Level = 'INFO')
    $stamp = (Get-Date).ToString('yyyy-MM-dd HH:mm:ss')
    $line  = "[$stamp][$Level] $Message"
    Write-Host $line
    Add-Content -Path $LogPath -Value $line
}

Write-Log "Starting VHDX compaction script. Log: $LogPath"
Write-Log "Handle.exe: $(if ($HandleExe) { $HandleExe } else { '<not provided>' })"
Write-Log "IncludeNetwork=$($IncludeNetwork.IsPresent), IncludeRemovable=$($IncludeRemovable.IsPresent)"

# ---- Determine drives to scan ----
if (-not $RootPaths) {
    $driveTypes = @(3) # fixed
    if ($IncludeNetwork)   { $driveTypes += 4 }
    if ($IncludeRemovable) { $driveTypes += 2 }

    $RootPaths = Get-CimInstance Win32_LogicalDisk |
        Where-Object { $driveTypes -contains $_.DriveType } |
        Select-Object -ExpandProperty DeviceID |
        ForEach-Object { "$_\" }
}
$RootPaths = $RootPaths | Sort-Object -Unique
Write-Log "Scanning roots: $($RootPaths -join ', ')"

# ---- Availability checks ----
#$HasHyperVOptimize = [bool](Get-Command Optimize-VHD -ErrorAction Silentlye
#$HasVMQueries      = [bool](Get-Command Get-VMHardDiskDrive -ErrorAction SilentlyContinue)
$HasHyperVOptimize = Get-Command Optimize-VHD -ErrorAction SilentlyContinue
$HasVMQueries      = Get-Command Get-VMHardDiskDrive -ErrorAction SilentlyContinue

Write-Log "Optimize-VHD available: $([bool]$HasHyperVOptimize)"
Write-Log "Hyper-V VM enumeration available: $([bool]$HasVMQueries)"

# ---- Helper: test if file is locked ----
function Test-FileLocked {
    param([string]$Path)
    try {
        $fs = [System.IO.File]::Open($Path, 'Open', 'ReadWrite', 'None')
        $fs.Close()
        return $false
    } catch {
        return $true
    }
}

# ---- Helper: kill locking PIDs using Sysinternals handle.exe (if provided) ----
function Stop-LockingProcesses {
    param([string]$Path)
    if (-not (Test-Path $HandleExe)) { return }

    try {
        $out = & $HandleExe -accepteula -nobanner "`"$Path`"" 2>$null
        if (-not $out) { return }
        # Typical line: notepad.exe pid: 1234  type: File ...
        $pids = $out | Select-String -Pattern '\bpid:\s*(\d+)\b' | ForEach-Object {
            $_.Matches[0].Groups[1].Value
        } | Sort-Object -Unique
        foreach ($processId in $pids) {
            try {
                Write-Log "Killing PID $processId holding $Path" "WARN"
                Stop-Process -Id $processId -Force -ErrorAction Stop
            } catch {
                Write-Log "Failed to kill PID $processId for $Path. $_" "WARN"
            }
        }
    } catch {
        Write-Log "handle.exe failed for $Path. $_" "WARN"
    }
}

# ---- Helper: map VHDX => VM(s) using it ----
function Get-VMsUsingVHDX {
    param([string]$Path)
    if (-not $HasVMQueries) { return @() }
    $p = [System.IO.Path]::GetFullPath($Path)
    $vmMatches = Get-VMHardDiskDrive -ErrorAction SilentlyContinue | Where-Object {
        try { [System.IO.Path]::GetFullPath($_.Path) -ieq $p } catch { $false }
    }
    return $vmMatches | Select-Object -ExpandProperty VMName -Unique
}

# ---- Helper: stop VMs using a VHDX ----
function Stop-VMsForVHDX {
    param([string]$Path)
    if (-not $HasVMQueries) { return }
    $vms = Get-VMsUsingVHDX -Path $Path
    foreach ($vm in $vms) {
        try {
            Write-Log "Stopping VM '$vm' that uses: $Path" "WARN"
            Stop-VM -Name $vm -TurnOff -Force -Confirm:$false -ErrorAction Stop
            # wait until Off
            $sw = [Diagnostics.Stopwatch]::StartNew()
            while ($sw.Elapsed.TotalSeconds -lt 60) {
                $state = (Get-VM -Name $vm -ErrorAction SilentlyContinue).State
                if ($state -eq 'Off') { break }
                Start-Sleep -Seconds 2
            }
        } catch {
            Write-Log "Failed to stop VM '$vm'. $_" "ERROR"
        }
    }
}

# ---- Helper: dismount if attached as disk image ----
function Dismount-IfAttached {
    param([string]$Path)
    try {
        $di = Get-DiskImage -ImagePath $Path -ErrorAction SilentlyContinue
        if ($di -and $di.Attached) {
            Write-Log "Dismounting attached disk image: $Path"
            Dismount-DiskImage -ImagePath $Path -Confirm:$false -NoEject -ErrorAction Stop
        }
    } catch {
        Write-Log "Failed to dismount: $Path. $_" "WARN"
    }
}

# ---- Helper: Compact via Optimize-VHD (preferred) ----
function Invoke-VHDXOptimization {
    param([string]$Path)
    if (-not $HasHyperVOptimize) { return $false }
    try {
        Optimize-VHD -Path $Path -Mode Full -Confirm:$false -ErrorAction Stop | Out-Null
        return $true
    } catch {
        Write-Log "Optimize-VHD failed for $Path. $_" "WARN"
        return $false
    }
}

# ---- Helper: Compact via DiskPart (fallback) ----
function Invoke-DiskPartCompaction {
    param([string]$Path)
    $tmp = New-TemporaryFile
    try {
        $script = @"
select vdisk file="$Path"
compact vdisk
exit
"@
        Set-Content -Path $tmp -Value $script -Encoding ASCII
        $p = Start-Process -FilePath "diskpart.exe" -ArgumentList "/s","`"$tmp`"" -Wait -NoNewWindow -PassThru
        if ($p.ExitCode -eq 0) {
            return $true
        } else {
            Write-Log "DiskPart exited with code $($p.ExitCode) for $Path" "WARN"
            return $false
        }
    } catch {
        Write-Log "DiskPart compaction failed for $Path. $_" "WARN"
        return $false
    } finally {
        Remove-Item $tmp -Force -ErrorAction SilentlyContinue
    }
}

# ---- Discover VHDX files ----
$allVhdx = New-Object System.Collections.Generic.List[string]
foreach ($root in $RootPaths) {
    if (-not (Test-Path $root)) { continue }
    Write-Log "Scanning: $root"
    try {
        Get-ChildItem -LiteralPath $root -Recurse -Force -Filter *.vhdx -ErrorAction SilentlyContinue |
            Where-Object {
                $full = $_.FullName
                # Skip any undesired paths
                -not ($SkipPaths | Where-Object { $full -match $_ })
            } |
            ForEach-Object { $allVhdx.Add($_.FullName) }
    } catch {
        Write-Log "Scan error at $root. $_" "WARN"
    }
}
$allVhdx = $allVhdx | Sort-Object -Unique
Write-Log "Found $($allVhdx.Count) VHDX file(s)."

if ($allVhdx.Count -eq 0) {
    Write-Log "No VHDX files found. Exiting."
    exit 0
}

# ---- Process each VHDX ----
$totalBefore = 0L
$totalAfter  = 0L
$success     = 0
$failed      = 0

foreach ($vhdx in $allVhdx) {
    Write-Log "----- Processing -----`n$vhdx`n---------------------"
    if (-not (Test-Path $vhdx)) {
        Write-Log "File no longer exists: $vhdx" "WARN"
        continue
    }

    # size before (dynamic VHDX Length is physical size on disk)
    $before = (Get-Item -LiteralPath $vhdx).Length
    $totalBefore += $before
    Write-Log ("Size (before): {0:N0} bytes" -f $before)

    # Close users
    Stop-VMsForVHDX -Path $vhdx
    Dismount-IfAttached -Path $vhdx

    # If still locked, optionally kill locking PIDs via handle.exe
    $retries = 0
    while (Test-FileLocked -Path $vhdx -and $retries -lt 5) {
        if ($HandleExe) { Stop-LockingProcesses -Path $vhdx }
        Start-Sleep -Seconds 2
        $retries++
    }
    if (Test-FileLocked -Path $vhdx) {
        Write-Log "File still locked; skipping: $vhdx" "ERROR"
        $failed++
        # keep totalAfter as before for skipped
        $totalAfter += $before
        continue
    }

    # Compact
    $ok = $false
    if (-not $ok) { $ok = Invoke-VHDXOptimization -Path $vhdx }
    if (-not $ok) { $ok = Invoke-DiskPartCompaction -Path $vhdx }

    # Result
    try {
        $after = (Get-Item -LiteralPath $vhdx).Length
    } catch {
        $after = $before
    }
    $totalAfter += $after

    if ($ok) {
        $saved = $before - $after
        Write-Log ("SUCCESS: Compacted. Size (after): {0:N0} bytes, Saved: {1:N0} bytes" -f $after, $saved)
        $success++
    } else {
        Write-Log "FAILED to compact: $vhdx" "ERROR"
        $failed++
    }
}

Write-Log "---------------- Summary ----------------"
Write-Log ("Files processed: {0}, Success: {1}, Failed/Skipped: {2}" -f $allVhdx.Count, $success, $failed)
Write-Log ("Total size before: {0:N0} bytes" -f $totalBefore)
Write-Log ("Total size after : {0:N0} bytes" -f $totalAfter)
Write-Log ("Total saved      : {0:N0} bytes" -f ($totalBefore - $totalAfter))
Write-Log "Detailed log: $LogPath"
