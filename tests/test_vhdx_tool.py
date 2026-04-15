"""
Unit tests for VHDX Compression Tool
Tests core functionality, configuration management, and utilities
"""

import pytest
import tempfile
import shutil
import os
from pathlib import Path
from unittest.mock import Mock, patch, MagicMock
import yaml
import threading
import time

# Import modules under test
import sys
sys.path.insert(0, str(Path(__file__).parent.parent))

from src.core.main import VHDXCompressionTool, VHDXFile, CompressionResult, SignalHandler
from src.utils.config import (
    get_default_config, save_config, load_config, validate_config, 
    ConfigManager, list_profiles, create_profile, duplicate_profile, 
    delete_profile, load_profile, get_profile_path
)
from src.utils.logger import setup_logger, ProgressLogger, LogCapture


class TestVHDXFile:
    """Test VHDXFile dataclass."""
    
    def test_vhdx_file_creation(self):
        """Test creating VHDXFile object."""
        from datetime import datetime
        
        file_path = Path("/test/path/test.vhdx")
        size_bytes = 1024 * 1024 * 1024  # 1GB
        last_modified = datetime.now()
        
        vhdx_file = VHDXFile(
            path=file_path,
            size_bytes=size_bytes,
            last_modified=last_modified
        )
        
        assert vhdx_file.path == file_path
        assert vhdx_file.size_bytes == size_bytes
        assert vhdx_file.size_mb == 1024
        assert vhdx_file.size_gb == 1.0
        assert not vhdx_file.is_in_use
        assert vhdx_file.associated_vms == []


class TestCompressionResult:
    """Test CompressionResult dataclass."""
    
    def test_compression_result_success(self):
        """Test successful compression result."""
        file_path = Path("/test/test.vhdx")
        size_before = 1024 * 1024 * 1024  # 1GB
        size_after = 700 * 1024 * 1024   # 700MB
        
        result = CompressionResult(
            file_path=file_path,
            success=True,
            size_before=size_before,
            size_after=size_after,
            compression_method="Hyper-V",
            duration_seconds=30.0
        )
        
        assert result.success
        assert result.space_saved_bytes == 324 * 1024 * 1024  # ~324MB
        assert abs(result.space_saved_mb - 324) < 1
        # Compression ratio: (324MB / 1024MB) * 100 = 31.640625%
        assert abs(result.compression_ratio - 31.640625) < 0.1
    
    def test_compression_result_failure(self):
        """Test failed compression result."""
        file_path = Path("/test/test.vhdx")
        size_before = 1024 * 1024 * 1024
        
        result = CompressionResult(
            file_path=file_path,
            success=False,
            size_before=size_before,
            size_after=size_before,  # No change
            compression_method="Failed",
            duration_seconds=5.0,
            error_message="Permission denied"
        )
        
        assert not result.success
        assert result.space_saved_bytes == 0
        assert result.compression_ratio == 0
        assert result.error_message == "Permission denied"


class TestSignalHandler:
    """Test signal handling functionality."""
    
    def test_signal_handler_creation(self):
        """Test signal handler creation."""
        handler = SignalHandler()
        assert not handler.should_shutdown()
        assert handler.shutdown_event is not None
    
    def test_signal_handler_shutdown(self):
        """Test shutdown signal handling."""
        handler = SignalHandler()
        
        # Simulate shutdown signal
        handler.shutdown_event.set()
        assert handler.should_shutdown()


