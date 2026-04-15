"""
Configuration management utilities
Handles loading, saving, and validating YAML configuration files
"""

import yaml
import os
from pathlib import Path
from typing import Dict, Any, Optional


def load_config(config_path: Path) -> Dict[str, Any]:
    """
    Load configuration from YAML file.
    
    Args:
        config_path: Path to configuration file
        
    Returns:
        Configuration dictionary
        
    Raises:
        FileNotFoundError: If config file doesn't exist
        yaml.YAMLError: If config file is invalid YAML
    """
    if not config_path.exists():
        raise FileNotFoundError(f"Configuration file not found: {config_path}")
    
    try:
        with open(config_path, 'r', encoding='utf-8') as f:
            config = yaml.safe_load(f)
        
        # Validate required sections
        validate_config(config)
        
        # Apply environment variable overrides
        config = apply_environment_overrides(config)
        
        return config
        
    except yaml.YAMLError as e:
        raise yaml.YAMLError(f"Invalid YAML in config file {config_path}: {e}")


def save_config(config: Dict[str, Any], config_path: Path) -> None:
    """
    Save configuration to YAML file.
    
    Args:
        config: Configuration dictionary
        config_path: Path to save configuration file
    """
    # Ensure directory exists
    config_path.parent.mkdir(parents=True, exist_ok=True)
    
    try:
        with open(config_path, 'w', encoding='utf-8') as f:
            yaml.dump(config, f, default_flow_style=False, sort_keys=False, indent=2)
    except Exception as e:
        raise IOError(f"Failed to save configuration to {config_path}: {e}")


def validate_config(config: Dict[str, Any]) -> None:
    """
    Validate configuration dictionary structure.
    
    Args:
        config: Configuration dictionary to validate
        
    Raises:
        ValueError: If configuration is invalid
    """
    required_sections = [
        'general', 'paths', 'virtual_machine', 'compression', 
        'performance', 'platform', 'gui', 'web_gui', 'logging'
    ]
    
    for section in required_sections:
        if section not in config:
            raise ValueError(f"Missing required configuration section: {section}")
    
    # Validate specific settings
    general = config['general']
    if not isinstance(general.get('min_file_size_gb'), (int, float)) or general['min_file_size_gb'] < 0:
        raise ValueError("general.min_file_size_gb must be a non-negative number")
    
    if not isinstance(general.get('max_retries'), int) or general['max_retries'] < 0:
        raise ValueError("general.max_retries must be a non-negative integer")
    
    performance = config['performance']
    if not isinstance(performance.get('max_parallel_jobs'), int) or performance['max_parallel_jobs'] < 1:
        raise ValueError("performance.max_parallel_jobs must be a positive integer")
    
    # Validate logging level
    valid_log_levels = ['DEBUG', 'INFO', 'WARNING', 'ERROR', 'CRITICAL']
    if config['logging'].get('level') not in valid_log_levels:
        raise ValueError(f"logging.level must be one of: {valid_log_levels}")


def apply_environment_overrides(config: Dict[str, Any]) -> Dict[str, Any]:
    """
    Apply environment variable overrides to configuration.
    Environment variables should be in format: VHDX_SECTION_KEY=value
    
    Args:
        config: Configuration dictionary
        
    Returns:
        Configuration with environment overrides applied
    """
    prefix = "VHDX_"
    
    for env_var, value in os.environ.items():
        if not env_var.startswith(prefix):
            continue
        
        # Parse environment variable name
        parts = env_var[len(prefix):].lower().split('_')
        if len(parts) < 2:
            continue
        
        section = parts[0]
        key = '_'.join(parts[1:])
        
        if section in config and key in config[section]:
            # Convert value to appropriate type
            original_type = type(config[section][key])
            
            try:
                if original_type == bool:
                    config[section][key] = value.lower() in ('true', '1', 'yes', 'on')
                elif original_type == int:
                    config[section][key] = int(value)
                elif original_type == float:
                    config[section][key] = float(value)
                else:
                    config[section][key] = value
                    
            except (ValueError, TypeError):
                # Skip invalid conversions
                continue
    
    return config


