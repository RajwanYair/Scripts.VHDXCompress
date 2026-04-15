"""
Command Line Interface for VHDX Compression Tool
Provides interactive and non-interactive CLI functionality
"""

import sys
import time
from pathlib import Path
from typing import Optional, List
from dataclasses import dataclass

import tqdm

from src.core.main import VHDXCompressionTool, VHDXFile, CompressionResult
from src.utils.config import load_config
from src.utils.logger import setup_logger


class CLIInterface:
    """Command line interface for VHDX compression operations."""
    
    def __init__(self, app: VHDXCompressionTool):
        self.app = app
        self.logger = app.logger
    
    def scan_files(self) -> int:
        """
        Scan for VHDX files and display results.
        
        Returns:
            Exit code (0 for success, non-zero for error)
        """
        try:
            print("[Scan] Scanning for VHDX files...")
            files = self.app.discover_vhdx_files()
            
            if not files:
                print("[INFO]️  No VHDX files found matching criteria")
                return 0
            
            # Display results
            self._display_discovered_files(files)
            
            # Summary
            total_size_gb = sum(f.size_gb for f in files)
            print(f"\\n📊 Summary: {len(files)} files found, {total_size_gb:.2f} GB total")
            
            return 0
            
        except KeyboardInterrupt:
            print("\\n[FAIL] Scan cancelled by user")
            return 130
        except Exception as e:
            print(f"[FAIL] Scan failed: {e}")
            self.logger.error(f"Scan failed: {e}")
            return 1
    
    def compress_files(self, dry_run: bool = False, force: bool = False) -> int:
        """
        Compress VHDX files with progress indication.
        
        Args:
            dry_run: If True, simulate compression without making changes
            force: If True, skip confirmation prompts
            
        Returns:
            Exit code (0 for success, non-zero for error)
        """
        try:
            # First discover files
            print("[Scan] Scanning for VHDX files...")
            files = self.app.discover_vhdx_files()
            
            if not files:
                print("[INFO]️  No VHDX files found to compress")
                return 0
            
            # Show what will be processed
            self._display_discovered_files(files)
            
            total_size_gb = sum(f.size_gb for f in files)
            print(f"\\n📊 Found {len(files)} files, {total_size_gb:.2f} GB total")
            
            if dry_run:
                print("\\n[Test] DRY RUN MODE - No changes will be made")
            else:
                print("\\n[WARN]️  This will compress the VHDX files in place")
                
                if self.app.config['compression']['create_backup_by_default']:
                    print("[PASS] Backups will be created before compression")
                else:
                    print("[WARN]️  No backups will be created")
            
            # Confirmation (unless force flag is set)
            if not force and not dry_run:
                response = input("\\nProceed with compression? [y/N]: ")
                if response.lower() not in ['y', 'yes']:
                    print("[FAIL] Operation cancelled")
                    return 1
            
            # Perform compression
            print(f"\\n🚀 {'Simulating' if dry_run else 'Starting'} compression...")
            results = self.app.compress_vhdx_files(files, dry_run=dry_run)
            
            # Display results
            self._display_compression_results(results)
            
            # Summary
            successful = [r for r in results if r.success]
            failed = [r for r in results if not r.success]
            
            if successful:
                total_saved_gb = sum(r.space_saved_bytes for r in successful) / (1024**3)
                avg_compression = sum(r.compression_ratio for r in successful) / len(successful)
                
                print(f"\\n[PASS] Success: {len(successful)} files compressed")
                print(f"💾 Space saved: {total_saved_gb:.2f} GB ({avg_compression:.1f}% average compression)")
            
            if failed:
                print(f"\\n[FAIL] Failed: {len(failed)} files")
                for result in failed:
                    print(f"   * {result.file_path.name}: {result.error_message}")
            
            return 0 if not failed else 1
            
        except KeyboardInterrupt:
            print("\\n[FAIL] Compression cancelled by user")
            return 130
        except Exception as e:
            print(f"[FAIL] Compression failed: {e}")
            self.logger.error(f"Compression failed: {e}")
            return 1
    
    def interactive_mode(self) -> int:
        """
        Run interactive mode with menu options.
        
        Returns:
            Exit code
        """
        print("\\n" + "="*60)
        print("    VHDX Compression Tool - Interactive Mode")
        print("="*60)
        
        while True:
            try:
                print("\\nOptions:")
                print("  1. Scan for VHDX files")
                print("  2. Compress VHDX files")
                print("  3. Dry run (simulate compression)")
                print("  4. View configuration")
                print("  5. View statistics")
                print("  6. Help")
                print("  0. Exit")
                
                choice = input("\\nSelect option [0-6]: ").strip()
                
                if choice == '0':
                    print("\\n👋 Goodbye!")
                    return 0
                elif choice == '1':
                    self.scan_files()
                elif choice == '2':
                    self.compress_files(dry_run=False, force=False)
                elif choice == '3':
                    self.compress_files(dry_run=True, force=True)
                elif choice == '4':
                    self._show_configuration()
                elif choice == '5':
                    self._show_statistics()
                elif choice == '6':
                    self._show_help()
                else:
                    print("[FAIL] Invalid option. Please select 0-6.")
                
                input("\\nPress Enter to continue...")
                
            except KeyboardInterrupt:
                print("\\n\\n👋 Goodbye!")
                return 0
            except Exception as e:
                print(f"[FAIL] Error: {e}")
                self.logger.error(f"Interactive mode error: {e}")
    
    def _display_discovered_files(self, files: List[VHDXFile]) -> None:
        """Display discovered VHDX files in a table format."""
        if not files:
            return
        
        print(f"\\n📁 Discovered VHDX Files ({len(files)} total):")
        print("-" * 80)
        print(f"{'File Name':<30} {'Size (GB)':<10} {'In Use':<8} {'Path'}")
        print("-" * 80)
        
        for file in files[:20]:  # Show first 20 files
            in_use_str = "Yes" if file.is_in_use else "No"
            print(f"{file.path.name[:29]:<30} {file.size_gb:<10.2f} {in_use_str:<8} {str(file.path)}")
        
        if len(files) > 20:
            print(f"... and {len(files) - 20} more files")
        
        print("-" * 80)
    
    def _display_compression_results(self, results: List[CompressionResult]) -> None:
        """Display compression results in a table format."""
        if not results:
            return
        
        print(f"\\n📊 Compression Results ({len(results)} total):")
        print("-" * 100)
        print(f"{'File Name':<25} {'Status':<10} {'Size Before':<12} {'Size After':<12} {'Saved':<12} {'Method':<15}")
        print("-" * 100)
        
        for result in results:
            status = "[PASS] Success" if result.success else "[FAIL] Failed"
            size_before = f"{result.size_before / (1024**2):.1f} MB"
            size_after = f"{result.size_after / (1024**2):.1f} MB"
            saved = f"{result.space_saved_mb:.1f} MB" if result.success else "N/A"
            
            print(f"{result.file_path.name[:24]:<25} {status:<10} {size_before:<12} {size_after:<12} {saved:<12} {result.compression_method:<15}")
        
        print("-" * 100)
    
    def _show_configuration(self) -> None:
        """Display current configuration."""
        print("\\n[Settings]  Current Configuration:")
        print("-" * 50)
        
        config = self.app.config
        
        print(f"Min file size: {config['general']['min_file_size_gb']} GB")
        print(f"Max retries: {config['general']['max_retries']}")
        print(f"Parallel processing: {'Enabled' if config['performance']['enable_parallel'] else 'Disabled'}")
        print(f"Max parallel jobs: {config['performance']['max_parallel_jobs']}")
        print(f"Create backups: {'Yes' if config['compression']['create_backup_by_default'] else 'No'}")
        print(f"Preferred method: {config['compression']['preferred_method']}")
        print(f"Include network drives: {'Yes' if config['paths']['include_network'] else 'No'}")
        print(f"Include removable drives: {'Yes' if config['paths']['include_removable'] else 'No'}")
        
        excluded_count = len(config['paths']['exclude_paths'])
        print(f"Excluded paths: {excluded_count} patterns")
    
    def _show_statistics(self) -> None:
        """Display compression statistics."""
        stats = self.app.get_statistics()
        
        print("\\n📈 Compression Statistics:")
        print("-" * 40)
        
        if stats['files_processed'] == 0:
            print("No compression operations performed yet.")
            return
        
        print(f"Files processed: {stats['files_processed']}")
        print(f"Successful: {stats['files_successful']}")
        print(f"Failed: {stats['files_failed']}")
        print(f"Success rate: {(stats['files_successful'] / stats['files_processed'] * 100):.1f}%")
        print(f"Total space saved: {stats['total_space_saved_mb']:.2f} MB")
        print(f"Average compression ratio: {stats['average_compression_ratio']:.1f}%")
    
    def _show_help(self) -> None:
        """Display help information."""
        print("\\n📖 VHDX Compression Tool Help")
        print("=" * 50)
        
        print("\\n🎯 Purpose:")
        print("This tool automatically discovers and compresses VHDX files to save disk space.")
        print("It safely handles virtual machine files and provides comprehensive logging.")
        
        print("\\n🔧 Features:")
        print("* Automatic VHDX file discovery")
        print("* Safe VM management (stop/compress/restart)")
        print("* Multiple compression methods with fallback")
        print("* Parallel processing for better performance")
        print("* Backup creation before compression")
        print("* Cross-platform support (Windows/Linux)")
        
        print("\\n[WARN]️  Safety Notes:")
        print("* Always test with dry-run mode first")
        print("* Enable backups for production use")
        print("* Ensure VMs are not running critical services")
        print("* Monitor disk space during compression")
        
        print("\\n🎮 Usage Tips:")
        print("* Use 'Scan' to preview files before compression")
        print("* Enable parallel processing for multiple files")
        print("* Check logs for detailed operation information")
        print("* Adjust minimum file size to filter small files")
        
        print("\\n📞 Exit Codes:")
        print("* 0: Success")
        print("* 1: General error")
        print("* 130: Cancelled by user (Ctrl+C)")