class TestConfiguration:
    """Test configuration management."""
    
    def setup_method(self):
        """Setup test configuration."""
        self.temp_dir = tempfile.mkdtemp()
        self.config_path = Path(self.temp_dir) / "test_config.yaml"
    
    def teardown_method(self):
        """Cleanup test files."""
        shutil.rmtree(self.temp_dir, ignore_errors=True)
    
    def test_get_default_config(self):
        """Test default configuration generation."""
        config = get_default_config()
        
        assert 'general' in config
        assert 'paths' in config
        assert 'compression' in config
        assert 'performance' in config
        assert 'logging' in config
        
        assert isinstance(config['general']['min_file_size_gb'], (int, float))
        assert isinstance(config['general']['max_retries'], int)
        assert isinstance(config['performance']['enable_parallel'], bool)
    
    def test_save_and_load_config(self):
        """Test saving and loading configuration."""
        original_config = get_default_config()
        original_config['general']['min_file_size_gb'] = 2.5
        
        # Save config
        save_config(original_config, self.config_path)
        assert self.config_path.exists()
        
        # Load config
        loaded_config = load_config(self.config_path)
        assert loaded_config['general']['min_file_size_gb'] == 2.5
    
    def test_validate_config_valid(self):
        """Test configuration validation with valid config."""
        config = get_default_config()
        
        # Should not raise exception
        validate_config(config)
    
    def test_validate_config_invalid(self):
        """Test configuration validation with invalid config."""
        config = get_default_config()
        
        # Test missing section
        del config['general']
        with pytest.raises(ValueError, match="Missing required configuration section"):
            validate_config(config)
        
        # Test invalid value
        config = get_default_config()
        config['general']['min_file_size_gb'] = -1
        with pytest.raises(ValueError, match="must be a non-negative number"):
            validate_config(config)
    
    def test_config_manager(self):
        """Test ConfigManager class."""
        # Create test config
        test_config = get_default_config()
        save_config(test_config, self.config_path)
        
        # Test manager
        manager = ConfigManager(self.config_path)
        loaded_config = manager.load()
        
        assert loaded_config == test_config
        
        # Test get/set
        assert manager.get('general.min_file_size_gb') == test_config['general']['min_file_size_gb']
        
        manager.set('general.min_file_size_gb', 5.0)
        assert manager.get('general.min_file_size_gb') == 5.0
        
        # Test save
        manager.save()
        reloaded_config = load_config(self.config_path)
        assert reloaded_config['general']['min_file_size_gb'] == 5.0


