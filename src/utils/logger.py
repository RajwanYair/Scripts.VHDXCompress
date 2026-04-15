"""
Logging utilities for VHDX Compression Tool
Provides structured logging with rotation and multiple output formats
"""

import logging
import logging.handlers
import sys
from pathlib import Path
from typing import Dict, Any, Optional


class ColoredFormatter(logging.Formatter):
    """Colored console formatter for better readability."""
    
    # ANSI color codes
    COLORS = {
        'DEBUG': '\\033[36m',     # Cyan
        'INFO': '\\033[32m',      # Green
        'WARNING': '\\033[33m',   # Yellow
        'ERROR': '\\033[31m',     # Red
        'CRITICAL': '\\033[35m'   # Magenta
    }
    RESET = '\\033[0m'
    
    def format(self, record):
        # Add color to level name
        if record.levelname in self.COLORS:
            record.levelname = (
                f"{self.COLORS[record.levelname]}{record.levelname}{self.RESET}"
            )
        
        return super().format(record)


def setup_logger(config: Dict[str, Any], log_file: Optional[Path] = None) -> logging.Logger:
    """
    Setup logger with configuration.
    
    Args:
        config: Configuration dictionary
        log_file: Optional custom log file path
        
    Returns:
        Configured logger instance
    """
    # Create logger
    logger = logging.getLogger('vhdx_compress')
    logger.setLevel(getattr(logging, config['logging']['level']))
    
    # Clear any existing handlers
    logger.handlers.clear()
    
    # Console handler
    if config['logging']['console_output']:
        console_handler = logging.StreamHandler(sys.stdout)
        
        # Use colored formatter for console
        console_formatter = ColoredFormatter(
            fmt='%(asctime)s - %(levelname)s - %(message)s',
            datefmt='%H:%M:%S'
        )
        console_handler.setFormatter(console_formatter)
        console_handler.setLevel(logging.INFO)  # Less verbose on console
        logger.addHandler(console_handler)
    
    # File handler with rotation
    if log_file is None:
        # Create default log file path
        log_dir = Path.cwd() / 'logs'
        log_dir.mkdir(exist_ok=True)
        log_file = log_dir / 'vhdx_compress.log'
    else:
        # Ensure log directory exists
        log_file.parent.mkdir(parents=True, exist_ok=True)
    
    file_handler = logging.handlers.RotatingFileHandler(
        log_file,
        maxBytes=config['logging']['rotation']['max_bytes'],
        backupCount=config['logging']['rotation']['backup_count'],
        encoding='utf-8'
    )
    
    # File formatter (no colors)
    file_formatter = logging.Formatter(
        fmt=config['logging']['format'],
        datefmt='%Y-%m-%d %H:%M:%S'
    )
    file_handler.setFormatter(file_formatter)
    logger.addHandler(file_handler)
    
    return logger


class ProgressLogger:
    """Logger that can track progress for operations."""
    
    def __init__(self, logger: logging.Logger, operation_name: str, total_items: int):
        self.logger = logger
        self.operation_name = operation_name
        self.total_items = total_items
        self.completed_items = 0
        self.last_percentage = -1
    
    def update(self, message: str = "") -> None:
        """Update progress and log if percentage changed."""
        self.completed_items += 1
        percentage = int((self.completed_items / self.total_items) * 100)
        
        if percentage != self.last_percentage and percentage % 10 == 0:
            progress_msg = f"{self.operation_name}: {percentage}% complete"
            if message:
                progress_msg += f" - {message}"
            
            self.logger.info(progress_msg)
            self.last_percentage = percentage
    
    def complete(self, message: str = "") -> None:
        """Mark operation as complete."""
        complete_msg = f"{self.operation_name}: Complete"
        if message:
            complete_msg += f" - {message}"
        
        self.logger.info(complete_msg)


class GUILogHandler(logging.Handler):
    """Custom log handler that can send logs to GUI components."""
    
    def __init__(self, callback_func):
        super().__init__()
        self.callback_func = callback_func
        self.buffer = []
        self.max_buffer_size = 1000
    
    def emit(self, record):
        """Emit a log record."""
        try:
            msg = self.format(record)
            
            # Add to buffer
            self.buffer.append({
                'timestamp': record.created,
                'level': record.levelname,
                'message': msg
            })
            
            # Maintain buffer size
            if len(self.buffer) > self.max_buffer_size:
                self.buffer = self.buffer[-self.max_buffer_size:]
            
            # Send to callback
            if self.callback_func:
                self.callback_func(record.levelname, msg)
        
        except Exception:
            self.handleError(record)
    
    def get_recent_logs(self, count: int = 100):
        """Get recent log entries."""
        return self.buffer[-count:]


