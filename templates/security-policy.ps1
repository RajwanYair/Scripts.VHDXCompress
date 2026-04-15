# VHDX Compression Tool - Security Hardening
# PowerShell execution policy and security configuration

#Requires -Version 5.1
#Requires -RunAsAdministrator

<#
.SYNOPSIS
    Security hardening script for VHDX Compression Tool deployment

.DESCRIPTION
    Configures PowerShell execution policies, security settings, and audit trails
    for secure deployment of the VHDX Compression Tool in enterprise environments.
    
.PARAMETER Apply
    Apply the security hardening settings
    
.PARAMETER Audit
    Show current security settings without making changes
    
.PARAMETER SetExecutionPolicy
    Set PowerShell execution policy
    
.PARAMETER EnableAuditTrail
    Enable comprehensive audit logging
#>

[CmdletBinding()]
param(
    [switch]$Apply,
    [switch]$Audit,
    [ValidateSet('Restricted', 'AllSigned', 'RemoteSigned', 'Unrestricted')]
    [string]$SetExecutionPolicy = 'RemoteSigned',
    [switch]$EnableAuditTrail
)

function Write-SecurityLog {
    param(
        [string]$Message,
        [ValidateSet('Info', 'Success', 'Warning', 'Error')]
        [string]$Level = 'Info'
    )
    
    $color = switch ($Level) {
        'Success' { 'Green' }
        'Warning' { 'Yellow' }
        'Error' { 'Red' }
        default { 'White' }
    }
    
    Write-Host "[SECURITY] $Message" -ForegroundColor $color
}

function Test-CurrentSecurity {
    Write-SecurityLog "=== Current Security Configuration ===" "Info"
    
    # Execution Policy
    $executionPolicy = Get-ExecutionPolicy
    Write-SecurityLog "PowerShell Execution Policy: $executionPolicy" "Info"
    
    if ($executionPolicy -eq 'Unrestricted') {
    Write-SecurityLog "WARNING: Unrestricted execution policy detected" "Warning"
    }
    
    # PowerShell version
    Write-SecurityLog "PowerShell Version: $($PSVersionTable.PSVersion)" "Info"
    
    # Security modules
    $securityModules = @('Microsoft.PowerShell.Security', 'Microsoft.PowerShell.Utility')
    foreach ($module in $securityModules) {
        if (Get-Module -Name $module -ListAvailable) {
            Write-SecurityLog "Security module available: $module" "Success"
        } else {
            Write-SecurityLog "Security module missing: $module" "Error"
        }
    }
    
    # Script signing capability
    try {
        $cert = Get-ChildItem Cert:\CurrentUser\My -CodeSigningCert | Select-Object -First 1
        if ($cert) {
            Write-SecurityLog "Code signing certificate available" "Success"
        } else {
            Write-SecurityLog "No code signing certificate found" "Warning"
        }
    } catch {
    Write-SecurityLog "Could not check code signing certificates" "Warning"
    }
    
    # Audit settings
    $auditPolicy = auditpol /get /category:"Object Access" 2>$null
    if ($auditPolicy) {
    Write-SecurityLog "Audit policy configuration available" "Success"
    } else {
    Write-SecurityLog "Could not retrieve audit policy" "Warning"
    }
}

function Set-PowerShellSecurity {
    if (-not $Apply) {
        Write-SecurityLog "DRY RUN: Would set execution policy to $SetExecutionPolicy" "Info"
        return
    }
    
    Write-SecurityLog "Configuring PowerShell security settings..." "Info"
    
    try {
        Set-ExecutionPolicy -ExecutionPolicy $SetExecutionPolicy -Scope LocalMachine -Force
    Write-SecurityLog "Execution policy set to: $SetExecutionPolicy" "Success"
    } catch {
    Write-SecurityLog "Failed to set execution policy: $($_.Exception.Message)" "Error"
    }
    
    # Configure PowerShell logging
    try {
        $regPath = "HKLM:\SOFTWARE\Policies\Microsoft\Windows\PowerShell\ModuleLogging"
        if (-not (Test-Path $regPath)) {
            New-Item -Path $regPath -Force | Out-Null
        }
        Set-ItemProperty -Path $regPath -Name "EnableModuleLogging" -Value 1 -Type DWord
        
        $regPath2 = "HKLM:\SOFTWARE\Policies\Microsoft\Windows\PowerShell\ScriptBlockLogging"
        if (-not (Test-Path $regPath2)) {
            New-Item -Path $regPath2 -Force | Out-Null
        }
        Set-ItemProperty -Path $regPath2 -Name "EnableScriptBlockLogging" -Value 1 -Type DWord
        
    Write-SecurityLog "PowerShell logging enabled" "Success"
    } catch {
    Write-SecurityLog "Failed to enable PowerShell logging: $($_.Exception.Message)" "Error"
    }
}

