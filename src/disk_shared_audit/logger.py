"""Logging configuration for Disk Shared Audit application."""
import logging
import sys
from pathlib import Path
from datetime import datetime
from typing import Optional


class LoggerConfig:
    """Configure logging for the application."""
    
    LOG_FORMAT = '%(asctime)s - %(name)s - %(levelname)s - %(message)s'
    DATE_FORMAT = '%Y-%m-%d %H:%M:%S'
    
    @staticmethod
    def setup_logging(log_dir: str = "logs", log_level: int = logging.INFO) -> None:
        """
        Setup logging configuration.
        
        Args:
            log_dir: Directory for log files
            log_level: Logging level (default: INFO)
        """
        # Create logs directory if it doesn't exist
        log_path = Path(log_dir)
        log_path.mkdir(exist_ok=True)
        
        # Generate log filename with timestamp
        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
        log_file = log_path / f"disk_audit_{timestamp}.log"
        
        # Configure root logger
        root_logger = logging.getLogger()
        root_logger.setLevel(logging.DEBUG)  # Set to DEBUG to capture all details in file
        
        # Remove existing handlers
        root_logger.handlers.clear()
        
        # File handler (logs everything)
        file_handler = logging.FileHandler(log_file, encoding='utf-8')
        file_handler.setLevel(logging.DEBUG)
        file_formatter = logging.Formatter(LoggerConfig.LOG_FORMAT, LoggerConfig.DATE_FORMAT)
        file_handler.setFormatter(file_formatter)
        root_logger.addHandler(file_handler)
        
        # Console handler (only for critical errors - we'll use rich for info display)
        # This prevents double output with rich console
        # Technical errors (ERROR level) go only to file, user sees only CRITICAL
        console_handler = logging.StreamHandler(sys.stderr)
        console_handler.setLevel(logging.CRITICAL)
        console_formatter = logging.Formatter('%(levelname)s: %(message)s')
        console_handler.setFormatter(console_formatter)
        root_logger.addHandler(console_handler)
        
        # Reduce noise from httpx/httpcore
        logging.getLogger('httpx').setLevel(logging.WARNING)
        logging.getLogger('httpcore').setLevel(logging.WARNING)
        
        logging.info(f"Логирование инициализировано. Файл лога: {log_file}")
    
    @staticmethod
    def get_logger(name: str) -> logging.Logger:
        """Get a logger instance for a module."""
        return logging.getLogger(name)

