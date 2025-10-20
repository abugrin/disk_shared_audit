"""File handling utilities for CSV and XLSX operations."""
import csv
import logging
from pathlib import Path
from typing import List

from openpyxl import Workbook

from .models import ResourceAccess, User

logger = logging.getLogger(__name__)


class FileHandler:
    """Handle file operations for users and audit data."""
    
    USER_CSV_HEADERS = [
        'ID', 'Email', 'Login', 'Fname', 'Lname', 'Mname',
        'DisplayName', 'Position', 'Language', 'Timezone', 'Admin', 'Enabled'
    ]
    
    AUDIT_CSV_HEADERS = [
        'email', 'path', 'access_type', 'rights',
        'user_id', 'shared_email', 'external_user'
    ]
    
    @staticmethod
    def save_users_to_csv(users: List[User], filename: str) -> None:
        """
        Save users list to CSV file.
        
        Args:
            users: List of User objects
            filename: Output filename
        """
        logger.info(f"Сохранение {len(users)} пользователей в {filename}")
        
        try:
            with open(filename, 'w', newline='', encoding='utf-8') as f:
                writer = csv.DictWriter(f, fieldnames=FileHandler.USER_CSV_HEADERS)
                writer.writeheader()
                
                for user in users:
                    writer.writerow(user.to_csv_dict())
            
            logger.info(f"Пользователи успешно сохранены в {filename}")
        
        except Exception as e:
            logger.error(f"Ошибка сохранения пользователей в CSV: {e}")
            raise
    
    @staticmethod
    def load_users_from_csv(filename: str) -> List[dict]:
        """
        Load users from CSV file.
        
        Args:
            filename: Input filename
            
        Returns:
            List of user dictionaries
        """
        logger.info(f"Загрузка пользователей из {filename}")
        users = []
        
        try:
            with open(filename, 'r', encoding='utf-8') as f:
                reader = csv.DictReader(f)
                for row in reader:
                    users.append(row)
            
            logger.info(f"Загружено {len(users)} пользователей из {filename}")
            return users
        
        except FileNotFoundError:
            logger.error(f"Файл не найден: {filename}")
            raise
        
        except Exception as e:
            logger.error(f"Ошибка загрузки пользователей из CSV: {e}")
            raise
    
    @staticmethod
    def load_emails_from_csv(filename: str) -> List[str]:
        """
        Load email addresses from CSV file (single column with 'Email' header).
        
        Args:
            filename: Input filename
            
        Returns:
            List of email addresses
        """
        logger.info(f"Загрузка email адресов из {filename}")
        emails = []
        
        try:
            with open(filename, 'r', encoding='utf-8') as f:
                reader = csv.DictReader(f)
                for row in reader:
                    email = row.get('Email', '').strip()
                    if email:
                        emails.append(email)
            
            logger.info(f"Загружено {len(emails)} email адресов из {filename}")
            return emails
        
        except FileNotFoundError:
            logger.error(f"Файл не найден: {filename}")
            raise
        
        except KeyError:
            logger.error(f"CSV файл должен иметь столбец 'Email'")
            raise ValueError("CSV файл должен иметь столбец 'Email'")
        
        except Exception as e:
            logger.error(f"Ошибка загрузки email адресов из CSV: {e}")
            raise
    
    @staticmethod
    def save_audit_to_csv(accesses: List[ResourceAccess], filename: str) -> None:
        """
        Save audit results to CSV file.
        
        Args:
            accesses: List of ResourceAccess objects
            filename: Output filename
        """
        logger.info(f"Сохранение {len(accesses)} записей доступа в {filename}")
        
        try:
            with open(filename, 'w', newline='', encoding='utf-8') as f:
                writer = csv.DictWriter(f, fieldnames=FileHandler.AUDIT_CSV_HEADERS)
                writer.writeheader()
                
                for access in accesses:
                    writer.writerow(access.to_csv_dict())
            
            logger.info(f"Данные аудита успешно сохранены в {filename}")
        
        except Exception as e:
            logger.error(f"Ошибка сохранения данных аудита в CSV: {e}")
            raise
    
    @staticmethod
    def save_audit_to_xlsx(accesses: List[ResourceAccess], filename: str) -> None:
        """
        Save audit results to XLSX file.
        
        Args:
            accesses: List of ResourceAccess objects
            filename: Output filename
        """
        logger.info(f"Сохранение {len(accesses)} записей доступа в {filename}")
        
        try:
            wb = Workbook()
            ws = wb.active
            ws.title = "Audit Report"
            
            # Write headers
            ws.append(FileHandler.AUDIT_CSV_HEADERS)
            
            # Write data
            for access in accesses:
                row_data = access.to_csv_dict()
                ws.append([row_data[header] for header in FileHandler.AUDIT_CSV_HEADERS])
            
            # Auto-adjust column widths
            for column in ws.columns:
                max_length = 0
                column_letter = column[0].column_letter
                
                for cell in column:
                    try:
                        if len(str(cell.value)) > max_length:
                            max_length = len(str(cell.value))
                    except:
                        pass
                
                adjusted_width = min(max_length + 2, 50)
                ws.column_dimensions[column_letter].width = adjusted_width
            
            # Add autofilter to header row
            ws.auto_filter.ref = ws.dimensions
            
            wb.save(filename)
            logger.info(f"Данные аудита успешно сохранены в {filename}")
        
        except Exception as e:
            logger.error(f"Ошибка сохранения данных аудита в XLSX: {e}")
            raise

