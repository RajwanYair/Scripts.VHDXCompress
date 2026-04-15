"""
Test runner and validation script for VHDX Compression Tool
"""

import sys
import os
import subprocess
from pathlib import Path


def run_tests():
    """Run all tests and return success status."""
    try:
        # Change to project root directory
        project_root = Path(__file__).parent.parent
        os.chdir(project_root)
        
        # Run pytest with coverage if available
        cmd = [sys.executable, "-m", "pytest", "tests/", "-v", "--tb=short"]
        
        # Try to add coverage if pytest-cov is available
        try:
            import pytest_cov
            cmd.extend(["--cov=src", "--cov-report=term-missing"])
        except ImportError:
            print("pytest-cov not available, running without coverage")
        
        result = subprocess.run(cmd, capture_output=True, text=True)
        
        print(result.stdout)
        if result.stderr:
            print("STDERR:", result.stderr)
        
        return result.returncode == 0
        
    except FileNotFoundError:
        print("pytest not found. Install with: pip install pytest")
        return False


def validate_imports():
    """Validate that all modules can be imported."""
    print("Validating imports...")
    
    # Add project root to Python path
    project_root = Path(__file__).parent.parent
    sys.path.insert(0, str(project_root))
    
    modules_to_test = [
        "src.core.main",
        "src.utils.config",
        "src.utils.logger",
        "cli.cli_interface",
        "gui.tkinter_gui",
        "gui.web_gui"
    ]
    
    failed_imports = []
    
    for module in modules_to_test:
        try:
            __import__(module)
            print(f"✓ {module}")
        except ImportError as e:
            print(f"✗ {module}: {e}")
            failed_imports.append(module)
    
    return len(failed_imports) == 0


def check_dependencies():
    """Check if required dependencies are installed."""
    print("Checking dependencies...")
    
    required_packages = [
        "yaml",
        "tqdm",
        "fastapi",
        "uvicorn"
    ]
    
    missing_packages = []
    
    for package in required_packages:
        try:
            __import__(package)
            print(f"✓ {package}")
        except ImportError:
            print(f"✗ {package}")
            missing_packages.append(package)
    
    if missing_packages:
        print(f"\\nMissing packages: {', '.join(missing_packages)}")
        print("Install with: pip install " + " ".join(missing_packages))
        return False
    
    return True


def validate_configuration():
    """Validate configuration files."""
    print("Validating configuration...")
    
    # Add project root to Python path
    project_root = Path(__file__).parent.parent
    sys.path.insert(0, str(project_root))
    
    try:
        from src.utils.config import load_config, validate_config
        
        config_path = Path("config/settings.yaml")
        if not config_path.exists():
            print("✗ Configuration file not found")
            return False
        
        config = load_config(config_path)
        validate_config(config)
        print("✓ Configuration file is valid")
        return True
        
    except Exception as e:
        print(f"✗ Configuration validation failed: {e}")
        return False


def main():
    """Main validation function."""
    print("VHDX Compression Tool - Validation Suite")
    print("=" * 50)
    
    # Change to project directory
    project_root = Path(__file__).parent
    os.chdir(project_root)
    
    # Add project to Python path
    sys.path.insert(0, str(project_root))
    
    success = True
    
    # Check dependencies
    if not check_dependencies():
        success = False
    
    print()
    
    # Validate imports
    if not validate_imports():
        success = False
    
    print()
    
    # Validate configuration
    if not validate_configuration():
        success = False
    
    print()
    
    # Run tests
    if not run_tests():
        success = False
    
    print()
    print("=" * 50)
    
    if success:
        print("✅ All validations passed!")
        return 0
    else:
        print("❌ Some validations failed!")
        return 1


if __name__ == "__main__":
    sys.exit(main())