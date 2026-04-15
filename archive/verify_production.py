#!/usr/bin/env python3
"""
Production readiness verification for VHDX Compression Tool
"""

import sys
import os
import subprocess
import json
from pathlib import Path


def run_command(cmd, description):
    """Run command and return success status."""
    print(f"Testing: {description}...")
    try:
        result = subprocess.run(cmd, capture_output=True, text=True, shell=True)
        if result.returncode == 0:
            print(f"  [PASS] {description} - PASS")
            return True
        else:
            print(f"  [FAIL] {description} - FAIL")
            if result.stderr:
                print(f"     Error: {result.stderr.strip()}")
            return False
    except Exception as e:
        print(f"  [FAIL] {description} - ERROR: {e}")
        return False


def verify_imports():
    """Verify all critical imports work."""
    print("\n[Scan] Verifying imports...")
    
    # Add project root to path
    project_root = Path(__file__).parent
    sys.path.insert(0, str(project_root))
    
    imports_to_test = [
        ("src.core.main", "Core compression engine"),
        ("src.utils.config", "Configuration management"),
        ("src.utils.logger", "Logging system"), 
        ("cli.cli_interface", "CLI interface"),
        ("gui.tkinter_gui", "Desktop GUI"),
        ("gui.web_gui", "Web GUI")
    ]
    
    all_passed = True
    
    for module_name, description in imports_to_test:
        try:
            __import__(module_name)
            print(f"  [PASS] {description} - PASS")
        except ImportError as e:
            print(f"  [FAIL] {description} - FAIL: {e}")
            all_passed = False
    
    return all_passed


def test_cli_functions():
    """Test key CLI functions."""
    print("\n🖥️  Testing CLI functions...")
    
    python_cmd = '"C:/Program Files/Python314/python.exe"'
    
    tests = [
        (f"{python_cmd} vhdx-compress.py --help", "Help command"),
        (f"{python_cmd} vhdx-compress.py --scan --dry-run --verbose", "Scan with dry-run"),
    ]
    
    all_passed = True
    for cmd, desc in tests:
        if not run_command(cmd, desc):
            all_passed = False
    
    return all_passed


def check_project_structure():
    """Check project structure integrity."""
    print("\n🏗️  Checking project structure...")
    
    required_files = [
        "vhdx-compress.py",
        "README.md",
        "requirements.txt",
        "PROJECT_SPEC_PROMPT.md",
        "config/settings.yaml",
        "src/core/main.py",
        "src/utils/config.py",
        "src/utils/logger.py",
        "cli/cli_interface.py",
        "gui/tkinter_gui.py",
        "gui/web_gui.py",
        "tests/test_vhdx_tool.py"
    ]
    
    all_passed = True
    
    for file_path in required_files:
        if Path(file_path).exists():
            print(f"  [PASS] {file_path} - EXISTS")
        else:
            print(f"  [FAIL] {file_path} - MISSING")
            all_passed = False
    
    return all_passed


def check_configuration():
    """Check configuration system."""
    print("\n[Settings]  Testing configuration system...")
    
    try:
        from src.utils.config import load_config, get_default_config
        
        # Test default config
        default_config = get_default_config()
        print("  [PASS] Default configuration - PASS")
        
        # Test YAML config loading
        config_path = Path("config/settings.yaml")
        if config_path.exists():
            config = load_config(config_path)
            print("  [PASS] YAML configuration loading - PASS")
        else:
            print("  [FAIL] YAML configuration file - MISSING")
            return False
            
        return True
        
    except Exception as e:
        print(f"  [FAIL] Configuration system - ERROR: {e}")
        return False


def generate_production_report():
    """Generate final production readiness report."""
    print("\n" + "="*60)
    print("🚀 PRODUCTION READINESS REPORT")
    print("="*60)
    
    # Run all checks
    checks = [
        (check_project_structure, "Project Structure"),
        (verify_imports, "Module Imports"), 
        (check_configuration, "Configuration System"),
        (test_cli_functions, "CLI Functions")
    ]
    
    results = {}
    overall_success = True
    
    for check_func, check_name in checks:
        results[check_name] = check_func()
        if not results[check_name]:
            overall_success = False
    
    print(f"\n[Profiles] FINAL RESULTS:")
    print("-" * 40)
    
    for check_name, passed in results.items():
        status = "[PASS] PASS" if passed else "[FAIL] FAIL"
        print(f"{check_name:<25} {status}")
    
    print("-" * 40)
    
    if overall_success:
        print("[Success] PROJECT IS PRODUCTION READY! [Success]")
        print("\nQuick Start Commands:")
        print('  Desktop GUI:  python vhdx-compress.py --gui')
        print('  Web GUI:      python vhdx-compress.py --web-gui') 
        print('  CLI Scan:     python vhdx-compress.py --scan --dry-run')
        print('  Full Compress: python vhdx-compress.py --compress --backup')
        
        return True
    else:
        print("[FAIL] PRODUCTION READINESS ISSUES DETECTED")
        print("Please review the failed checks above.")
        
        return False


def main():
    """Main verification function."""
    print("VHDX Compression Tool - Production Verification")
    print("=" * 60)
    
    # Change to project directory
    os.chdir(Path(__file__).parent)
    
    success = generate_production_report()
    
    return 0 if success else 1


if __name__ == "__main__":
    exit_code = main()
    exit(exit_code)