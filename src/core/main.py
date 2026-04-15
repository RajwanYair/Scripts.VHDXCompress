"""
Core VHDX Compression Tool Implementation
Main application logic for VHDX file discovery and compression
"""

import os
import sys
import platform
import subprocess
import signal
import threading
import time
from pathlib import Path
from typing import List, Dict, Optional, Callable
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import dataclass, field
from datetime import datetime

import tqdm


@dataclass
class VHDXFile:
    """Represents a VHDX file and its properties."""
    path: Path
    size_bytes: int
    last_modified: datetime
    is_in_use: bool = False
    associated_vms: List[str] = field(default_factory=list)
    
    @property
    def size_mb(self) -> float:
        """File size in megabytes."""
        return self.size_bytes / (1024 * 1024)
    
    @property
    def size_gb(self) -> float:
        """File size in gigabytes."""
        return self.size_bytes / (1024 * 1024 * 1024)


@dataclass
class CompressionResult:
    """Results of a VHDX compression operation."""
    file_path: Path
    success: bool
    size_before: int
    size_after: int
    compression_method: str
    duration_seconds: float
    error_message: Optional[str] = None
    backup_created: bool = False
    backup_path: Optional[Path] = None
    
    @property
    def space_saved_bytes(self) -> int:
        """Space saved in bytes."""
        return max(0, self.size_before - self.size_after)
    
    @property
    def space_saved_mb(self) -> float:
        """Space saved in megabytes."""
        return self.space_saved_bytes / (1024 * 1024)
    
    @property
    def compression_ratio(self) -> float:
        """Compression ratio as percentage."""
        if self.size_before == 0:
            return 0.0
        return (self.space_saved_bytes / self.size_before) * 100


class SignalHandler:
    """Handle system signals gracefully."""
    
    def __init__(self):
        self.shutdown_event = threading.Event()
        self.setup_signal_handlers()
    
    def setup_signal_handlers(self):
        """Setup signal handlers for graceful shutdown."""
        signal.signal(signal.SIGTERM, self._signal_handler)
        signal.signal(signal.SIGINT, self._signal_handler)
        
        # Windows-specific signal handling
        if platform.system() == "Windows":
            try:
                signal.signal(signal.SIGBREAK, self._signal_handler)
            except AttributeError:
                pass  # SIGBREAK not available on all Windows versions
    
    def _signal_handler(self, signum, frame):
        """Handle shutdown signals."""
        print(f"\\nReceived signal {signum}, initiating graceful shutdown...")
        self.shutdown_event.set()
    
    def should_shutdown(self) -> bool:
        """Check if shutdown was requested."""
        return self.shutdown_event.is_set()