def add_gui_handler(logger: logging.Logger, callback_func) -> GUILogHandler:
    """
    Add GUI log handler to existing logger.
    
    Args:
        logger: Logger to add handler to
        callback_func: Function to call with log messages
        
    Returns:
        GUI log handler instance
    """
    gui_handler = GUILogHandler(callback_func)
    
    # Simple formatter for GUI
    gui_formatter = logging.Formatter('%(asctime)s - %(levelname)s - %(message)s')
    gui_handler.setFormatter(gui_formatter)
    
    logger.addHandler(gui_handler)
    return gui_handler


def create_operation_logger(parent_logger: logging.Logger, operation_name: str) -> logging.Logger:
    """
    Create a child logger for a specific operation.
    
    Args:
        parent_logger: Parent logger
        operation_name: Name of the operation
        
    Returns:
        Child logger with operation name prefix
    """
    child_logger = parent_logger.getChild(operation_name)
    return child_logger


class LogCapture:
    """Context manager to capture logs for testing or analysis."""
    
    def __init__(self, logger: logging.Logger, level: int = logging.INFO):
        self.logger = logger
        self.level = level
        self.handler = None
        self.records = []
    
    def __enter__(self):
        # Create memory handler
        self.handler = logging.handlers.MemoryHandler(capacity=1000)
        self.handler.setLevel(self.level)
        
        # Add to logger
        self.logger.addHandler(self.handler)
        return self
    
    def __exit__(self, exc_type, exc_val, exc_tb):
        # Remove handler and store records
        self.logger.removeHandler(self.handler)
        self.records = self.handler.buffer.copy()
        self.handler.close()
    
    def get_records(self):
        """Get captured log records."""
        return self.records
    
    def get_messages(self):
        """Get captured log messages as strings."""
        return [record.getMessage() for record in self.records]


def setup_development_logging() -> logging.Logger:
    """Setup logging for development/testing."""
    logger = logging.getLogger('vhdx_compress')
    logger.setLevel(logging.DEBUG)
    
    # Clear existing handlers
    logger.handlers.clear()
    
    # Console handler with colors
    console_handler = logging.StreamHandler(sys.stdout)
    console_formatter = ColoredFormatter(
        fmt='%(asctime)s - %(name)s - %(levelname)s - %(funcName)s:%(lineno)d - %(message)s',
        datefmt='%H:%M:%S'
    )
    console_handler.setFormatter(console_formatter)
    logger.addHandler(console_handler)
    
    return logger


def log_system_info(logger: logging.Logger) -> None:
    """Log system information for debugging."""
    import platform
    import sys
    
    logger.info("=== System Information ===")
    logger.info(f"Platform: {platform.platform()}")
    logger.info(f"Python: {sys.version}")
    logger.info(f"Architecture: {platform.architecture()}")
    logger.info(f"Processor: {platform.processor()}")
    
    # Log available disk space
    import shutil
    try:
        total, used, free = shutil.disk_usage("/")
        logger.info(f"Disk usage: {used // (1024**3)}GB used / {total // (1024**3)}GB total")
    except Exception:
        pass  # Ignore disk space check errors


def log_performance_metrics(logger: logging.Logger, operation: str, duration: float, 
                          items_processed: int = 0, bytes_processed: int = 0) -> None:
    """Log performance metrics for an operation."""
    logger.info(f"=== Performance Metrics: {operation} ===")
    logger.info(f"Duration: {duration:.2f} seconds")
    
    if items_processed > 0:
        rate = items_processed / duration
        logger.info(f"Items processed: {items_processed} ({rate:.2f} items/second)")
    
    if bytes_processed > 0:
        mb_processed = bytes_processed / (1024 * 1024)
        rate = mb_processed / duration
        logger.info(f"Data processed: {mb_processed:.2f} MB ({rate:.2f} MB/second)")


# Module-level convenience functions
def get_logger(name: str = None) -> logging.Logger:
    """Get logger instance."""
    if name is None:
        name = 'vhdx_compress'
    return logging.getLogger(name)


def debug(message: str) -> None:
    """Log debug message."""
    get_logger().debug(message)


def info(message: str) -> None:
    """Log info message."""
    get_logger().info(message)


def warning(message: str) -> None:
    """Log warning message."""
    get_logger().warning(message)


def error(message: str) -> None:
    """Log error message."""
    get_logger().error(message)


def critical(message: str) -> None:
    """Log critical message."""
    get_logger().critical(message)