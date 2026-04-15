# Enhanced VHDX Compression Tool

A comprehensive PowerShell solution for automatically discovering and compressing VHDX files on Windows systems, with enhanced features for enterprise environments.

## 🚀 Key Features

### Core Functionality
- **Automatic VHDX Discovery**: Recursively scans specified drives or all system drives
- **Smart VM Management**: Automatically stops Hyper-V VMs using target VHDX files
- **Multiple Compression Methods**: Uses Optimize-VHD (preferred) with DiskPart fallback
- **File Lock Resolution**: Integrates with Sysinternals handle.exe to force-unlock files
- **Comprehensive Logging**: Detailed execution logs with multiple severity levels

### Enhanced Features (v2.0)
- **Parallel Processing**: Process multiple VHDX files simultaneously for better performance
- **Backup & Restore**: Optional backup creation with automatic rollback on failure
- **Dry Run Mode**: Simulate compression operations without making changes
- **Progress Tracking**: Real-time progress indicators and detailed statistics
- **Advanced Filtering**: Filter by file size, path patterns, and drive types
- **Interactive Launcher**: User-friendly batch file with menu-driven options
- **Configuration Management**: Customizable settings via configuration file

## 📋 Prerequisites

### System Requirements
- Windows 10/11 or Windows Server 2016+
- PowerShell 5.1 or later (PowerShell 7+ recommended)
- Administrator privileges
- Hyper-V PowerShell module (optional, for VM management)

### Recommended Tools
- **Sysinternals Handle.exe**: For force-unlocking files
- **Sufficient free disk space**: For backup creation (if enabled)

## 🛠️ Installation

1. **Download Files**: Copy all files to your desired directory
2. **Set Execution Policy** (if needed):
   ```powershell
   Set-ExecutionPolicy -ExecutionPolicy RemoteSigned -Scope CurrentUser
   ```
3. **Optional**: Download handle.exe from Microsoft Sysinternals

## 📖 Usage

### Quick Start
```batch
# Run with interactive menu
Run_CompressVHDX_Enhanced.cmd

# Or use the original simple launcher
Run_CompressVHDX.cmd
```

### PowerShell Direct Usage
```powershell
# Basic usage (scan all drives)
.\Compress-AllVHDX-Enhanced.ps1

# Dry run to see what would be compressed
.\Compress-AllVHDX-Enhanced.ps1 -DryRun -ShowProgress

# Safe run with backups enabled
.\Compress-AllVHDX-Enhanced.ps1 -CreateBackup -ShowProgress

# Parallel processing for better performance
.\Compress-AllVHDX-Enhanced.ps1 -Parallel -MaxParallelJobs 4

# Custom paths and settings
.\Compress-AllVHDX-Enhanced.ps1 -RootPaths "C:\VMs","D:\Hyper-V" -MinFileSizeGB 1.0 -HandleExe "C:\Tools\handle.exe"
```

### Common Parameters

| Parameter | Description | Example |
|-----------|-------------|---------|
| `-RootPaths` | Specific paths to scan | `-RootPaths "C:\VMs","D:\VHDs"` |
| `-SkipPaths` | Patterns to exclude | `-SkipPaths "\Backup\","\Archive\"` |
| `-MinFileSizeGB` | Minimum file size to process | `-MinFileSizeGB 0.5` |
| `-DryRun` | Simulate without changes | `-DryRun` |
| `-CreateBackup` | Enable backup creation | `-CreateBackup` |
| `-Parallel` | Enable parallel processing | `-Parallel` |
| `-ShowProgress` | Display progress bars | `-ShowProgress` |
| `-HandleExe` | Path to handle.exe | `-HandleExe "C:\Tools\handle.exe"` |

## 🔧 Configuration

### Configuration File (config.ini)
Customize default behavior by editing `config.ini`:

```ini
[General]
MinFileSizeGB = 0.1
MaxRetries = 5
ShowProgress = true

[Performance]
EnableParallel = false
MaxParallelJobs = 2

[Compression]
CreateBackupByDefault = false
PreferredMethod = "Auto"
```

### Environment-Specific Settings
- **Development**: Use `-DryRun` and `-ShowProgress` for testing
- **Production**: Enable `-CreateBackup` for safety
- **High-Performance**: Use `-Parallel` with appropriate `-MaxParallelJobs`

## 📊 Output and Logging

