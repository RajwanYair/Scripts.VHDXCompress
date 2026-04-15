# VHDX Compression Tool

**Enterprise-grade VHDX file compression with modern Python architecture and dual GUI interfaces**

## 🎯 Overview

The VHDX Compression Tool is a comprehensive solution for discovering, analyzing, and compressing Virtual Hard Disk (VHDX) files across Windows and Linux systems. It features both desktop (tkinter) and web (FastAPI) interfaces, providing flexibility for different deployment scenarios while maintaining all functionality through a robust command-line interface.

## ✨ Features

### 🔍 **Smart File Discovery**
- Automatic VHDX file detection across all system drives
- WSL and UWP application VHDX support
- Configurable exclusion patterns and size filters
- Real-time file usage detection

### 🛡️ **Safe VM Management**
- Intelligent virtual machine detection and management
- Graceful VM shutdown before compression
- Automatic VM restart after successful compression
- Lock detection and resolution

### �️ **Multi-Method Compression**
- Windows: Hyper-V PowerShell cmdlets with DiskPart fallback
- Linux: qemu-img integration with VBoxManage support
- Intelligent method selection and automatic fallback
- Comprehensive error handling and recovery

### 🎮 **Dual GUI Interfaces**
- **Desktop GUI**: Native tkinter interface for local use
- **Web GUI**: FastAPI-based browser interface for remote access
- Real-time progress updates and status monitoring
- Complete configuration management through GUI

### ⚡ **Performance & Reliability**
- Parallel processing with configurable job limits
- Progress tracking with tqdm integration
- Graceful signal handling (SIGTERM/SIGINT)
- Comprehensive logging and audit trails
- Backup creation with hardlink support

### 🔧 **Enterprise Features**
- YAML-based configuration management
- Cross-platform compatibility (Windows/Linux)
- Comprehensive unit testing framework
- Production-ready deployment tools
- REST API for integration scenarios

## 🚀 Quick Start

### Installation

```bash
# Clone or download the project
git clone <repository-url>
cd Scripts.VHDXCompress

# Install Python dependencies
pip install -r requirements.txt

# For Linux: Install system dependencies
sudo apt update
sudo apt install qemu-utils  # For VHDX compression support
```

### Basic Usage

```bash
# Launch desktop GUI
python vhdx-compress.py --gui

# Launch web interface
python vhdx-compress.py --web-gui

# Command line scanning
python vhdx-compress.py --scan

# Compress files with dry run first
python vhdx-compress.py --dry-run
python vhdx-compress.py --compress --force

# Use custom configuration
python vhdx-compress.py --config custom-settings.yaml --scan
```

## 🏗️ Architecture

### Project Structure

```
Scripts.VHDXCompress/
├── vhdx-compress.py           # Main execution file
├── README.md                  # This documentation
├── requirements.txt           # Python dependencies
├── PROJECT_SPEC_PROMPT.md     # Generic project specification
│
├── src/                       # Core source code
│   ├── core/                  # Main application logic
│   │   └── main.py           # VHDXCompressionTool class
│   └── utils/                 # Utility modules
│       ├── config.py         # Configuration management
│       └── logger.py         # Logging utilities
│
├── gui/                       # User interfaces
│   ├── tkinter_gui.py        # Desktop GUI implementation
│   └── web_gui.py            # FastAPI web interface
│
├── cli/                       # Command-line interface
│   └── cli_interface.py      # CLI implementation
│
├── config/                    # Configuration files
│   ├── settings.yaml         # Main configuration
│   └── settings.ini          # Legacy PowerShell config
│
├── tests/                     # Test suite
│   ├── test_vhdx_tool.py     # Unit tests
│   └── run_tests.py          # Test runner
│
├── docs/                      # Documentation (legacy)
├── build/                     # Build scripts (legacy PowerShell)
├── tools/                     # Development tools (legacy)
├── templates/                 # Configuration templates (legacy)
└── archive/                   # Archived PowerShell versions
```

## Support

- **Logs**: Check `logs\` directory for detailed execution logs
- **Dry Run**: Use `-DryRun` parameter to test safely
- **Documentation**: See `documentation\` for complete guides
- **Troubleshooting**: Review log files for specific error details

---

**Version**: 4.0.1 - Production Ready with WSL Support  
**License**: Free for personal and commercial use  
**Status**: ✅ Enterprise Production Ready