def get_default_config() -> Dict[str, Any]:
    """
    Get default configuration dictionary.
    
    Returns:
        Default configuration
    """
    return {
        'general': {
            'min_file_size_gb': 0.1,
            'max_retries': 5,
            'log_retention_days': 30,
            'show_progress': True,
            'verbose_logging': False
        },
        'paths': {
            'exclude_paths': [
                "\\\\$Recycle.Bin\\\\",
                "\\\\System Volume Information\\\\",
                "\\\\Windows\\\\CSC\\\\",
                "\\\\ProgramData\\\\Microsoft\\\\Windows\\\\Containers\\\\",
                "\\\\Windows\\\\Temp\\\\",
                "\\\\PerfLogs\\\\",
                "\\\\pagefile.sys",
                "\\\\hiberfil.sys"
            ],
            'handle_exe': "",
            'include_network': False,
            'include_removable': False
        },
        'virtual_machine': {
            'shutdown_timeout': 300,
            'retry_count': 3,
            'retry_delay': 5
        },
        'compression': {
            'preferred_method': "auto",
            'create_backup_by_default': False,
            'backup_retention_hours': 24,
            'prefer_hardlinks': True
        },
        'performance': {
            'enable_parallel': True,
            'max_parallel_jobs': 2,
            'io_throttle_delay': 100
        },
        'platform': {
            'windows': {
                'use_hyper_v': True,
                'use_diskpart': True
            },
            'linux': {
                'use_qemu_img': True,
                'use_vboxmanage': False
            }
        },
        'gui': {
            'window_size': {
                'width': 800,
                'height': 600
            },
            'theme': "default",
            'auto_refresh_interval': 5
        },
        'web_gui': {
            'host': "127.0.0.1",
            'port': 8080,
            'auto_open_browser': True,
            'enable_cors': False
        },
        'logging': {
            'level': "INFO",
            'format': "%(asctime)s - %(name)s - %(levelname)s - %(message)s",
            'rotation': {
                'max_bytes': 10485760,
                'backup_count': 5
            },
            'console_output': True
        }
    }


def merge_configs(base_config: Dict[str, Any], override_config: Dict[str, Any]) -> Dict[str, Any]:
    """
    Merge two configuration dictionaries recursively.
    
    Args:
        base_config: Base configuration
        override_config: Configuration to merge (takes precedence)
        
    Returns:
        Merged configuration
    """
    merged = base_config.copy()
    
    for key, value in override_config.items():
        if key in merged and isinstance(merged[key], dict) and isinstance(value, dict):
            merged[key] = merge_configs(merged[key], value)
        else:
            merged[key] = value
    
    return merged


def create_user_config_template(config_path: Path) -> None:
    """
    Create a user configuration template file.
    
    Args:
        config_path: Path where to create the template
    """
    config = get_default_config()
    
    # Add comments to the template
    template_content = """# VHDX Compression Tool Configuration
# This file contains all available configuration options with default values.
# Modify the values below to customize the tool behavior.

"""
    
    # Write the template
    config_path.parent.mkdir(parents=True, exist_ok=True)
    
    with open(config_path, 'w', encoding='utf-8') as f:
        f.write(template_content)
        yaml.dump(config, f, default_flow_style=False, sort_keys=False, indent=2)


class ConfigManager:
    """Configuration manager for GUI applications."""
    
    def __init__(self, config_path: Path):
        self.config_path = config_path
        self.config = {}
        self.callbacks = []
    
    def load(self) -> Dict[str, Any]:
        """Load configuration from file."""
        try:
            self.config = load_config(self.config_path)
            self._notify_callbacks()
            return self.config
        except Exception as e:
            # Return default config on error
            self.config = get_default_config()
            return self.config
    
    def save(self) -> None:
        """Save current configuration to file."""
        save_config(self.config, self.config_path)
        self._notify_callbacks()
    
    def get(self, key_path: str, default=None):
        """
        Get configuration value using dot notation.
        
        Args:
            key_path: Dot-separated path (e.g., 'general.min_file_size_gb')
            default: Default value if key not found
            
        Returns:
            Configuration value
        """
        keys = key_path.split('.')
        value = self.config
        
        for key in keys:
            if isinstance(value, dict) and key in value:
                value = value[key]
            else:
                return default
        
        return value
    
    def set(self, key_path: str, value) -> None:
        """
        Set configuration value using dot notation.
        
        Args:
            key_path: Dot-separated path (e.g., 'general.min_file_size_gb')
            value: Value to set
        """
        keys = key_path.split('.')
        config = self.config
        
        # Navigate to parent
        for key in keys[:-1]:
            if key not in config:
                config[key] = {}
            config = config[key]
        
        # Set the value
        config[keys[-1]] = value
        self._notify_callbacks()
    
    def add_change_callback(self, callback):
        """Add callback to be called when configuration changes."""
        self.callbacks.append(callback)
    
    def _notify_callbacks(self):
        """Notify all registered callbacks of configuration change."""
        for callback in self.callbacks:
            try:
                callback(self.config)
            except Exception:
                pass  # Ignore callback errors