class TestProfileManagement:
    """Test configuration profile management."""
    
    def setup_method(self):
        """Setup test environment."""
        self.temp_dir = tempfile.mkdtemp()
        self.profiles_dir = Path(self.temp_dir) / "config" / "profiles"
        self.profiles_dir.mkdir(parents=True, exist_ok=True)
        
        # Mock the profile path function to use our temp directory
        self.original_profile_path = None
        
    def teardown_method(self):
        """Cleanup test files."""
        shutil.rmtree(self.temp_dir, ignore_errors=True)
    
    def get_test_profile_path(self, profile_name: str, is_private: bool = False) -> Path:
        """Get test profile path."""
        profile_dir = "private" if is_private else "public"
        return self.profiles_dir / profile_dir / f"{profile_name}.yaml"
    
    def test_get_profile_path(self):
        """Test profile path generation."""
        # Test public profile path
        path = get_profile_path("test-profile", False)
        assert "public" in str(path)
        assert path.name == "test-profile.yaml"
        
        # Test private profile path
        path = get_profile_path("test-profile", True)
        assert "private" in str(path)
        assert path.name == "test-profile.yaml"
    
    def test_create_profile(self):
        """Test profile creation."""
        # Create test directories
        (self.profiles_dir / "public").mkdir(exist_ok=True)
        (self.profiles_dir / "private").mkdir(exist_ok=True)
        
        config = get_default_config()
        config['general']['min_file_size_gb'] = 2.0
        
        # Mock the get_profile_path function
        import src.utils.config as config_module
        original_func = config_module.get_profile_path
        config_module.get_profile_path = self.get_test_profile_path
        
        try:
            # Test public profile creation
            profile_path = create_profile("test-public", config, False)
            assert profile_path.exists()
            
            loaded_config = load_config(profile_path)
            assert loaded_config['general']['min_file_size_gb'] == 2.0
            assert loaded_config['_metadata']['profile_name'] == "test-public"
            assert loaded_config['_metadata']['is_private'] == False
            
            # Test private profile creation
            profile_path = create_profile("test-private", config, True)
            assert profile_path.exists()
            
            loaded_config = load_config(profile_path)
            assert loaded_config['_metadata']['is_private'] == True
            
            # Test duplicate profile name should fail
            with pytest.raises(FileExistsError):
                create_profile("test-public", config, False)
                
        finally:
            config_module.get_profile_path = original_func
    
    def test_profile_integration(self):
        """Test complete profile management workflow."""
        # Test that we can call the actual functions without errors
        # This is more of an integration test
        
        # Test getting default profiles (should work with real directories)
        try:
            profiles = list_profiles()
            assert isinstance(profiles, dict)
            assert 'public' in profiles
            assert 'private' in profiles
            assert isinstance(profiles['public'], list)
            assert isinstance(profiles['private'], list)
        except Exception as e:
            pytest.fail(f"list_profiles() should not raise an exception: {e}")
        
        # Test that profile path generation works
        path = get_profile_path("test-profile", False)
        assert "public" in str(path)
        assert path.name == "test-profile.yaml"
        
        path = get_profile_path("test-profile", True)
        assert "private" in str(path)
        assert path.name == "test-profile.yaml"
    
    def test_duplicate_profile(self):
        """Test profile duplication."""
        # Create test directories
        public_dir = self.profiles_dir / "public"
        private_dir = self.profiles_dir / "private"
        public_dir.mkdir(exist_ok=True)
        private_dir.mkdir(exist_ok=True)
        
        # Create source profile
        config = get_default_config()
        config['general']['min_file_size_gb'] = 3.0
        config['_metadata'] = {
            'profile_name': 'source',
            'is_private': False,
            'description': 'Source profile'
        }
        source_path = public_dir / "source.yaml"
        save_config(config, source_path)
        
        # Mock functions
        import src.utils.config as config_module
        original_get_path = config_module.get_profile_path
        original_load = config_module.load_config
        original_save = config_module.save_config
        original_create = config_module.create_profile
        
        config_module.get_profile_path = self.get_test_profile_path
        
        def mock_load_config(path):
            if path.name == "source.yaml":
                return config.copy()
            return original_load(path)
        
        def mock_create_profile(name, conf, is_private):
            target_path = self.get_test_profile_path(name, is_private)
            target_path.parent.mkdir(parents=True, exist_ok=True)
            if target_path.exists():
                raise FileExistsError(f"Profile '{name}' already exists")
            
            conf_with_metadata = conf.copy()
            conf_with_metadata['_metadata'] = {
                'profile_name': name,
                'is_private': is_private,
                'created_at': str(time.time()),
                'description': f"Configuration profile: {name}"
            }
            save_config(conf_with_metadata, target_path)
            return target_path
        
        config_module.load_config = mock_load_config
        config_module.create_profile = mock_create_profile
        
        try:
            # Test duplication from public to private
            target_path = duplicate_profile("source", "target", False, True)
            assert target_path.exists()
            
            loaded_config = load_config(target_path)
            assert loaded_config['general']['min_file_size_gb'] == 3.0
            assert '_metadata' not in loaded_config or loaded_config['_metadata']['profile_name'] == 'target'
            
        finally:
            config_module.get_profile_path = original_get_path
            config_module.load_config = original_load
            config_module.create_profile = original_create
    
    def test_delete_profile(self):
        """Test profile deletion."""
        # Create test directories and profile
        public_dir = self.profiles_dir / "public"
        public_dir.mkdir(exist_ok=True)
        
        config = get_default_config()
        profile_path = public_dir / "delete-me.yaml"
        save_config(config, profile_path)
        
        assert profile_path.exists()
        
        # Mock the function
        import src.utils.config as config_module
        original_func = config_module.get_profile_path
        config_module.get_profile_path = self.get_test_profile_path
        
        try:
            # Test successful deletion
            result = delete_profile("delete-me", False)
            assert result == True
            assert not profile_path.exists()
            
            # Test deletion of non-existent profile
            result = delete_profile("non-existent", False)
            assert result == False
            
        finally:
            config_module.get_profile_path = original_func
    
    def test_load_profile(self):
        """Test profile loading."""
        # Create test profile
        public_dir = self.profiles_dir / "public"
        public_dir.mkdir(exist_ok=True)
        
        config = get_default_config()
        config['general']['min_file_size_gb'] = 4.0
        config['_metadata'] = {
            'profile_name': 'test-load',
            'is_private': False
        }
        profile_path = public_dir / "test-load.yaml"
        save_config(config, profile_path)
        
        # Mock the function
        import src.utils.config as config_module
        original_get_path = config_module.get_profile_path
        original_load = config_module.load_config
        
        config_module.get_profile_path = self.get_test_profile_path
        
        def mock_load_config(path):
            if path.name == "test-load.yaml":
                return config.copy()
            return original_load(path)
        
        config_module.load_config = mock_load_config
        
        try:
            # Test loading existing profile
            loaded_config = load_profile("test-load", False)
            assert loaded_config['general']['min_file_size_gb'] == 4.0
            assert '_metadata' not in loaded_config  # Should be removed
            
            # Test loading non-existent profile
            with pytest.raises(FileNotFoundError):
                load_profile("non-existent", False)
                
        finally:
            config_module.get_profile_path = original_get_path
            config_module.load_config = original_load


