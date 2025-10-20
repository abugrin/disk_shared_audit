"""API client for Yandex 360 Directory and Disk APIs."""
import json
import logging
import time
from collections import deque
from typing import Any, Dict, List, Optional
from urllib.parse import urlencode, quote

import httpx

logger = logging.getLogger(__name__)


class APIError(Exception):
    """Base exception for API errors."""
    
    def __init__(self, message: str, status_code: Optional[int] = None, response_data: Optional[dict] = None):
        self.message = message
        self.status_code = status_code
        self.response_data = response_data
        super().__init__(self.message)


class Y360APIClient:
    """Client for Yandex 360 API."""
    
    BASE_URL = "https://api360.yandex.net"
    DISK_API_URL = "https://cloud-api.yandex.net"
    TIMEOUT = 30.0
    MAX_REQUESTS_PER_SECOND = 10
    
    def __init__(self, token: str, org_id: str):
        """
        Initialize API client.
        
        Args:
            token: OAuth token
            org_id: Organization ID
        """
        self.token = token
        self.org_id = org_id
        self.client = httpx.Client(
            headers={
                "Authorization": f"OAuth {token}",
                "Content-Type": "application/json"
            },
            timeout=self.TIMEOUT
        )
        
        # Rate limiting: separate queues for each API endpoint
        self._base_api_requests = deque(maxlen=self.MAX_REQUESTS_PER_SECOND)
        self._disk_api_requests = deque(maxlen=self.MAX_REQUESTS_PER_SECOND)
        
        logger.debug(f"API клиент инициализирован для org_id: {org_id}")
    
    def close(self):
        """Close the HTTP client."""
        self.client.close()
        logger.debug("API клиент закрыт")
    
    def __enter__(self):
        return self
    
    def __exit__(self, exc_type, exc_val, exc_tb):
        self.close()
    
    def _apply_rate_limit(self, api_url: str) -> None:
        """
        Apply rate limiting for API requests.
        
        Args:
            api_url: Base URL of the API (BASE_URL or DISK_API_URL)
        """
        # Select appropriate queue based on API
        if api_url == self.BASE_URL:
            requests_queue = self._base_api_requests
            api_name = "API 360"
        else:
            requests_queue = self._disk_api_requests
            api_name = "Cloud API"
        
        current_time = time.time()
        
        # If we have MAX_REQUESTS_PER_SECOND requests in the queue
        if len(requests_queue) == self.MAX_REQUESTS_PER_SECOND:
            # Check time of the oldest request
            oldest_request_time = requests_queue[0]
            time_diff = current_time - oldest_request_time
            
            # If all requests were made within 1 second, we need to wait
            if time_diff < 1.0:
                sleep_time = 1.0 - time_diff
                logger.warning(
                    f"Достигнут лимит запросов для {api_name} "
                    f"({self.MAX_REQUESTS_PER_SECOND} запросов/сек). "
                    f"Ожидание {sleep_time:.3f} сек"
                )
                time.sleep(sleep_time)
        
        # Add current request time to queue
        requests_queue.append(time.time())
    
    def _handle_response(self, response: httpx.Response, endpoint: str) -> Any:
        """
        Handle API response and errors.
        
        Args:
            response: HTTP response object
            endpoint: API endpoint for logging
            
        Returns:
            Parsed JSON response
            
        Raises:
            APIError: On API errors
        """
        try:
            if response.status_code == 200:
                data = response.json()
                logger.debug(f"Успешный ответ от {endpoint}")
                return data
            else:
                # Log detailed request information (only to file, not to console)
                request_url = str(response.request.url)
                request_params = dict(response.request.url.params)
                
                # Log headers without token
                request_headers = dict(response.request.headers)
                if 'authorization' in request_headers:
                    request_headers['authorization'] = 'OAuth ***'
                
                logger.info(f"Ошибка API {response.status_code} от {endpoint}")
                logger.debug(f"URL запроса: {request_url}")
                logger.debug(f"Параметры запроса: {json.dumps(request_params, ensure_ascii=False)}")
                logger.debug(f"Заголовки запроса: {json.dumps(request_headers, ensure_ascii=False)}")
                
                # Try to parse error response
                try:
                    error_data = response.json()
                    error_message = error_data.get('message', 'Неизвестная ошибка')
                    logger.info(f"Сообщение об ошибке: {error_message}")
                    logger.debug(f"Полный ответ с ошибкой: {json.dumps(error_data, ensure_ascii=False)}")
                except json.JSONDecodeError:
                    error_message = response.text
                    error_data = None
                    logger.info(f"Тело ответа: {error_message}")
                
                raise APIError(
                    f"Ошибка API запроса: {error_message}",
                    status_code=response.status_code,
                    response_data=error_data
                )
        
        except json.JSONDecodeError as e:
            logger.error(f"Не удалось распарсить JSON ответ от {endpoint}: {e}")
            logger.error(f"Сырой ответ: {response.text}")
            raise APIError(f"Некорректный JSON ответ: {e}")
    
    def get_all_users(self) -> List[Dict[str, Any]]:
        """
        Get all users from the organization with pagination.
        
        Returns:
            List of user dictionaries
            
        Raises:
            APIError: On API errors
        """
        logger.info("Получение всех пользователей организации")
        all_users = []
        page = 1
        per_page = 1000
        
        while True:
            endpoint = f"/directory/v1/org/{self.org_id}/users"
            params = {"page": page, "perPage": per_page}
            url = f"{self.BASE_URL}{endpoint}?{urlencode(params)}"
            
            logger.debug(f"Получение страницы {page} пользователей")
            
            try:
                self._apply_rate_limit(self.BASE_URL)
                response = self.client.get(url)
                data = self._handle_response(response, endpoint)
                
                users = data.get('users', [])
                all_users.extend(users)
                
                pages_total = data.get('pages', 0)
                logger.debug(f"Получена страница {page}/{pages_total}, найдено {len(users)} пользователей")
                
                if page >= pages_total:
                    break
                
                page += 1
            
            except httpx.RequestError as e:
                logger.error(f"Сетевая ошибка при получении пользователей: {e}")
                raise APIError(f"Сетевая ошибка: {e}")
        
        logger.info(f"Всего получено {len(all_users)} пользователей")
        return all_users
    
    def get_user_public_resources(self, user_id: str, limit: int = 100) -> List[Dict[str, Any]]:
        """
        Get public resources for a specific user.
        
        Args:
            user_id: User ID
            limit: Maximum number of resources per request
            
        Returns:
            List of public resource dictionaries
            
        Raises:
            APIError: On API errors
        """
        logger.debug(f"Получение публичных ресурсов для пользователя {user_id}")
        all_resources = []
        offset = 0
        max_retries = 2  # 2 additional attempts (3 total)
        
        while True:
            endpoint = "/v1/disk/public/resources/admin/public-resources"
            params = {
                "user_id": user_id,
                "org_id": self.org_id,
                "limit": limit,
                "offset": offset
            }
            url = f"{self.DISK_API_URL}{endpoint}?{urlencode(params)}"
            
            retry_count = 0
            while retry_count <= max_retries:
                try:
                    self._apply_rate_limit(self.DISK_API_URL)
                    response = self.client.get(url)
                    data = self._handle_response(response, endpoint)
                    
                    resources = data.get('items', [])
                    all_resources.extend(resources)
                    
                    logger.debug(f"Получено {len(resources)} ресурсов со смещением {offset}")
                    
                    # Check if we got all resources
                    if len(resources) < limit:
                        logger.debug(f"Всего публичных ресурсов для пользователя {user_id}: {len(all_resources)}")
                        return all_resources
                    
                    offset += limit
                    break  # Success, exit retry loop
                    
                except APIError as e:
                    if e.status_code == 500 and retry_count < max_retries:
                        retry_count += 1
                        logger.warning(
                            f"Ошибка 500 при получении ресурсов для {user_id} "
                            f"(попытка {retry_count}/{max_retries + 1}). Повтор через 1 сек..."
                        )
                        time.sleep(1)
                    else:
                        # Not a 500 error or max retries reached
                        if e.status_code == 500:
                            logger.error(
                                f"Ошибка 500 после {max_retries + 1} попыток для {user_id}"
                            )
                        raise
                
                except httpx.RequestError as e:
                    logger.error(f"Сетевая ошибка при получении публичных ресурсов: {e}")
                    raise APIError(f"Сетевая ошибка: {e}")
        
        logger.debug(f"Всего публичных ресурсов для пользователя {user_id}: {len(all_resources)}")
        return all_resources
    
    def get_public_settings_by_path(self, user_id: str, path: str) -> Dict[str, Any]:
        """
        Get public settings for a resource by user ID and path.
        
        Args:
            user_id: User ID
            path: Resource path
            
        Returns:
            Public settings dictionary
            
        Raises:
            APIError: On API errors
        """
        endpoint = "/v1/disk/public/resources/admin/public-settings-by-path"
        params = {
            "user_id": user_id,
            "path": path
        }
        url = f"{self.DISK_API_URL}{endpoint}?{urlencode(params, quote_via=quote)}"
        
        logger.debug(f"Получение публичных настроек для пути: {path}")
        
        try:
            self._apply_rate_limit(self.DISK_API_URL)
            response = self.client.get(url)
            return self._handle_response(response, endpoint)
        
        except httpx.RequestError as e:
            logger.error(f"Сетевая ошибка при получении публичных настроек по пути: {e}")
            raise APIError(f"Сетевая ошибка: {e}")
    
    def get_public_settings_by_key(self, public_key: str) -> Dict[str, Any]:
        """
        Get public settings for a resource by public key.
        
        Args:
            public_key: Public key/hash of the resource
            
        Returns:
            Public settings dictionary
            
        Raises:
            APIError: On API errors
        """
        endpoint = "/v1/disk/public/resources/admin/public-settings"
        params = {"public_key": public_key}
        url = f"{self.DISK_API_URL}{endpoint}?{urlencode(params, quote_via=quote)}"
        
        logger.debug(f"Получение публичных настроек по ключу")
        
        try:
            self._apply_rate_limit(self.DISK_API_URL)
            response = self.client.get(url)
            return self._handle_response(response, endpoint)
        
        except httpx.RequestError as e:
            logger.error(f"Сетевая ошибка при получении публичных настроек по ключу: {e}")
            raise APIError(f"Сетевая ошибка: {e}")