### Log Files
- **Location**: `%TEMP%\Compress-VHDX_yyyyMMdd_HHmmss.log`
- **Content**: Detailed execution log with timestamps and severity levels
- **Retention**: Configurable automatic cleanup

### Console Output
```
[2025-09-29 10:30:15.123] [INFO] Starting VHDX compaction script
[2025-09-29 10:30:16.456] [INFO] Found 5 VHDX files matching criteria
[2025-09-29 10:30:45.789] [SUCCESS] Compression successful with OptimizeVHD
[2025-09-29 10:30:45.790] [SUCCESS] Size reduction: 1,024.5 MB (25.3%)
```

### Summary Report
```
==================== COMPRESSION SUMMARY ====================
Execution Time: 00:15:32
Files Processed: 5
Files Succeeded: 4
Files Failed: 1
Total Size Before: 12.5 GB
Total Size After: 8.2 GB
Total Space Saved: 4.3 GB (34.4%)
=============================================================
```

## 🛡️ Safety Features

### Automatic Backups
- Creates hardlinks when possible (same volume) for space efficiency
- Falls back to file copy for cross-volume operations
- Automatic restoration on compression failure
- Configurable backup retention

### VM Protection
- Graceful VM shutdown before processing
- Force shutdown with timeout if graceful fails
- Verification of VM state before proceeding
- Support for multiple VMs using the same VHDX

### File Integrity
- File lock detection and resolution
- Process identification and safe termination
- Verification of file accessibility before compression
- Error recovery and rollback mechanisms

## 🔍 Troubleshooting

### Common Issues

**"Access Denied" Errors**
- Ensure running as Administrator
- Check if files are in use by VMs or applications
- Use `-HandleExe` parameter for force unlocking

**Compression Fails**
- Verify VHDX file is not corrupted
- Check available disk space
- Ensure Hyper-V tools are installed

**Performance Issues**
- Adjust `-MaxParallelJobs` based on system resources
- Use `-MinFileSizeGB` to skip small files
- Consider running during off-peak hours

### Debug Mode
```powershell
.\Compress-AllVHDX-Enhanced.ps1 -Verbose -ShowProgress -DryRun
```

### Log Analysis
Check the log file for detailed error information:
```powershell
Get-Content "$env:TEMP\Compress-VHDX_*.log" | Where-Object { $_ -match "ERROR|WARN" }
```

## 🔄 Version Comparison

| Feature | Original v1.0 | Enhanced v2.0 |
|---------|---------------|---------------|
| Basic compression | ✅ | ✅ |
| VM management | ✅ | ✅ Enhanced |
| Parallel processing | ❌ | ✅ |
| Backup/restore | ❌ | ✅ |
| Dry run mode | ❌ | ✅ |
| Progress tracking | ❌ | ✅ |
| Configuration file | ❌ | ✅ |
| Interactive launcher | ❌ | ✅ |
| Advanced logging | Basic | ✅ Enhanced |

## 📈 Performance Guidelines

### System Resources
- **RAM**: Minimum 4GB, recommended 8GB+ for parallel processing
- **CPU**: Multi-core recommended for parallel operations
- **Disk**: SSD recommended for better I/O performance
- **Free Space**: 20% of total VHDX size for safe operations

### Optimization Tips
1. **Use Parallel Processing**: For multiple large files
2. **Enable Progress Display**: For long-running operations
3. **Set Appropriate Filters**: Skip unnecessary small files
4. **Schedule During Off-Hours**: Minimize impact on active VMs
5. **Monitor System Resources**: Adjust parallel job count as needed

## 🤝 Contributing

### Reporting Issues
- Provide detailed error messages and log files
- Include system information (OS, PowerShell version, Hyper-V status)
- Describe steps to reproduce the issue

### Feature Requests
- Explain the use case and expected behavior
- Consider backward compatibility requirements
- Provide implementation suggestions if possible

## 📝 License

This tool is provided as-is for educational and administrative purposes. Use at your own risk and always test in non-production environments first.

## 🔗 Related Tools

- **Microsoft Sysinternals Handle**: https://docs.microsoft.com/en-us/sysinternals/downloads/handle
- **Hyper-V PowerShell Module**: Part of Windows RSAT or Hyper-V feature
- **VHDX Documentation**: https://docs.microsoft.com/en-us/previous-versions/windows/it-pro/windows-server-2012-R2-and-2012/hh831446(v=ws.11)

---

**Last Updated**: September 2025  
**Version**: 2.0 Enhanced  
**Compatibility**: Windows 10/11, Windows Server 2016+