class TestLogging:
    """Test logging functionality."""
    
    def setup_method(self):
        """Setup test logging."""
        self.temp_dir = tempfile.mkdtemp()
        self.log_file = Path(self.temp_dir) / "test.log"
    
    def teardown_method(self):
        """Cleanup test files."""
        shutil.rmtree(self.temp_dir, ignore_errors=True)
    
    def test_setup_logger(self):
        """Test logger setup."""
        config = get_default_config()
        logger = setup_logger(config, self.log_file)
        
        assert logger.name == 'vhdx_compress'
        assert len(logger.handlers) >= 1  # File handler
        
        # Test logging
        logger.info("Test message")
        assert self.log_file.exists()
        
        content = self.log_file.read_text()
        assert "Test message" in content
    
    def test_progress_logger(self):
        """Test progress logger."""
        config = get_default_config()
        logger = setup_logger(config, self.log_file)
        
        progress = ProgressLogger(logger, "Test Operation", 100)
        
        # Should not log until significant progress
        for i in range(15):
            progress.update("Processing item")
        
        progress.complete("Finished")
        
        content = self.log_file.read_text()
        assert "Test Operation: 10% complete" in content
        assert "Test Operation: Complete" in content
    
    def test_log_capture(self):
        """Test log capture functionality."""
        config = get_default_config()
        logger = setup_logger(config, self.log_file)
        
        with LogCapture(logger) as capture:
            logger.info("Captured message 1")
            logger.warning("Captured message 2")
        
        records = capture.get_records()
        messages = capture.get_messages()
        
        assert len(records) == 2
        assert "Captured message 1" in messages
        assert "Captured message 2" in messages


