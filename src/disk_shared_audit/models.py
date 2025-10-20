"""Data models for user and resource information."""
from dataclasses import dataclass
from typing import List, Optional


@dataclass
class User:
    """User information model."""
    id: str
    email: str
    nickname: str
    first_name: str
    last_name: str
    middle_name: str
    display_name: str
    position: str
    language: str
    timezone: str
    is_admin: bool
    is_enabled: bool
    is_robot: bool
    is_dismissed: bool
    
    @classmethod
    def from_api_response(cls, data: dict) -> 'User':
        """Create User instance from API response data."""
        name = data.get('name', {})
        return cls(
            id=data.get('id', ''),
            email=data.get('email', ''),
            nickname=data.get('nickname', ''),
            first_name=name.get('first', ''),
            last_name=name.get('last', ''),
            middle_name=name.get('middle', ''),
            display_name=data.get('displayName', ''),
            position=data.get('position', ''),
            language=data.get('language', ''),
            timezone=data.get('timezone', ''),
            is_admin=data.get('isAdmin', False),
            is_enabled=data.get('isEnabled', False),
            is_robot=data.get('isRobot', False),
            is_dismissed=data.get('isDismissed', False)
        )
    
    def to_csv_dict(self) -> dict:
        """Convert to dictionary for CSV export."""
        return {
            'ID': self.id,
            'Email': self.email,
            'Login': self.nickname,
            'Fname': self.first_name,
            'Lname': self.last_name,
            'Mname': self.middle_name,
            'DisplayName': self.display_name,
            'Position': self.position,
            'Language': self.language,
            'Timezone': self.timezone,
            'Admin': self.is_admin,
            'Enabled': self.is_enabled
        }


@dataclass
class ResourceAccess:
    """Resource access information model."""
    email: str
    path: str
    access_type: str
    rights: str
    user_id: str = ''
    shared_email: str = ''
    external_user: bool = False
    
    def to_csv_dict(self) -> dict:
        """Convert to dictionary for CSV export."""
        return {
            'email': self.email,
            'path': self.path,
            'access_type': self.access_type,
            'rights': self.rights,
            'user_id': self.user_id,
            'shared_email': self.shared_email,
            'external_user': self.external_user
        }


def filter_valid_users(users: List[User], prefix: str = '113', min_length: int = 16) -> List[User]:
    """
    Filter users by ID criteria.
    
    Args:
        users: List of User objects
        prefix: Required ID prefix (default: '113')
        min_length: Minimum ID length (default: 16)
        
    Returns:
        Filtered list of User objects
    """
    filtered = []
    for user in users:
        # Skip robots
        if user.is_robot:
            continue
        
        # Check ID length
        if len(user.id) < min_length:
            continue
        
        # Check ID prefix
        if not user.id.startswith(prefix):
            continue
        
        filtered.append(user)
    
    return filtered