def get_profile_path(profile_name: str, is_private: bool = False) -> Path:
    """
    Get the path for a configuration profile.
    
    Args:
        profile_name: Name of the profile
        is_private: Whether this is a private (user-specific) profile
        
    Returns:
        Path to the profile configuration file
    """
    project_root = Path(__file__).parent.parent.parent
    profile_dir = "private" if is_private else "public"
    return project_root / "config" / "profiles" / profile_dir / f"{profile_name}.yaml"


def list_profiles(is_private: bool = None) -> Dict[str, list]:
    """
    List available configuration profiles.
    
    Args:
        is_private: If None, list both; if True, only private; if False, only public
        
    Returns:
        Dictionary with 'public' and/or 'private' keys containing profile names
    """
    project_root = Path(__file__).parent.parent.parent
    profiles_root = project_root / "config" / "profiles"
    
    result = {}
    
    if is_private is None or not is_private:
        public_dir = profiles_root / "public"
        if public_dir.exists():
            result['public'] = [f.stem for f in public_dir.glob("*.yaml")]
        else:
            result['public'] = []
    
    if is_private is None or is_private:
        private_dir = profiles_root / "private"
        if private_dir.exists():
            result['private'] = [f.stem for f in private_dir.glob("*.yaml")]
        else:
            result['private'] = []
    
    return result


def create_profile(profile_name: str, config: Dict[str, Any], is_private: bool = False) -> Path:
    """
    Create a new configuration profile.
    
    Args:
        profile_name: Name for the new profile
        config: Configuration dictionary to save
        is_private: Whether this should be a private profile
        
    Returns:
        Path to the created profile file
        
    Raises:
        ValueError: If profile name is invalid
        FileExistsError: If profile already exists
    """
    if not profile_name or not profile_name.replace('_', '').replace('-', '').isalnum():
        raise ValueError("Profile name must be alphanumeric (with underscores/hyphens)")
    
    profile_path = get_profile_path(profile_name, is_private)
    
    if profile_path.exists():
        raise FileExistsError(f"Profile '{profile_name}' already exists")
    
    # Ensure directory exists
    profile_path.parent.mkdir(parents=True, exist_ok=True)
    
    # Add metadata to config
    config_with_metadata = config.copy()
    config_with_metadata['_metadata'] = {
        'profile_name': profile_name,
        'is_private': is_private,
        'created_at': str(Path(__file__).stat().st_mtime),
        'description': f"Configuration profile: {profile_name}"
    }
    
    save_config(config_with_metadata, profile_path)
    return profile_path


def duplicate_profile(source_name: str, target_name: str, source_private: bool = False, target_private: bool = False) -> Path:
    """
    Duplicate an existing configuration profile.
    
    Args:
        source_name: Name of the source profile
        target_name: Name for the new profile
        source_private: Whether source profile is private
        target_private: Whether target profile should be private
        
    Returns:
        Path to the created profile file
        
    Raises:
        FileNotFoundError: If source profile doesn't exist
        FileExistsError: If target profile already exists
    """
    source_path = get_profile_path(source_name, source_private)
    
    if not source_path.exists():
        raise FileNotFoundError(f"Source profile '{source_name}' not found")
    
    # Load source config
    source_config = load_config(source_path)
    
    # Remove metadata if present
    if '_metadata' in source_config:
        del source_config['_metadata']
    
    # Create new profile
    return create_profile(target_name, source_config, target_private)


def delete_profile(profile_name: str, is_private: bool = False) -> bool:
    """
    Delete a configuration profile.
    
    Args:
        profile_name: Name of the profile to delete
        is_private: Whether this is a private profile
        
    Returns:
        True if deleted successfully, False if not found
    """
    profile_path = get_profile_path(profile_name, is_private)
    
    if profile_path.exists():
        profile_path.unlink()
        return True
    
    return False


def load_profile(profile_name: str, is_private: bool = False) -> Dict[str, Any]:
    """
    Load a configuration profile.
    
    Args:
        profile_name: Name of the profile to load
        is_private: Whether this is a private profile
        
    Returns:
        Configuration dictionary
        
    Raises:
        FileNotFoundError: If profile doesn't exist
    """
    profile_path = get_profile_path(profile_name, is_private)
    
    if not profile_path.exists():
        raise FileNotFoundError(f"Profile '{profile_name}' not found")
    
    config = load_config(profile_path)
    
    # Remove metadata before returning
    if '_metadata' in config:
        del config['_metadata']
    
    return config