class TestVHDXCompressionTool:
    """Test main application class."""
    
    def setup_method(self):
        """Setup test environment."""
        self.temp_dir = tempfile.mkdtemp()
        self.config = get_default_config()
        
        # Create mock logger
        self.logger = Mock()
        
        # Create test VHDX files
        self.test_vhdx_dir = Path(self.temp_dir) / "test_vhdx"
        self.test_vhdx_dir.mkdir()
        
        self.test_files = []
        for i in range(3):
            vhdx_file = self.test_vhdx_dir / f"test{i}.vhdx"
            vhdx_file.write_bytes(b"fake vhdx content " * 1000)  # Small test file
            self.test_files.append(vhdx_file)
    
    def teardown_method(self):
        """Cleanup test environment."""
        shutil.rmtree(self.temp_dir, ignore_errors=True)
    
    def test_vhdx_tool_creation(self):
        """Test VHDXCompressionTool creation."""
        tool = VHDXCompressionTool(self.config, self.logger)
        
        assert tool.config == self.config
        assert tool.logger == self.logger
        assert tool.signal_handler is not None
        assert tool.discovered_files == []
        assert tool.compression_results == []
    
    @patch('src.core.main.platform.system')
    def test_get_default_scan_paths_windows(self, mock_platform):
        """Test default scan paths on Windows."""
        mock_platform.return_value = "Windows"
        
        tool = VHDXCompressionTool(self.config, self.logger)
        
        with patch.dict(os.environ, {'USERPROFILE': str(self.temp_dir)}):
            # Create mock WSL path
            wsl_path = Path(self.temp_dir) / "AppData" / "Local" / "Packages"
            wsl_path.mkdir(parents=True)
            
            paths = tool._get_default_scan_paths()
            
            # Should include WSL path
            assert any("Packages" in str(p) for p in paths)
    
    @patch('src.core.main.platform.system')
    def test_get_default_scan_paths_linux(self, mock_platform):
        """Test default scan paths on Linux."""
        mock_platform.return_value = "Linux"
        
        tool = VHDXCompressionTool(self.config, self.logger)
        
        # Mock existing paths
        with patch('pathlib.Path.exists') as mock_exists:
            mock_exists.return_value = True
            
            paths = tool._get_default_scan_paths()
            
            # Should include common Linux VM paths
            path_strings = [str(p) for p in paths]
            assert any("libvirt" in p for p in path_strings)
    
    def test_should_exclude_path(self):
        """Test path exclusion logic."""
        tool = VHDXCompressionTool(self.config, self.logger)
        
        exclude_patterns = ["\\$Recycle.Bin\\", "\\System Volume Information\\"]
        
        # Should exclude
        assert tool._should_exclude_path(Path("C:\\$Recycle.Bin\\test.vhdx"), exclude_patterns)
        assert tool._should_exclude_path(Path("D:\\System Volume Information\\test.vhdx"), exclude_patterns)
        
        # Should not exclude
        assert not tool._should_exclude_path(Path("C:\\VMs\\test.vhdx"), exclude_patterns)
    
    def test_is_file_in_use(self):
        """Test file usage detection."""
        tool = VHDXCompressionTool(self.config, self.logger)
        
        test_file = self.test_files[0]
        
        # File should not be in use initially
        assert not tool._is_file_in_use(test_file)
        
        # Simulate file in use by opening it exclusively
        with open(test_file, 'r+b') as f:
            # This test may be platform-dependent
            # On some systems, files can still be opened for reading
            pass
    
    def test_discover_vhdx_files(self):
        """Test VHDX file discovery."""
        tool = VHDXCompressionTool(self.config, self.logger)
        
        # Discover files in test directory
        files = tool.discover_vhdx_files([self.test_vhdx_dir])
        
        assert len(files) == len(self.test_files)
        
        for file_obj in files:
            assert isinstance(file_obj, VHDXFile)
            assert file_obj.path.suffix == '.vhdx'
            assert file_obj.size_bytes > 0
    
    def test_compress_vhdx_files_dry_run(self):
        """Test dry run compression."""
        tool = VHDXCompressionTool(self.config, self.logger)
        
        # Create VHDXFile objects
        vhdx_files = []
        for test_file in self.test_files:
            stat = test_file.stat()
            vhdx_file = VHDXFile(
                path=test_file,
                size_bytes=stat.st_size,
                last_modified=time.time()
            )
            vhdx_files.append(vhdx_file)
        
        # Run dry compression
        results = tool.compress_vhdx_files(vhdx_files, dry_run=True)
        
        assert len(results) == len(vhdx_files)
        
        for result in results:
            assert isinstance(result, CompressionResult)
            assert result.success
            assert result.compression_method == "DryRun"
            assert result.size_after < result.size_before  # Simulated compression
    
    @patch('subprocess.run')
    def test_compress_windows_hyper_v(self, mock_subprocess):
        """Test Windows Hyper-V compression."""
        tool = VHDXCompressionTool(self.config, self.logger)
        tool.platform = "Windows"
        
        # Mock successful compression
        mock_result = Mock()
        mock_result.returncode = 0
        mock_result.stderr = ""
        mock_subprocess.return_value = mock_result
        
        success, method = tool._compress_windows(self.test_files[0])
        
        assert success
        assert method == "Hyper-V"
        assert mock_subprocess.called
    
    @patch('subprocess.run')
    def test_compress_windows_diskpart(self, mock_subprocess):
        """Test Windows DiskPart compression."""
        tool = VHDXCompressionTool(self.config, self.logger)
        tool.platform = "Windows"
        
        # Mock Hyper-V failure, DiskPart success
        def side_effect(*args, **kwargs):
            if "Optimize-VHD" in str(args[0]):
                mock_result = Mock()
                mock_result.returncode = 1
                mock_result.stderr = "Hyper-V not available"
                return mock_result
            else:  # DiskPart
                mock_result = Mock()
                mock_result.returncode = 0
                mock_result.stdout = "DiskPart successfully compacted the virtual disk file."
                return mock_result
        
        mock_subprocess.side_effect = side_effect
        
        success, method = tool._compress_diskpart(self.test_files[0])
        
        assert success
        assert method == "DiskPart"
    
    def test_get_statistics_empty(self):
        """Test statistics with no results."""
        tool = VHDXCompressionTool(self.config, self.logger)
        
        stats = tool.get_statistics()
        
        assert stats['files_processed'] == 0
        assert stats['files_successful'] == 0
        assert stats['files_failed'] == 0
        assert stats['total_space_saved_mb'] == 0
        assert stats['average_compression_ratio'] == 0
    
    def test_get_statistics_with_results(self):
        """Test statistics with compression results."""
        tool = VHDXCompressionTool(self.config, self.logger)
        
        # Add mock results
        result1 = CompressionResult(
            file_path=Path("test1.vhdx"),
            success=True,
            size_before=1024 * 1024 * 1024,  # 1GB
            size_after=700 * 1024 * 1024,   # 700MB
            compression_method="Hyper-V",
            duration_seconds=30.0
        )
        
        result2 = CompressionResult(
            file_path=Path("test2.vhdx"),
            success=False,
            size_before=512 * 1024 * 1024,   # 512MB
            size_after=512 * 1024 * 1024,    # No change
            compression_method="Failed",
            duration_seconds=5.0,
            error_message="Access denied"
        )
        
        tool.compression_results = [result1, result2]
        
        stats = tool.get_statistics()
        
        assert stats['files_processed'] == 2
        assert stats['files_successful'] == 1
        assert stats['files_failed'] == 1
        assert stats['total_space_saved_mb'] > 300  # ~324MB saved
        assert stats['average_compression_ratio'] > 30  # ~31.25%