def create_progress_callback():
    """Create a progress callback for use with tqdm."""
    progress_bar = None
    
    def update_progress(current: int, total: int, message: str = ""):
        nonlocal progress_bar
        
        if progress_bar is None:
            progress_bar = tqdm.tqdm(total=total, desc="Processing")
        
        if current == 0:
            progress_bar.reset(total)
        else:
            progress_bar.update(1)
            if message:
                progress_bar.set_postfix_str(message)
        
        if current >= total and progress_bar:
            progress_bar.close()
            progress_bar = None
    
    return update_progress


class BatchProcessor:
    """Process multiple operations in batch mode."""
    
    def __init__(self, app: VHDXCompressionTool):
        self.app = app
        self.logger = app.logger
    
    def process_file_list(self, file_list_path: Path, dry_run: bool = False) -> int:
        """
        Process VHDX files from a file list.
        
        Args:
            file_list_path: Path to text file containing VHDX file paths (one per line)
            dry_run: If True, simulate processing
            
        Returns:
            Exit code
        """
        try:
            if not file_list_path.exists():
                print(f"[FAIL] File list not found: {file_list_path}")
                return 1
            
            # Read file paths
            with open(file_list_path, 'r', encoding='utf-8') as f:
                file_paths = [line.strip() for line in f if line.strip()]
            
            if not file_paths:
                print("[FAIL] No file paths found in file list")
                return 1
            
            # Convert to VHDXFile objects
            vhdx_files = []
            for file_path_str in file_paths:
                file_path = Path(file_path_str)
                if not file_path.exists():
                    print(f"[WARN]️  File not found: {file_path}")
                    continue
                
                if not file_path.suffix.lower() == '.vhdx':
                    print(f"[WARN]️  Not a VHDX file: {file_path}")
                    continue
                
                stat = file_path.stat()
                vhdx_file = VHDXFile(
                    path=file_path,
                    size_bytes=stat.st_size,
                    last_modified=time.time()
                )
                vhdx_files.append(vhdx_file)
            
            if not vhdx_files:
                print("[FAIL] No valid VHDX files found in file list")
                return 1
            
            print(f"📁 Processing {len(vhdx_files)} VHDX files from batch list...")
            
            # Process files
            cli = CLIInterface(self.app)
            self.app.discovered_files = vhdx_files
            
            return cli.compress_files(dry_run=dry_run, force=True)
        
        except Exception as e:
            print(f"[FAIL] Batch processing failed: {e}")
            self.logger.error(f"Batch processing failed: {e}")
            return 1