function Enable-AuditTrail {
    if (-not $EnableAuditTrail) {
        return
    }
    
    Write-SecurityLog "Enabling audit trail..." "Info"
    
    if (-not $Apply) {
        Write-SecurityLog "DRY RUN: Would enable comprehensive audit logging" "Info"
        return
    }
    
    try {
        # Enable file access auditing
        auditpol /set /subcategory:"File System" /success:enable /failure:enable 2>$null | Out-Null
        
        # Enable process tracking
        auditpol /set /subcategory:"Process Creation" /success:enable /failure:enable 2>$null | Out-Null
        
        # Enable PowerShell operational logging
        $logName = "Microsoft-Windows-PowerShell/Operational"
        wevtutil sl $logName /e:true /ms:50331648 2>$null | Out-Null
        
    Write-SecurityLog "Audit trail enabled" "Success"
    } catch {
    Write-SecurityLog "Failed to enable audit trail: $($_.Exception.Message)" "Error"
    }
}

function Set-FilePermissions {
    param([string]$TargetPath)
    
    if (-not $Apply) {
        Write-SecurityLog "DRY RUN: Would secure file permissions for $TargetPath" "Info"
        return
    }
    
    Write-SecurityLog "Securing file permissions..." "Info"
    
    try {
        if (Test-Path $TargetPath) {
            # Remove inheritance and explicit permissions for Users group
            $acl = Get-Acl $TargetPath
            $acl.SetAccessRuleProtection($true, $false)
            
            # Add explicit permissions for Administrators and SYSTEM only
            $adminSid = New-Object System.Security.Principal.SecurityIdentifier 'S-1-5-32-544'
            $systemSid = New-Object System.Security.Principal.SecurityIdentifier 'S-1-5-18'
            
            $adminAccess = New-Object System.Security.AccessControl.FileSystemAccessRule($adminSid, 'FullControl', 'ContainerInherit,ObjectInherit', 'None', 'Allow')
            $systemAccess = New-Object System.Security.AccessControl.FileSystemAccessRule($systemSid, 'FullControl', 'ContainerInherit,ObjectInherit', 'None', 'Allow')
            
            $acl.SetAccessRule($adminAccess)
            $acl.SetAccessRule($systemAccess)
            
            Set-Acl -Path $TargetPath -AclObject $acl
            Write-SecurityLog "File permissions secured for $TargetPath" "Success"
        }
    } catch {
    Write-SecurityLog "Failed to secure file permissions: $($_.Exception.Message)" "Error"
    }
}

function New-SecurityReport {
    $reportPath = Join-Path $env:TEMP "VHDX_Security_Report_$(Get-Date -Format 'yyyyMMdd_HHmmss').txt"
    
    $report = @"
VHDX Compression Tool - Security Configuration Report
Generated: $(Get-Date)

PowerShell Information:
- Version: $($PSVersionTable.PSVersion)
- Execution Policy: $(Get-ExecutionPolicy)
- CLR Version: $($PSVersionTable.CLRVersion)

Security Modules:
$(Get-Module -Name 'Microsoft.PowerShell.*' -ListAvailable | ForEach-Object { "- $($_.Name) $($_.Version)" })

Administrator Status: $(([Security.Principal.WindowsPrincipal][Security.Principal.WindowsIdentity]::GetCurrent()).IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator))

Audit Policy Status:
$(auditpol /get /category:"Object Access" 2>$null | Out-String)

Registry Security Settings:
$(if (Test-Path "HKLM:\SOFTWARE\Policies\Microsoft\Windows\PowerShell") { "PowerShell policies configured" } else { "No PowerShell policies found" })

Code Signing Certificates:
$(Get-ChildItem Cert:\CurrentUser\My -CodeSigningCert | Select-Object Subject, NotAfter | Out-String)

Event Log Configuration:
$(Get-WinEvent -ListLog "Microsoft-Windows-PowerShell/Operational" -ErrorAction SilentlyContinue | Select-Object LogName, IsEnabled, MaximumSizeInBytes | Out-String)
"@
    
    Set-Content -Path $reportPath -Value $report
    Write-SecurityLog "Security report generated: $reportPath" "Success"
    return $reportPath
}

# Main execution
Write-SecurityLog "VHDX Compression Tool - Security Hardening Script" "Info"

if ($Audit -or (-not $Apply)) {
    Test-CurrentSecurity
    $reportPath = New-SecurityReport
    Write-SecurityLog "Security audit completed. Report saved to: $reportPath" "Info"
}

if ($Apply) {
    Write-SecurityLog "Applying security hardening..." "Info"
    Set-PowerShellSecurity
    Enable-AuditTrail
    
    # Secure common installation paths
    $commonPaths = @(
        "C:\Program Files\VHDXCompressionTool",
        "C:\Scripts\VHDXCompress",
        "$env:ProgramData\VHDXCompressionTool"
    )
    
    foreach ($path in $commonPaths) {
        Set-FilePermissions -TargetPath $path
    }
    
    Write-SecurityLog "Security hardening completed!" "Success"
    Write-SecurityLog "Please review the security report and test the configuration." "Info"
}

Write-SecurityLog "Security configuration completed." "Info"