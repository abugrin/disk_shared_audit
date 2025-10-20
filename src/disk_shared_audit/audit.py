"""Audit processing logic for disk shared resources."""
import json
import logging
from typing import Dict, List

from rich.console import Console

from .api_client import APIError, Y360APIClient
from .models import ResourceAccess, User

logger = logging.getLogger(__name__)
console = Console()


class AuditProcessor:
    """Process disk resource access audit."""
    
    def __init__(self, api_client: Y360APIClient):
        """
        Initialize audit processor.
        
        Args:
            api_client: Y360 API client instance
        """
        self.api_client = api_client
        self.users_lookup: Dict[str, str] = {}
        self.failed_resources: List[Dict[str, str]] = []  # Track resources that failed both methods
    
    def load_users_lookup(self, users: List[User]) -> None:
        """
        Load users into lookup dictionary for fast access.
        
        Args:
            users: List of User objects
        """
        self.users_lookup = {user.id: user.email for user in users}
        logger.info(f"Загружено {len(self.users_lookup)} пользователей в словарь поиска")
    
    def process_user_resources(self, user: User) -> List[ResourceAccess]:
        """
        Process all public resources for a user.
        
        Args:
            user: User object
            
        Returns:
            List of ResourceAccess objects
        """
        access_list = []
        
        try:
            # Get user's public resources
            resources = self.api_client.get_user_public_resources(user.id)
            
            if not resources:
                logger.debug(f"Публичные ресурсы не найдены для пользователя {user.email}")
                return access_list
            
            logger.debug(f"Обработка {len(resources)} ресурсов для пользователя {user.email}")
            
            # Process each resource
            for resource in resources:
                resource_accesses = self._process_resource(user, resource)
                access_list.extend(resource_accesses)
        
        except APIError as e:
            logger.error(f"Ошибка API при обработке ресурсов для пользователя {user.email}: {e.message}")
            if e.response_data:
                logger.error(f"Данные ответа об ошибке: {json.dumps(e.response_data, ensure_ascii=False)}")
        
        except Exception as e:
            logger.error(f"Неожиданная ошибка при обработке ресурсов для пользователя {user.email}: {type(e).__name__} - {e}")
        
        return access_list
    
    def _process_resource(self, user: User, resource: dict) -> List[ResourceAccess]:
        """
        Process a single resource and extract access information.
        
        Args:
            user: User object (owner)
            resource: Resource dictionary from API
            
        Returns:
            List of ResourceAccess objects
        """
        access_list = []
        resource_path = resource.get('path', '')
        resource_name = resource.get('name', '')
        resource_type = resource.get('type', '')
        public_hash = resource.get('public_hash', '')
        
        logger.debug(f"Обработка ресурса {resource_type}: {resource_name} по пути {resource_path}")
        
        try:
            # Try to get settings by public_hash first (more reliable method)
            if public_hash:
                logger.debug(f"Использование public_hash для ресурса {resource_path}: {public_hash}")
                try:
                    settings = self.api_client.get_public_settings_by_key(public_hash)
                    logger.debug(f"Настройки успешно получены методом get_public_settings_by_key для {resource_path}")
                except APIError as e:
                    # If hash method fails, try by path as fallback
                    logger.info(
                        f"Не удалось получить настройки методом get_public_settings_by_key для {resource_path}. "
                        f"Ошибка: {e.message}. Попытка использовать альтернативный метод get_public_settings_by_path"
                    )
                    try:
                        settings = self.api_client.get_public_settings_by_path(user.id, resource_path)
                        logger.info(f"Настройки успешно получены альтернативным методом для {resource_path}")
                    except APIError as e2:
                        logger.error(
                            f"Не удалось получить настройки для {resource_path} обоими методами. "
                            f"Первая ошибка (by_key): {e.message}, вторая ошибка (by_path): {e2.message}"
                        )
                        # Track failed resource
                        self.failed_resources.append({
                            'email': user.email,
                            'path': resource_path
                        })
                        # Show only path to console
                        console.print(f"[yellow]⚠ Ошибка обработки: {resource_path}[/yellow]")
                        return access_list
            else:
                # No public_hash available, use path method directly
                logger.debug(f"public_hash недоступен для {resource_path}, используется метод by_path")
                try:
                    settings = self.api_client.get_public_settings_by_path(user.id, resource_path)
                    logger.debug(f"Настройки успешно получены методом get_public_settings_by_path для {resource_path}")
                except APIError as e:
                    logger.error(
                        f"Не удалось получить настройки для {resource_path}. "
                        f"public_hash недоступен, метод by_path вернул ошибку: {e.message}"
                    )
                    # Track failed resource
                    self.failed_resources.append({
                        'email': user.email,
                        'path': resource_path
                    })
                    # Show only path to console
                    console.print(f"[yellow]⚠ Ошибка обработки: {resource_path}[/yellow]")
                    return access_list
            
            # Process access settings
            accesses = settings.get('accesses', [])
            
            for access in accesses:
                access_type = access.get('type', '')
                
                # Skip owner access
                if access_type == 'owner':
                    continue
                
                rights = access.get('rights', [])
                rights_str = rights[0] if rights else ''
                
                if access_type == 'macro':
                    # Macro access (all/employees)
                    macros = access.get('macros', [])
                    macro_type = macros[0] if macros else ''
                    
                    resource_access = ResourceAccess(
                        email=user.email,
                        path=resource_path,
                        access_type=macro_type,
                        rights=rights_str
                    )
                    access_list.append(resource_access)
                    logger.debug(f"Добавлен макро-доступ: {macro_type} с правами {rights_str}")
                
                elif access_type in ('user', 'group', 'department'):
                    # User/group/department access
                    access_id = str(access.get('id', ''))
                    org_id = access.get('org_id')
                    
                    # Lookup email if it's a user
                    shared_email = ''
                    if access_type == 'user':
                        shared_email = self.users_lookup.get(access_id, '')
                    
                    # Determine if external user
                    external_user = (access_type == 'user' and not org_id)
                    
                    resource_access = ResourceAccess(
                        email=user.email,
                        path=resource_path,
                        access_type=access_type,
                        rights=rights_str,
                        user_id=access_id,
                        shared_email=shared_email,
                        external_user=external_user
                    )
                    access_list.append(resource_access)
                    logger.debug(f"Добавлен {access_type} доступ для {access_id} с правами {rights_str}")
        
        except APIError as e:
            logger.error(f"Ошибка API при получении настроек для ресурса {resource_path}: {e.message}")
            if e.response_data:
                logger.error(f"Данные ответа об ошибке: {json.dumps(e.response_data, ensure_ascii=False)}")
        
        except json.JSONDecodeError as e:
            logger.error(f"Ошибка декодирования JSON при обработке ресурса {resource_path}: {e}")
        
        except Exception as e:
            logger.error(f"Неожиданная ошибка при обработке ресурса {resource_path}: {type(e).__name__} - {e}")
        
        return access_list

