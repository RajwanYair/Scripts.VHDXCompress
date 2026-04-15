# VHDX Compression Tool - Complete Project Documentation

## Overview
Enterprise-ready VHDX compression tool with WSL support, designed for mass deployment and unattended batch processing.

## Version History & Changes

### v4.0.1 (2025-09-29) - WSL/UWP VHDX Discovery Fix
**Fixed:**
- Enhanced file discovery to properly find VHDX files in WSL and UWP application directories
- Added specific search path for `%USERPROFILE%\AppData\Local\Packages\`
- Resolved issue where WSL VHDX files (like Ubuntu's ext4.vhdx) were not being detected
- Modified `Find-VHDXFiles` function to include additional search paths beyond drive roots

### v4.0.0 (2025-09-29) - Enterprise Production Release
**Added:**
- Build System: Comprehensive build automation with `build/build.ps1`
- Testing Framework: Automated testing suite with `build/test.ps1` 
- Enterprise Deployment: Automated deployment script `build/deploy.ps1`
- Security Hardening: Enterprise security policy script
- Performance Templates: Optimized configuration templates
- PSScriptAnalyzer Integration: Code quality analysis
- Project Configuration: Standardized `project.toml`

**Fixed:**
- Drive Detection: Fixed array handling bug in drive discovery
- PowerShell Syntax: Resolved all PSScriptAnalyzer warnings
- VM Management: Enhanced error handling for VM operations
- Performance: Optimized parallel processing and I/O operations

## Security Information

### Execution Policy
- Requires PowerShell ExecutionPolicy: RemoteSigned or Bypass
- Enforces Administrator privileges via `#Requires -RunAsAdministrator`
- Optional code signing support for enterprise environments

### Audit Trail
- Comprehensive logging with severity levels (DEBUG, INFO, WARN, ERROR, SUCCESS)
- Automatic log file creation with timestamp: `compress_YYYYMMDD_HHMMSS.log`
- Complete audit trail of all operations and system changes

### Security Hardening
- Input validation and sanitization for all parameters
- Safe VM management with graceful shutdown procedures
- File lock detection to prevent corruption
- Automatic error recovery and rollback capabilities

### Vulnerability Reporting
Report security vulnerabilities to the development team through:
1. Internal security team channels
2. Detailed log analysis and error reporting
3. Comprehensive testing before production deployment

## Deployment Information

### Production Readiness Status: ✅ READY
- Project structure cleaned and optimized (duplications removed)
- Configuration consolidated into single settings file
- Distribution package created and tested
- Mass deployment system operational

### Deployment Methods
1. **Manual Deployment**: Extract package, run `Run-Batch.cmd`
2. **Automated Deployment**: Use `.\build\deploy.ps1` script
3. **Group Policy**: Deploy via Group Policy Software Installation
4. **SCCM/Intune**: Package ready for enterprise deployment systems

### System Requirements
- OS: Windows 10/11, Windows Server 2016+
- PowerShell: 5.1+ (built-in on supported systems)
- Privileges: Administrator (enforced by script)
- Dependencies: None required (Hyper-V module optional)

### Safety Features for Production
- Administrator validation enforced at script level
- Dry-run mode for testing before production deployment
- Comprehensive logging with full audit trail
- Error recovery with automatic rollback on failures
- VM safety with automatic VM management
- Configuration validation on startup

## Project Structure

### Current Clean Structure (Production Ready)
```
Scripts.VHDXCompress/
├── Compress-VHDX.ps1          # Main script (933 lines, optimized)
├── README.md                  # Production documentation
├── Run-Batch.cmd              # Batch launcher
├── config/                    # Configuration
│   └── settings.ini           # Unified configuration
├── templates/                 # Enterprise templates
│   ├── performance-tuning.ini
│   ├── security-policy.ps1
│   └── README.md
├── build/                     # Build & deployment
│   ├── build.ps1
│   ├── test.ps1
│   ├── deploy.ps1
│   └── README.md
├── tools/                     # Development tools
│   ├── project.toml
│   ├── PSScriptAnalyzerSettings.psd1
│   ├── validate-project.ps1
│   └── .gitignore
├── documentation/             # Complete documentation
├── archive/                   # Legacy versions
├── releases/                  # Distribution packages
└── logs/                      # Runtime logs
```

### Cleanup Summary
**Removed Duplications:**
- Config files: Consolidated `config.ini` and `config_v3.ini` into `settings.ini`
- Documentation: Merged multiple documentation files into unified guides
- Root directory: Moved 15+ files to organized subdirectories
- Build files: Removed broken/duplicate build scripts

**Consolidated:**
- All documentation in `documentation/` directory
- All development tools in `tools/` directory  
- All releases in `releases/` directory
- Single configuration file: `config/settings.ini`

## Enhancement Summary

### Root Directory Cleanup ✅
- **Clean Root**: Only 3 essential files in root (`Compress-VHDX.ps1`, `README.md`, `Run-Batch.cmd`)
- **Organized Structure**: All other files moved to appropriate subdirectories
- **No Duplications**: Removed all duplicate configurations and documentation

### Script Enhancements ✅
- **Batch Mode Focus**: Designed for unattended execution
- **WSL Support**: Enhanced to find WSL/UWP VHDX files
- **VM Safety**: Comprehensive Hyper-V VM management
- **Parallel Processing**: Configurable multi-threading
- **Error Recovery**: Automatic rollback on failures
- **Audit Logging**: Complete operation history

### Configuration Management ✅
- **Single Config**: Consolidated into `config/settings.ini`
- **Enterprise Ready**: Production-optimized default settings
- **Template System**: Performance and security templates available

## Technical Implementation Details

### WSL/UWP VHDX Discovery Fix
**Problem**: Original script only scanned drive roots, missing WSL files in user directories
**Solution**: Enhanced discovery logic to include `%USERPROFILE%\AppData\Local\Packages\`
**Result**: Now properly detects WSL Ubuntu, Docker Desktop, and other UWP VHDX files

### Performance Optimizations
- **I/O Throttling**: Configurable delay between operations
- **Memory Management**: Optimized for <100MB memory usage
- **Parallel Processing**: Up to 8 parallel jobs supported
- **Progress Tracking**: Real-time progress indication

### Safety Mechanisms
- **VM Detection**: Automatic Hyper-V VM identification
- **Safe Shutdown**: Graceful VM shutdown with forced fallback
- **File Locking**: Detection and handling of locked files
- **Backup Support**: Optional hardlink or copy backups
- **Dry-Run Mode**: Test all operations without changes

---

**Status**: ✅ Enterprise Production Ready  
**Version**: 4.0.1 with WSL Support  
**Last Updated**: September 29, 2025