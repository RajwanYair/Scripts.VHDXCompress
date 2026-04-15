# Changelog

All notable changes to the VHDX Compression Tool will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.0.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [4.0.2] - 2025-09-29

### Fixed
- **Write-Log Empty String Error**: Fixed critical error "Cannot bind argument to parameter 'Message' because it is an empty string"
  - Enhanced `Write-Log` function to accept empty strings using `[AllowEmptyString()]` attribute
  - Added automatic handling of empty strings by converting them to single space for proper blank line formatting
  - Prevents parameter binding errors when using `Write-Log "" "INFO"` for blank lines in output formatting
  - Improved robustness of logging function for better error handling

### Technical Details
- Modified `Write-Log` function parameter validation to accept empty strings
- Added null/empty string handling logic to ensure proper formatting
- Updated error handling to prevent execution failures due to logging issues

## [4.0.1] - 2025-09-29

### Fixed
- **WSL/UWP VHDX Discovery**: Enhanced file discovery to properly find VHDX files in WSL and UWP application directories
  - Added specific search path for `%USERPROFILE%\AppData\Local\Packages\`
  - Resolved issue where WSL VHDX files (like Ubuntu's ext4.vhdx) were not being detected
  - Improved recursive scanning to handle permission-restricted directories
  - Verified compatibility with Windows Subsystem for Linux (WSL) installations

### Technical Details
- Modified `Find-VHDXFiles` function to include additional search paths beyond drive roots
- Enhanced logging to show WSL/UWP path discovery
- Improved error handling for permission-restricted directory access

## [4.0.0] - 2025-09-29

### Added

#### Enterprise Features
- **Build System**: Comprehensive build automation with `build/build.ps1`
- **Testing Framework**: Automated testing suite with `build/test.ps1`
- **Enterprise Deployment**: Automated deployment script `build/deploy.ps1`
- **Security Hardening**: Enterprise security policy script `templates/security-policy.ps1`
- **Performance Templates**: Optimized configuration templates `templates/performance-tuning.ini`

#### Project Structure Improvements
- **PSScriptAnalyzer Integration**: Code quality analysis with custom settings
- **Project Configuration**: Standardized `project.toml` for build metadata
- **Security Documentation**: Comprehensive `SECURITY.md` for vulnerability reporting
- **Version Control**: Proper `.gitignore` for PowerShell projects
- **Template System**: Enterprise configuration templates directory

#### Code Quality Enhancements
- **Static Analysis**: PSScriptAnalyzer configuration for consistent code quality
- **Input Validation**: Enhanced parameter validation and sanitization
- **Error Handling**: Comprehensive error handling with detailed logging
- **Documentation**: Complete inline documentation with examples

#### Security Improvements
- **Audit Trail**: Comprehensive audit logging capabilities
- **Access Control**: Granular file permission management
- **Policy Management**: PowerShell execution policy configuration
- **Vulnerability Management**: Security reporting and response procedures

### Enhanced

#### Core Functionality
- **Drive Detection**: Fixed array handling bug in drive discovery (Issue: "[WARN] Drive not accessible: C")
- **Configuration Parsing**: Enhanced quote removal and error handling
- **Logging System**: Improved log formatting and thread safety
- **VM Management**: Better timeout handling and error recovery

#### Performance Optimizations
- **Parallel Processing**: Improved job management and resource allocation
- **Memory Management**: Optimized memory usage for large file processing
- **I/O Operations**: Enhanced file system operations with better error handling
- **Resource Cleanup**: Proper disposal of system resources

### Fixed

#### Critical Bugs
- **Drive Accessibility**: Fixed PowerShell array handling causing drive detection failures
- **Configuration Loading**: Resolved quote parsing issues in settings.ini
- **Error Logging**: Fixed thread safety issues in concurrent logging
- **VM State Management**: Improved reliability of VM stop/start operations

#### Minor Issues
- **PowerShell Syntax**: Resolved all PSScriptAnalyzer warnings and errors
- **Parameter Validation**: Enhanced input validation with better error messages
- **File Path Handling**: Improved cross-platform path handling
- **Log File Rotation**: Better log file management and cleanup

### Changed

#### Breaking Changes
- **Project Structure**: Reorganized files into logical directories (build/, templates/)
- **Configuration Format**: Enhanced settings.ini with additional options
- **API Changes**: Some internal function signatures changed for better error handling

#### Non-breaking Changes
- **Default Behavior**: Improved default settings for better performance
- **Logging Format**: Enhanced log format with timestamps and severity levels
- **Error Messages**: More descriptive error messages and troubleshooting guidance

### Deprecated

#### Planned Obsolescence
- **Legacy Configurations**: Old config.ini and config_v3.ini (still supported)
- **Old Script Versions**: Previous script versions moved to archive/

### Removed

#### Cleanup
- **Duplicate Files**: Removed redundant configuration files from root directory
- **Obsolete Functions**: Removed unused utility functions
- **Debug Code**: Cleaned up temporary debugging code

### Security

#### Vulnerability Fixes
- **Input Sanitization**: Enhanced input validation to prevent injection attacks
- **File Access**: Improved file access validation to prevent directory traversal
- **Logging Security**: Sanitized log outputs to prevent information disclosure

#### Security Enhancements
- **Audit Logging**: Enhanced audit trail capabilities
- **Access Controls**: Improved permission management
- **Policy Enforcement**: Better PowerShell execution policy handling

## [3.0.0] - Previous Version

### Added
- Parallel processing support
- Enhanced VM management
- Comprehensive logging system
- Configuration file support

### Fixed  
- Multiple PowerShell syntax errors
- VM shutdown reliability issues
- File lock detection problems

## [2.0.0] - Previous Version

### Added
- Hyper-V integration
- Basic error handling
- Simple logging

## [1.0.0] - Initial Version

### Added
- Basic VHDX compression functionality
- Manual execution mode
- Simple file discovery

---

## Migration Guide

### From 3.x to 4.0

1. **File Structure**: Update any hardcoded paths to account for new directory structure
2. **Configuration**: Review and update `config/settings.ini` for new options
3. **Execution**: Update batch files or scheduled tasks to use new parameters
4. **Security**: Review and apply security hardening using `templates/security-policy.ps1`

### Compatibility

- **PowerShell**: Requires PowerShell 5.1 or later
- **Windows**: Windows 10/11 or Windows Server 2016/2019/2022
- **Privileges**: Administrator privileges required
- **Dependencies**: Optional Hyper-V module for optimal performance

### Support

For support with migration or new features:
- Review the updated `README.md`
- Check `SECURITY.md` for security-related questions  
- Use the build system for validation: `.\build\test.ps1`
- Review templates for enterprise deployments