#!/usr/bin/env python3
"""
Project cleanup and finalization script
Moves legacy files to archive and validates the new structure
"""

import os
import shutil
from pathlib import Path


def move_legacy_files():
    """Move legacy PowerShell files to archive directory."""
    print("Moving legacy files to archive...")
    
    project_root = Path.cwd()
    archive_dir = project_root / "archive"
    
    # Files to move to archive (if they don't already exist there)
    legacy_files = [
        "Compress-VHDX.ps1",
        "Run-Batch.cmd"
    ]
    
    moved_count = 0
    
    for file_name in legacy_files:
        source_file = project_root / file_name
        target_file = archive_dir / file_name
        
        if source_file.exists() and not target_file.exists():
            try:
                shutil.move(str(source_file), str(target_file))
                print(f"[OK] Moved {file_name} to archive/")
                moved_count += 1
            except Exception as e:
                print(f"[FAIL] Failed to move {file_name}: {e}")
        elif not source_file.exists():
            print(f"- {file_name} not found (already moved?)")
        else:
            print(f"- {file_name} already in archive")
    
    print(f"Moved {moved_count} legacy files to archive")


def validate_project_structure():
    """Validate the new project structure."""
    print("\nValidating project structure...")
    
    project_root = Path.cwd()
    
    # Required files and directories
    required_items = {
        # Root files
        "vhdx-compress.py": "file",
        "README.md": "file", 
        "requirements.txt": "file",
        "PROJECT_SPEC_PROMPT.md": "file",
        
        # Directories
        "src": "dir",
        "gui": "dir", 
        "cli": "dir",
        "config": "dir",
        "tests": "dir",
        
        # Core source files
        "src/core/main.py": "file",
        "src/utils/config.py": "file",
        "src/utils/logger.py": "file",
        
        # GUI files
        "gui/tkinter_gui.py": "file",
        "gui/web_gui.py": "file",
        
        # CLI files
        "cli/cli_interface.py": "file",
        
        # Configuration
        "config/settings.yaml": "file",
        
        # Tests
        "tests/test_vhdx_tool.py": "file",
        "tests/run_tests.py": "file"
    }
    
    missing_items = []
    
    for item_path, item_type in required_items.items():
        full_path = project_root / item_path
        
        if item_type == "file":
            if full_path.is_file():
                print(f"[OK] {item_path}")
            else:
                print(f"[FAIL] {item_path} (missing file)")
                missing_items.append(item_path)
        elif item_type == "dir":
            if full_path.is_dir():
                print(f"[OK] {item_path}/")
            else:
                print(f"[FAIL] {item_path}/ (missing directory)")
                missing_items.append(item_path)
    
    return len(missing_items) == 0


def create_init_files():
    """Create missing __init__.py files for Python packages."""
    print("\nCreating __init__.py files...")
    
    project_root = Path.cwd()
    
    # Directories that need __init__.py files
    package_dirs = [
        "src",
        "src/core", 
        "src/utils",
        "gui",
        "cli",
        "tests"
    ]
    
    created_count = 0
    
    for pkg_dir in package_dirs:
        init_file = project_root / pkg_dir / "__init__.py"
        
        if not init_file.exists():
            try:
                init_file.parent.mkdir(parents=True, exist_ok=True)
                init_file.write_text(f'"""\n{pkg_dir.replace("/", " ").title()} module\n"""\n')
                print(f"[OK] Created {pkg_dir}/__init__.py")
                created_count += 1
            except Exception as e:
                print(f"[FAIL] Failed to create {pkg_dir}/__init__.py: {e}")
        else:
            print(f"- {pkg_dir}/__init__.py already exists")
    
    print(f"Created {created_count} __init__.py files")


