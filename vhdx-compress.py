#!/usr/bin/env python3
"""
VHDX Compression Tool - Main Application Entry Point
Enterprise-ready VHDX file compression with GUI and CLI interfaces
"""

import sys
import os
import argparse
from pathlib import Path

# Add src directory to Python path
project_root = Path(__file__).parent
src_path = project_root / "src"
sys.path.insert(0, str(src_path))

from src.core.main import VHDXCompressionTool
from src.utils.config import load_config
from src.utils.logger import setup_logger


def parse_arguments():
    """Parse command line arguments."""
    parser = argparse.ArgumentParser(
        description="VHDX Compression Tool - Enterprise VHDX file compression",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  vhdx-compress --gui              # Launch GUI interface
  vhdx-compress --web-gui          # Launch web interface  
  vhdx-compress --scan             # Scan for VHDX files
  vhdx-compress --compress         # Compress all VHDX files
  vhdx-compress --dry-run          # Preview what would be done
  vhdx-compress --config custom.yaml  # Use custom configuration
        """
    )
    
    # Interface selection
    interface_group = parser.add_mutually_exclusive_group()
    interface_group.add_argument(
        '--gui', action='store_true',
        help='Launch tkinter GUI interface'
    )
    interface_group.add_argument(
        '--web-gui', action='store_true',
        help='Launch FastAPI web GUI interface'
    )
    
    # Configuration
    parser.add_argument(
        '--config', '-c', 
        type=Path,
        default=project_root / 'config' / 'settings.yaml',
        help='Configuration file path (default: config/settings.yaml)'
    )
    
    # Operations
    parser.add_argument(
        '--scan', action='store_true',
        help='Scan for VHDX files without compression'
    )
    parser.add_argument(
        '--compress', action='store_true',
        help='Compress all found VHDX files'
    )
    parser.add_argument(
        '--dry-run', action='store_true',
        help='Show what would be done without making changes'
    )
    
    # Options
    parser.add_argument(
        '--min-size', type=float, metavar='GB',
        help='Minimum file size in GB to process'
    )
    parser.add_argument(
        '--parallel', action='store_true',
        help='Enable parallel processing'
    )
    parser.add_argument(
        '--max-jobs', type=int, metavar='N',
        help='Maximum number of parallel jobs'
    )
    parser.add_argument(
        '--backup', action='store_true',
        help='Create backups before compression'
    )
    parser.add_argument(
        '--force', action='store_true',
        help='Skip confirmation prompts'
    )
    
    # Logging
    parser.add_argument(
        '--verbose', '-v', action='store_true',
        help='Enable verbose logging'
    )
    parser.add_argument(
        '--log-file', type=Path,
        help='Custom log file path'
    )
    
    return parser.parse_args()


def main():
    """Main application entry point."""
    try:
        # Parse command line arguments
        args = parse_arguments()
        
        # Load configuration
        config = load_config(args.config)
        
        # Override config with command line arguments
        if args.min_size is not None:
            config['general']['min_file_size_gb'] = args.min_size
        if args.parallel:
            config['performance']['enable_parallel'] = True
        if args.max_jobs is not None:
            config['performance']['max_parallel_jobs'] = args.max_jobs
        if args.verbose:
            config['logging']['level'] = 'DEBUG'
        if args.backup:
            config['compression']['create_backup_by_default'] = True
        
        # Setup logging
        logger = setup_logger(config, args.log_file)
        
        # Create main application instance
        app = VHDXCompressionTool(config, logger)
        
        # Determine interface to launch
        if args.gui:
            logger.info("Launching tkinter GUI interface")
            from gui.tkinter_gui import TkinterGUI
            gui_app = TkinterGUI(app)
            gui_app.run()
            
        elif args.web_gui:
            logger.info("Launching FastAPI web GUI interface")
            from gui.web_gui import WebGUI
            web_app = WebGUI(app)
            web_app.run()
            
        else:
            # Command line interface
            logger.info("Running CLI interface")
            from cli.cli_interface import CLIInterface
            cli_app = CLIInterface(app)
            
            if args.scan:
                exit_code = cli_app.scan_files()
            elif args.compress:
                exit_code = cli_app.compress_files(
                    dry_run=args.dry_run,
                    force=args.force
                )
            elif args.dry_run:
                exit_code = cli_app.compress_files(
                    dry_run=True,
                    force=args.force
                )
            else:
                # Default behavior: show help or interactive mode
                exit_code = cli_app.interactive_mode()
            
            sys.exit(exit_code)
    
    except KeyboardInterrupt:
        print("\\nOperation cancelled by user")
        sys.exit(130)  # 128 + SIGINT
    except Exception as e:
        print(f"Fatal error: {e}", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()