def main_cli():
    """Main CLI entry point for direct execution."""
    import argparse
    from pathlib import Path
    
    # Simple argument parser for CLI-only mode
    parser = argparse.ArgumentParser(description="VHDX Compression Tool CLI")
    parser.add_argument('--scan', action='store_true', help='Scan for VHDX files')
    parser.add_argument('--compress', action='store_true', help='Compress VHDX files')
    parser.add_argument('--dry-run', action='store_true', help='Dry run mode')
    parser.add_argument('--force', action='store_true', help='Skip confirmations')
    parser.add_argument('--config', type=Path, help='Configuration file path')
    
    args = parser.parse_args()
    
    try:
        # Import main components
        from src.utils.config import load_config, get_default_config
        from src.utils.logger import setup_logger
        from src.core.main import VHDXCompressionTool
        
        # Load config
        if args.config and args.config.exists():
            config = load_config(args.config)
        else:
            config = get_default_config()
        
        # Setup logger
        logger = setup_logger(config)
        
        # Create app
        app = VHDXCompressionTool(config, logger)
        cli = CLIInterface(app)
        
        # Execute command
        if args.scan:
            return cli.scan_files()
        elif args.compress:
            return cli.compress_files(dry_run=args.dry_run, force=args.force)
        else:
            return cli.interactive_mode()
    
    except Exception as e:
        print(f"[FAIL] CLI failed: {e}")
        return 1


if __name__ == "__main__":
    sys.exit(main_cli())