def clean_root_directory():
    """Clean up root directory by moving non-essential files."""
    print("\nCleaning root directory...")
    
    project_root = Path.cwd()
    
    # Files that should stay in root
    keep_in_root = {
        "vhdx-compress.py",
        "README.md",
        "requirements.txt", 
        "PROJECT_SPEC_PROMPT.md",
        ".gitignore",
        "LICENSE"
    }
    
    # Directories that should stay in root
    keep_dirs = {
        "src", "gui", "cli", "config", "tests", "docs", 
        "build", "tools", "templates", "archive", "dist", 
        ".git", "__pycache__"
    }
    
    moved_count = 0
    
    for item in project_root.iterdir():
        if item.name.startswith('.'):
            continue  # Skip hidden files/dirs
            
        if item.is_file() and item.name not in keep_in_root:
            if item.suffix in ['.ps1', '.cmd', '.bat']:
                # Move PowerShell/batch files to archive
                archive_dir = project_root / "archive"
                archive_dir.mkdir(exist_ok=True)
                
                target_path = archive_dir / item.name
                if not target_path.exists():
                    try:
                        shutil.move(str(item), str(target_path))
                        print(f"[OK] Moved {item.name} to archive/")
                        moved_count += 1
                    except Exception as e:
                        print(f"[FAIL] Failed to move {item.name}: {e}")
        
        elif item.is_dir() and item.name not in keep_dirs:
            print(f"- Directory {item.name}/ left in place (review manually)")
    
    print(f"Moved {moved_count} files during cleanup")


def generate_project_summary():
    """Generate a project summary report."""
    print("\nProject Summary:")
    print("=" * 50)
    
    project_root = Path.cwd()
    
    # Count files by type
    python_files = len(list(project_root.rglob("*.py")))
    yaml_files = len(list(project_root.rglob("*.yaml"))) 
    test_files = len(list((project_root / "tests").glob("*.py"))) if (project_root / "tests").exists() else 0
    archive_files = len(list((project_root / "archive").iterdir())) if (project_root / "archive").exists() else 0
    
    print(f"Python source files: {python_files}")
    print(f"YAML config files: {yaml_files}")
    print(f"Test files: {test_files}")
    print(f"Archived files: {archive_files}")
    
    # Check main executable
    main_exec = project_root / "vhdx-compress.py"
    if main_exec.exists():
        print(f"[OK] Main executable: {main_exec.name}")
    else:
        print("[FAIL] Main executable not found")
    
    # Check configuration
    config_file = project_root / "config" / "settings.yaml"
    if config_file.exists():
        print(f"[OK] Configuration: {config_file}")
    else:
        print("[FAIL] Configuration file not found")
    
    # Project stats
    total_lines = 0
    for py_file in project_root.rglob("*.py"):
        if "archive" not in str(py_file) and "__pycache__" not in str(py_file):
            try:
                total_lines += len(py_file.read_text(encoding='utf-8').splitlines())
            except:
                pass
    
    print(f"Total lines of Python code: {total_lines}")
    
    print("\n[Success] Project transformation completed!")
    print("💻 Desktop GUI: python vhdx-compress.py --gui")
    print("🌐 Web GUI: python vhdx-compress.py --web-gui")
    print("⚡ CLI: python vhdx-compress.py --scan")


def main():
    """Main cleanup and validation function."""
    print("VHDX Compression Tool - Project Finalization")
    print("=" * 50)
    
    try:
        # Step 1: Move legacy files
        move_legacy_files()
        
        # Step 2: Create __init__.py files
        create_init_files()
        
        # Step 3: Clean root directory
        clean_root_directory()
        
        # Step 4: Validate structure
        structure_valid = validate_project_structure()
        
        # Step 5: Generate summary
        generate_project_summary()
        
        if structure_valid:
            print("\n[PASS] Project finalization completed successfully!")
            print("\nNext steps:")
            print("1. Install dependencies: pip install -r requirements.txt")
            print("2. Run tests: python tests/run_tests.py")
            print("3. Launch application: python vhdx-compress.py --gui")
            return 0
        else:
            print("\n[WARN]️  Some required files are missing. Please review the output above.")
            return 1
            
    except Exception as e:
        print(f"\n[FAIL] Error during finalization: {e}")
        return 1


if __name__ == "__main__":
    exit_code = main()
    exit(exit_code)