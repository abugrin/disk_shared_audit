"""Configuration management for Disk Shared Audit application."""
import json
import logging
from pathlib import Path
from typing import Optional

logger = logging.getLogger(__name__)


class ConfigManager:
    """Manages application configuration stored in JSON format in user's home directory."""
    
    CONFIG_FILENAME = ".disk_shared_audit_config.json"
    
    def __init__(self):
        """Initialize configuration manager."""
        self.config_path = self._get_config_path()
        self._config = self._load_config()
    
    def _get_config_path(self) -> Path:
        """Get the configuration file path based on OS."""
        home_dir = Path.home()
        return home_dir / self.CONFIG_FILENAME
    
    def _load_config(self) -> dict:
        """Load configuration from file."""
        if self.config_path.exists():
            try:
                with open(self.config_path, 'r', encoding='utf-8') as f:
                    config = json.load(f)
                    logger.debug(f"Конфигурация загружена из {self.config_path}")
                    return config
            except json.JSONDecodeError as e:
                logger.error(f"Ошибка разбора файла конфигурации: {e}")
                logger.info("Создание новой конфигурации")
                return {}
            except Exception as e:
                logger.error(f"Ошибка загрузки конфигурации: {e}")
                return {}
        else:
            logger.debug(f"Файл конфигурации не найден по пути {self.config_path}, используются значения по умолчанию")
            return {}
    
    def _save_config(self) -> None:
        """Save configuration to file."""
        try:
            with open(self.config_path, 'w', encoding='utf-8') as f:
                json.dump(self._config, f, indent=2, ensure_ascii=False)
            logger.debug(f"Конфигурация сохранена в {self.config_path}")
        except Exception as e:
            logger.error(f"Ошибка сохранения конфигурации: {e}")
            raise
    
    @property
    def org_id(self) -> Optional[str]:
        """Get organization ID."""
        return self._config.get('org_id')
    
    @org_id.setter
    def org_id(self, value: str) -> None:
        """Set organization ID."""
        self._config['org_id'] = value
        self._save_config()
        logger.info("ID организации обновлен")
    
    @property
    def token(self) -> Optional[str]:
        """Get OAuth token."""
        return self._config.get('token')
    
    @token.setter
    def token(self, value: str) -> None:
        """Set OAuth token."""
        self._config['token'] = value
        self._save_config()
        logger.info("OAuth токен обновлен")
    
    def is_configured(self) -> bool:
        """Check if both org_id and token are configured."""
        return bool(self.org_id and self.token)
    
    def get_config_info(self) -> dict:
        """Get configuration information for display."""
        return {
            'config_path': str(self.config_path),
            'org_id': self.org_id or 'Not set',
            'token': '***' + self.token[-8:] if self.token else 'Not set',
            'configured': self.is_configured()
        }
    
    def clear(self) -> None:
        """Clear all configuration."""
        self._config = {}
        self._save_config()
        logger.info("Конфигурация очищена")