class VHDXCompressionTool:
    """Main VHDX compression tool class."""
    
    def __init__(self, config: Dict, logger):
        self.config = config
        self.logger = logger
        self.signal_handler = SignalHandler()
        self.platform = platform.system()
        self.discovered_files: List[VHDXFile] = []
        self.compression_results: List[CompressionResult] = []
        
        # Progress callbacks for GUI integration
        self.progress_callback: Optional[Callable] = None
        self.status_callback: Optional[Callable] = None
    
    def set_progress_callback(self, callback: Callable):
        """Set callback for progress updates."""
        self.progress_callback = callback
    
    def set_status_callback(self, callback: Callable):
        """Set callback for status updates."""
        self.status_callback = callback
    
    def _update_progress(self, current: int, total: int, message: str = ""):
        """Update progress via callback or console."""
        if self.progress_callback:
            self.progress_callback(current, total, message)
    
    def _update_status(self, message: str):
        """Update status via callback or console."""
        if self.status_callback:
            self.status_callback(message)
        else:
            self.logger.info(message)
    
    def discover_vhdx_files(self, root_paths: Optional[List[Path]] = None) -> List[VHDXFile]:
        """
        Discover all VHDX files on the system.
        
        Args:
            root_paths: List of root paths to scan. If None, scans all drives.
            
        Returns:
            List of discovered VHDX files.
        """
        self.logger.info("Starting VHDX file discovery...")
        self._update_status("Discovering VHDX files...")
        
        if root_paths is None:
            root_paths = self._get_default_scan_paths()
        
        discovered_files = []
        exclude_patterns = self.config['paths']['exclude_paths']
        min_size_bytes = int(self.config['general']['min_file_size_gb'] * 1024 * 1024 * 1024)
        
        total_paths = len(root_paths)
        
        for i, root_path in enumerate(root_paths):
            if self.signal_handler.should_shutdown():
                self.logger.info("Shutdown requested, stopping discovery")
                break
                
            self._update_progress(i, total_paths, f"Scanning {root_path}")
            self._update_status(f"Scanning {root_path}")
            
            try:
                # Find all .vhdx files recursively
                vhdx_files = list(root_path.rglob("*.vhdx"))
                
                for vhdx_file in vhdx_files:
                    if self.signal_handler.should_shutdown():
                        break
                    
                    # Check exclusion patterns
                    if self._should_exclude_path(vhdx_file, exclude_patterns):
                        continue
                    
                    try:
                        stat = vhdx_file.stat()
                        
                        # Check minimum size requirement
                        if stat.st_size < min_size_bytes:
                            continue
                        
                        # Create VHDXFile object
                        vhdx_obj = VHDXFile(
                            path=vhdx_file,
                            size_bytes=stat.st_size,
                            last_modified=datetime.fromtimestamp(stat.st_mtime)
                        )
                        
                        # Check if file is in use
                        vhdx_obj.is_in_use = self._is_file_in_use(vhdx_file)
                        
                        # Find associated VMs
                        vhdx_obj.associated_vms = self._find_associated_vms(vhdx_file)
                        
                        discovered_files.append(vhdx_obj)
                        
                    except (OSError, PermissionError) as e:
                        self.logger.warning(f"Cannot access {vhdx_file}: {e}")
                        continue
                        
            except (OSError, PermissionError) as e:
                self.logger.warning(f"Cannot scan {root_path}: {e}")
                continue
        
        self.discovered_files = discovered_files
        self._update_progress(total_paths, total_paths, "Discovery complete")
        self._update_status(f"Discovered {len(discovered_files)} VHDX files")
        
        self.logger.info(f"Discovery complete: {len(discovered_files)} VHDX files found")
        return discovered_files
    
    def _get_default_scan_paths(self) -> List[Path]:
        """Get default paths to scan based on platform and configuration."""
        paths = []
        
        if self.platform == "Windows":
            # Scan all local drives
            import string
            for drive_letter in string.ascii_uppercase:
                drive_path = Path(f"{drive_letter}:\\\\")
                if drive_path.exists():
                    paths.append(drive_path)
            
            # Add common WSL/UWP paths
            user_profile = os.environ.get('USERPROFILE')
            if user_profile:
                wsl_path = Path(user_profile) / "AppData" / "Local" / "Packages"
                if wsl_path.exists():
                    paths.append(wsl_path)
        
        elif self.platform == "Linux":
            # Common Linux paths for virtual machines
            paths = [
                Path("/var/lib/libvirt/images"),
                Path("/home"),
                Path("/opt"),
                Path("/srv")
            ]
            # Filter existing paths
            paths = [p for p in paths if p.exists()]
        
        return paths
    
    def _should_exclude_path(self, file_path: Path, exclude_patterns: List[str]) -> bool:
        """Check if a file path should be excluded based on patterns."""
        path_str = str(file_path).replace('/', '\\\\')  # Normalize path separators
        
        for pattern in exclude_patterns:
            if pattern.lower() in path_str.lower():
                return True
        
        return False
    
    def _is_file_in_use(self, file_path: Path) -> bool:
        """Check if a VHDX file is currently in use."""
        try:
            # Try to open the file in exclusive mode
            with open(file_path, 'r+b') as f:
                pass
            return False
        except (OSError, PermissionError):
            return True
    
    def _find_associated_vms(self, vhdx_path: Path) -> List[str]:
        """Find VMs associated with a VHDX file."""
        associated_vms = []
        
        if self.platform == "Windows":
            # Try to find Hyper-V VMs using the VHDX file
            try:
                # This would require Hyper-V PowerShell module
                # For now, return empty list
                pass
            except Exception:
                pass
        
        elif self.platform == "Linux":
            # Try to find libvirt VMs using the VHDX file
            try:
                # This would require libvirt tools
                # For now, return empty list
                pass
            except Exception:
                pass
        
        return associated_vms
    
    def compress_vhdx_files(self, 
                           files: Optional[List[VHDXFile]] = None,
                           dry_run: bool = False) -> List[CompressionResult]:
        """
        Compress VHDX files.
        
        Args:
            files: List of VHDX files to compress. If None, uses discovered files.
            dry_run: If True, simulate compression without making changes.
            
        Returns:
            List of compression results.
        """
        if files is None:
            files = self.discovered_files
        
        if not files:
            self.logger.warning("No VHDX files to compress")
            return []
        
        self.logger.info(f"Starting compression of {len(files)} VHDX files")
        self._update_status(f"Compressing {len(files)} VHDX files...")
        
        results = []
        enable_parallel = self.config['performance']['enable_parallel']
        max_workers = self.config['performance']['max_parallel_jobs']
        
        if enable_parallel and len(files) > 1:
            results = self._compress_parallel(files, dry_run, max_workers)
        else:
            results = self._compress_sequential(files, dry_run)
        
        self.compression_results = results
        self._update_status("Compression complete")
        
        # Log summary
        successful = len([r for r in results if r.success])
        failed = len(results) - successful
        total_saved_mb = sum(r.space_saved_mb for r in results if r.success)
        
        self.logger.info(f"Compression complete: {successful} successful, {failed} failed")
        self.logger.info(f"Total space saved: {total_saved_mb:.2f} MB")
        
        return results
    
    def _compress_sequential(self, files: List[VHDXFile], dry_run: bool) -> List[CompressionResult]:
        """Compress files sequentially."""
        results = []
        
        # Use tqdm for progress bar in CLI mode
        progress_bar = None
        if not self.progress_callback:
            progress_bar = tqdm.tqdm(total=len(files), desc="Compressing VHDX files")
        
        for i, vhdx_file in enumerate(files):
            if self.signal_handler.should_shutdown():
                self.logger.info("Shutdown requested, stopping compression")
                break
            
            self._update_progress(i, len(files), f"Compressing {vhdx_file.path.name}")
            
            result = self._compress_single_file(vhdx_file, dry_run)
            results.append(result)
            
            if progress_bar:
                progress_bar.update(1)
                progress_bar.set_postfix({
                    'Success': result.success,
                    'Saved': f"{result.space_saved_mb:.1f}MB" if result.success else "Failed"
                })
        
        if progress_bar:
            progress_bar.close()
        
        return results
    
    def _compress_parallel(self, files: List[VHDXFile], dry_run: bool, max_workers: int) -> List[CompressionResult]:
        """Compress files in parallel."""
        results = []
        
        with ThreadPoolExecutor(max_workers=max_workers) as executor:
            # Submit all compression tasks
            future_to_file = {
                executor.submit(self._compress_single_file, vhdx_file, dry_run): vhdx_file
                for vhdx_file in files
            }
            
            # Use tqdm for progress bar in CLI mode
            progress_bar = None
            if not self.progress_callback:
                progress_bar = tqdm.tqdm(total=len(files), desc="Compressing VHDX files (parallel)")
            
            completed = 0
            for future in as_completed(future_to_file):
                if self.signal_handler.should_shutdown():
                    self.logger.info("Shutdown requested, cancelling remaining tasks")
                    executor.shutdown(wait=False)
                    break
                
                vhdx_file = future_to_file[future]
                try:
                    result = future.result()
                    results.append(result)
                    
                    completed += 1
                    self._update_progress(completed, len(files), f"Completed {vhdx_file.path.name}")
                    
                    if progress_bar:
                        progress_bar.update(1)
                        progress_bar.set_postfix({
                            'Success': result.success,
                            'Saved': f"{result.space_saved_mb:.1f}MB" if result.success else "Failed"
                        })
                
                except Exception as e:
                    self.logger.error(f"Error compressing {vhdx_file.path}: {e}")
                    # Create failed result
                    result = CompressionResult(
                        file_path=vhdx_file.path,
                        success=False,
                        size_before=vhdx_file.size_bytes,
                        size_after=vhdx_file.size_bytes,
                        compression_method="Failed",
                        duration_seconds=0,
                        error_message=str(e)
                    )
                    results.append(result)
        
        if progress_bar:
            progress_bar.close()
        
        return results
    
    def _compress_single_file(self, vhdx_file: VHDXFile, dry_run: bool) -> CompressionResult:
        """Compress a single VHDX file."""
        start_time = time.time()
        
        self.logger.info(f"Compressing {vhdx_file.path}")
        
        if dry_run:
            # Simulate compression
            duration = time.time() - start_time
            return CompressionResult(
                file_path=vhdx_file.path,
                success=True,
                size_before=vhdx_file.size_bytes,
                size_after=int(vhdx_file.size_bytes * 0.7),  # Simulate 30% compression
                compression_method="DryRun",
                duration_seconds=duration
            )
        
        try:
            # Create backup if configured
            backup_path = None
            if self.config['compression']['create_backup_by_default']:
                backup_path = self._create_backup(vhdx_file.path)
            
            # Perform actual compression based on platform
            size_before = vhdx_file.size_bytes
            
            if self.platform == "Windows":
                success, method = self._compress_windows(vhdx_file.path)
            elif self.platform == "Linux":
                success, method = self._compress_linux(vhdx_file.path)
            else:
                raise NotImplementedError(f"Platform {self.platform} not supported")
            
            # Get final size
            size_after = vhdx_file.path.stat().st_size if success else size_before
            duration = time.time() - start_time
            
            return CompressionResult(
                file_path=vhdx_file.path,
                success=success,
                size_before=size_before,
                size_after=size_after,
                compression_method=method,
                duration_seconds=duration,
                backup_created=backup_path is not None,
                backup_path=backup_path
            )
        
        except Exception as e:
            duration = time.time() - start_time
            self.logger.error(f"Error compressing {vhdx_file.path}: {e}")
            
            return CompressionResult(
                file_path=vhdx_file.path,
                success=False,
                size_before=vhdx_file.size_bytes,
                size_after=vhdx_file.size_bytes,
                compression_method="Failed",
                duration_seconds=duration,
                error_message=str(e)
            )
    
    def _create_backup(self, file_path: Path) -> Optional[Path]:
        """Create backup of VHDX file."""
        try:
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            backup_name = f"{file_path.stem}_backup_{timestamp}{file_path.suffix}"
            backup_path = file_path.parent / backup_name
            
            self.logger.info(f"Creating backup: {backup_path}")
            
            # Use hardlink if preferred and supported, otherwise copy
            if self.config['compression']['prefer_hardlinks']:
                try:
                    backup_path.hardlink_to(file_path)
                    self.logger.info("Created hardlink backup")
                    return backup_path
                except OSError:
                    pass  # Fall back to copy
            
            # Copy file
            import shutil
            shutil.copy2(file_path, backup_path)
            self.logger.info("Created copy backup")
            return backup_path
        
        except Exception as e:
            self.logger.error(f"Failed to create backup: {e}")
            return None
    
    def _compress_windows(self, file_path: Path) -> tuple[bool, str]:
        """Compress VHDX file on Windows."""
        try:
            # Try Hyper-V PowerShell cmdlets first
            if self.config['platform']['windows']['use_hyper_v']:
                cmd = [
                    "powershell", "-Command", 
                    f"Optimize-VHD -Path '{file_path}' -Mode Full"
                ]
                
                result = subprocess.run(cmd, capture_output=True, text=True, timeout=3600)
                
                if result.returncode == 0:
                    self.logger.info("Compressed using Hyper-V PowerShell")
                    return True, "Hyper-V"
                else:
                    self.logger.warning(f"Hyper-V compression failed: {result.stderr}")
            
            # Fallback to DiskPart
            if self.config['platform']['windows']['use_diskpart']:
                return self._compress_diskpart(file_path)
        
        except Exception as e:
            self.logger.error(f"Windows compression failed: {e}")
        
        return False, "Failed"
    
    def _compress_diskpart(self, file_path: Path) -> tuple[bool, str]:
        """Compress VHDX using DiskPart."""
        try:
            # Create DiskPart script
            script_content = f"""select vdisk file="{file_path}"
attach vdisk readonly
compact vdisk
detach vdisk
exit
"""
            
            import tempfile
            with tempfile.NamedTemporaryFile(mode='w', suffix='.txt', delete=False) as f:
                f.write(script_content)
                script_path = f.name
            
            try:
                cmd = ["diskpart", "/s", script_path]
                result = subprocess.run(cmd, capture_output=True, text=True, timeout=3600)
                
                if result.returncode == 0 and "successfully" in result.stdout.lower():
                    self.logger.info("Compressed using DiskPart")
                    return True, "DiskPart"
                else:
                    self.logger.warning(f"DiskPart compression failed: {result.stdout}")
            
            finally:
                # Clean up script file
                try:
                    os.unlink(script_path)
                except OSError:
                    pass
        
        except Exception as e:
            self.logger.error(f"DiskPart compression failed: {e}")
        
        return False, "DiskPart Failed"
    
    def _compress_linux(self, file_path: Path) -> tuple[bool, str]:
        """Compress VHDX file on Linux."""
        try:
            # Try qemu-img for VHDX compression
            if self.config['platform']['linux']['use_qemu_img']:
                # Check if qemu-img is available
                result = subprocess.run(["which", "qemu-img"], capture_output=True)
                if result.returncode == 0:
                    # Create temporary compressed file
                    temp_file = file_path.with_suffix(f"{file_path.suffix}.tmp")
                    
                    cmd = [
                        "qemu-img", "convert", "-O", "vhdx", "-c",
                        str(file_path), str(temp_file)
                    ]
                    
                    result = subprocess.run(cmd, capture_output=True, text=True, timeout=3600)
                    
                    if result.returncode == 0:
                        # Replace original with compressed version
                        temp_file.replace(file_path)
                        self.logger.info("Compressed using qemu-img")
                        return True, "qemu-img"
                    else:
                        # Clean up temp file
                        temp_file.unlink(missing_ok=True)
                        self.logger.warning(f"qemu-img compression failed: {result.stderr}")
        
        except Exception as e:
            self.logger.error(f"Linux compression failed: {e}")
        
        return False, "Failed"
    
    def get_statistics(self) -> Dict:
        """Get compression statistics."""
        if not self.compression_results:
            return {
                'files_processed': 0,
                'files_successful': 0,
                'files_failed': 0,
                'total_space_saved_mb': 0,
                'average_compression_ratio': 0
            }
        
        successful = [r for r in self.compression_results if r.success]
        failed = [r for r in self.compression_results if not r.success]
        
        total_space_saved_mb = sum(r.space_saved_mb for r in successful)
        avg_compression_ratio = (
            sum(r.compression_ratio for r in successful) / len(successful)
            if successful else 0
        )
        
        return {
            'files_processed': len(self.compression_results),
            'files_successful': len(successful),
            'files_failed': len(failed),
            'total_space_saved_mb': total_space_saved_mb,
            'average_compression_ratio': avg_compression_ratio
        }