class TestIntegration:
    """Integration tests for complete workflows."""
    
    def setup_method(self):
        """Setup integration test environment."""
        self.temp_dir = tempfile.mkdtemp()
        self.config_path = Path(self.temp_dir) / "config.yaml"
        self.log_path = Path(self.temp_dir) / "test.log"
        
        # Create test configuration
        self.config = get_default_config()
        self.config['general']['min_file_size_gb'] = 0.001  # Very small for testing
        save_config(self.config, self.config_path)
        
        # Setup logger
        self.logger = setup_logger(self.config, self.log_path)
        
        # Create test VHDX files
        self.test_dir = Path(self.temp_dir) / "vhdx_files"
        self.test_dir.mkdir()
        
        for i in range(2):
            vhdx_file = self.test_dir / f"vm{i}.vhdx"
            vhdx_file.write_bytes(b"Mock VHDX content " * 1000)
    
    def teardown_method(self):
        """Cleanup integration test environment."""
        shutil.rmtree(self.temp_dir, ignore_errors=True)
    
    def test_full_workflow_dry_run(self):
        """Test complete workflow in dry run mode."""
        tool = VHDXCompressionTool(self.config, self.logger)
        
        # Discover files
        files = tool.discover_vhdx_files([self.test_dir])
        assert len(files) == 2
        
        # Compress files (dry run)
        results = tool.compress_vhdx_files(files, dry_run=True)
        assert len(results) == 2
        
        # Check results
        for result in results:
            assert result.success
            assert result.compression_method == "DryRun"
        
        # Check statistics
        stats = tool.get_statistics()
        assert stats['files_processed'] == 2
        assert stats['files_successful'] == 2
        assert stats['files_failed'] == 0
    
    def test_signal_handling_during_operation(self):
        """Test signal handling during long operation."""
        tool = VHDXCompressionTool(self.config, self.logger)
        
        # Simulate long-running operation with signal
        def long_operation():
            files = tool.discover_vhdx_files([self.test_dir])
            
            # Trigger shutdown signal during operation
            threading.Timer(0.1, lambda: tool.signal_handler.shutdown_event.set()).start()
            
            # This should respect the shutdown signal
            results = tool.compress_vhdx_files(files, dry_run=True)
            return results
        
        results = long_operation()
        
        # Operation should have been interrupted
        assert tool.signal_handler.should_shutdown()


class TestCLIInterface:
    """Test CLI interface functionality."""
    
    def setup_method(self):
        """Setup CLI test environment."""
        self.temp_dir = tempfile.mkdtemp()
        self.config = get_default_config()
        self.logger = Mock()
        
        # Create test app
        self.app = VHDXCompressionTool(self.config, self.logger)
    
    def teardown_method(self):
        """Cleanup CLI test environment."""
        shutil.rmtree(self.temp_dir, ignore_errors=True)
    
    def test_cli_interface_creation(self):
        """Test CLI interface creation."""
        from cli.cli_interface import CLIInterface
        
        cli = CLIInterface(self.app)
        assert cli.app == self.app
        assert cli.logger == self.logger


if __name__ == "__main__":
    # Run tests with pytest
    pytest.main([__file__, "-v"])