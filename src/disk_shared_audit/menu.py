"""Interactive Rich menu interface for the application."""
import logging
from datetime import datetime
from pathlib import Path
from typing import Optional

from rich.console import Console
from rich.panel import Panel
from rich.prompt import Prompt, Confirm
from rich.table import Table
from rich.progress import Progress, SpinnerColumn, TextColumn, BarColumn, TaskProgressColumn

from .api_client import APIError, Y360APIClient
from .audit import AuditProcessor
from .config import ConfigManager
from .file_handlers import FileHandler
from .models import User, filter_valid_users

logger = logging.getLogger(__name__)


class Menu:
    """Interactive menu for disk shared audit application."""
    
    def __init__(self, config: ConfigManager, console: Console):
        """
        Initialize menu.
        
        Args:
            config: Configuration manager
            console: Rich console instance
        """
        self.config = config
        self.console = console
    
    def show_banner(self) -> None:
        """Display application banner."""
        banner = """
[bold cyan]╔══════════════════════════════════════════════════╗
║     Аудит общих ресурсов - Yandex 360            ║
║                                                  ║
║  Аудит и управление общими ресурсами диска       ║
╚══════════════════════════════════════════════════╝[/bold cyan]
        """
        self.console.print(banner)
    
    def show_main_menu(self) -> str:
        """
        Display main menu and get user choice.
        
        Returns:
            User's menu choice
        """
        self.console.print()
        menu_panel = Panel(
            "[1] Запустить аудит общих ресурсов всех пользователей\n"
            "[2] Экспортировать всех пользователей в CSV файл\n"
            "[3] Запустить аудит из CSV файла (полные данные пользователей)\n"
            "[4] Запустить аудит из CSV файла (только email адреса)\n"
            "[5] Настройки\n"
            "[6] Выход",
            title="[bold]Главное меню[/bold]",
            border_style="cyan"
        )
        self.console.print(menu_panel)
        
        choice = Prompt.ask(
            "Выберите опцию",
            choices=["1", "2", "3", "4", "5", "6"],
            default="6"
        )
        return choice
    
    def show_settings_menu(self) -> None:
        """Display and handle settings menu."""
        while True:
            self.console.print()
            
            # Display current configuration
            config_info = self.config.get_config_info()
            
            settings_table = Table(title="Текущая конфигурация", border_style="blue")
            settings_table.add_column("Настройка", style="cyan")
            settings_table.add_column("Значение", style="green")
            
            settings_table.add_row("Файл конфигурации", config_info['config_path'])
            settings_table.add_row("ID организации", config_info['org_id'])
            settings_table.add_row("OAuth токен", config_info['token'])
            settings_table.add_row("Статус", 
                                  "[green]✓ Настроено[/green]" if config_info['configured'] 
                                  else "[red]✗ Не настроено[/red]")
            
            self.console.print(settings_table)
            
            self.console.print()
            settings_panel = Panel(
                "[1] Установить ID организации\n"
                "[2] Установить OAuth токен\n"
                "[3] Очистить конфигурацию\n"
                "[4] Вернуться в главное меню",
                title="[bold]Настройки[/bold]",
                border_style="blue"
            )
            self.console.print(settings_panel)
            
            choice = Prompt.ask(
                "Выберите опцию",
                choices=["1", "2", "3", "4"],
                default="4"
            )
            
            if choice == "1":
                org_id = Prompt.ask("Введите ID организации")
                self.config.org_id = org_id
                self.console.print("[green]✓ ID организации обновлен[/green]")
            
            elif choice == "2":
                token = Prompt.ask("Введите OAuth токен", password=True)
                self.config.token = token
                self.console.print("[green]✓ OAuth токен обновлен[/green]")
            
            elif choice == "3":
                if Confirm.ask("Вы уверены, что хотите очистить всю конфигурацию?"):
                    self.config.clear()
                    self.console.print("[green]✓ Конфигурация очищена[/green]")
            
            elif choice == "4":
                break
    
    def check_configuration(self) -> bool:
        """
        Check if application is properly configured.
        
        Returns:
            True if configured, False otherwise
        """
        if not self.config.is_configured():
            self.console.print("[red]✗ Приложение не настроено![/red]")
            self.console.print("[yellow]Пожалуйста, настройте ID организации и OAuth токен в разделе Настройки.[/yellow]")
            return False
        return True
    
    def run_full_audit(self) -> None:
        """Run audit on all users in the organization."""
        if not self.check_configuration():
            return
        
        self.console.print("\n[bold cyan]Запуск полного аудита[/bold cyan]\n")
        
        try:
            with Y360APIClient(self.config.token, self.config.org_id) as api_client:
                # Fetch all users
                self.console.print("[cyan]→[/cyan] Получение пользователей организации...")
                
                with Progress(
                    SpinnerColumn(),
                    TextColumn("[progress.description]{task.description}"),
                    console=self.console
                ) as progress:
                    task = progress.add_task("Загрузка пользователей...", total=None)
                    users_data = api_client.get_all_users()
                    progress.update(task, completed=True)
                
                # Convert to User objects
                users = [User.from_api_response(u) for u in users_data]
                self.console.print(f"[green]✓[/green] Получено {len(users)} пользователей")
                
                # Filter valid users
                valid_users = filter_valid_users(users, prefix='113', min_length=16)
                self.console.print(f"[green]✓[/green] Отфильтровано {len(valid_users)} валидных пользователей")
                
                if not valid_users:
                    self.console.print("[yellow]Не найдено валидных пользователей для обработки.[/yellow]")
                    return
                
                # Process audit
                self._process_audit(api_client, valid_users)
        
        except APIError as e:
            self.console.print(f"[red]✗ Ошибка API: {e.message}[/red]")
            logger.error(f"API error in full audit: {e}")
        
        except Exception as e:
            self.console.print(f"[red]✗ Ошибка: {e}[/red]")
            logger.error(f"Unexpected error in full audit: {e}")
    
    def export_users(self) -> None:
        """Export all users to CSV file."""
        if not self.check_configuration():
            return
        
        self.console.print("\n[bold cyan]Экспорт пользователей в CSV[/bold cyan]\n")
        
        filename = Prompt.ask(
            "Введите имя выходного файла",
            default=f"users_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv"
        )
        
        try:
            with Y360APIClient(self.config.token, self.config.org_id) as api_client:
                self.console.print("[cyan]→[/cyan] Получение пользователей...")
                
                with Progress(
                    SpinnerColumn(),
                    TextColumn("[progress.description]{task.description}"),
                    console=self.console
                ) as progress:
                    task = progress.add_task("Загрузка пользователей...", total=None)
                    users_data = api_client.get_all_users()
                    progress.update(task, completed=True)
                
                users = [User.from_api_response(u) for u in users_data]
                self.console.print(f"[green]✓[/green] Получено {len(users)} пользователей")
                
                # Save to CSV
                FileHandler.save_users_to_csv(users, filename)
                self.console.print(f"[green]✓ Пользователи экспортированы в {filename}[/green]")
        
        except APIError as e:
            self.console.print(f"[red]✗ Ошибка API: {e.message}[/red]")
            logger.error(f"API error in export users: {e}")
        
        except Exception as e:
            self.console.print(f"[red]✗ Ошибка: {e}[/red]")
            logger.error(f"Unexpected error in export users: {e}")
    
    def run_audit_from_csv(self) -> None:
        """Run audit from CSV file with full user data."""
        if not self.check_configuration():
            return
        
        self.console.print("\n[bold cyan]Запуск аудита из CSV (полные данные пользователей)[/bold cyan]\n")
        
        filename = Prompt.ask("Введите имя CSV файла")
        
        if not Path(filename).exists():
            self.console.print(f"[red]✗ Файл не найден: {filename}[/red]")
            return
        
        try:
            # Load users from CSV
            users_data = FileHandler.load_users_from_csv(filename)
            self.console.print(f"[green]✓[/green] Загружено {len(users_data)} пользователей из CSV")
            
            # Filter valid users
            valid_users_data = []
            for user_dict in users_data:
                user_id = user_dict.get('ID', '')
                if len(user_id) >= 16 and user_id.startswith('113'):
                    valid_users_data.append(user_dict)
            
            self.console.print(f"[green]✓[/green] Отфильтровано {len(valid_users_data)} валидных пользователей")
            
            if not valid_users_data:
                self.console.print("[yellow]Не найдено валидных пользователей в CSV.[/yellow]")
                return
            
            # Convert to User objects (simplified)
            users = []
            for u in valid_users_data:
                user = User(
                    id=u.get('ID', ''),
                    email=u.get('Email', ''),
                    nickname=u.get('Login', ''),
                    first_name=u.get('Fname', ''),
                    last_name=u.get('Lname', ''),
                    middle_name=u.get('Mname', ''),
                    display_name=u.get('DisplayName', ''),
                    position=u.get('Position', ''),
                    language=u.get('Language', ''),
                    timezone=u.get('Timezone', ''),
                    is_admin=u.get('Admin', '') == 'True',
                    is_enabled=u.get('Enabled', '') == 'True',
                    is_robot=False,
                    is_dismissed=False
                )
                users.append(user)
            
            with Y360APIClient(self.config.token, self.config.org_id) as api_client:
                self._process_audit(api_client, users)
        
        except FileNotFoundError:
            self.console.print(f"[red]✗ Файл не найден: {filename}[/red]")
        
        except Exception as e:
            self.console.print(f"[red]✗ Ошибка: {e}[/red]")
            logger.error(f"Unexpected error in audit from CSV: {e}")
    
    def run_audit_from_emails(self) -> None:
        """Run audit from CSV file with email addresses only."""
        if not self.check_configuration():
            return
        
        self.console.print("\n[bold cyan]Запуск аудита из CSV (только email адреса)[/bold cyan]\n")
        
        filename = Prompt.ask("Введите имя CSV файла")
        
        if not Path(filename).exists():
            self.console.print(f"[red]✗ Файл не найден: {filename}[/red]")
            return
        
        try:
            # Load emails from CSV
            emails = FileHandler.load_emails_from_csv(filename)
            self.console.print(f"[green]✓[/green] Загружено {len(emails)} email адресов из CSV")
            
            with Y360APIClient(self.config.token, self.config.org_id) as api_client:
                # Fetch all users to build lookup
                self.console.print("[cyan]→[/cyan] Получение всех пользователей для поиска по email...")
                
                with Progress(
                    SpinnerColumn(),
                    TextColumn("[progress.description]{task.description}"),
                    console=self.console
                ) as progress:
                    task = progress.add_task("Загрузка пользователей...", total=None)
                    users_data = api_client.get_all_users()
                    progress.update(task, completed=True)
                
                all_users = [User.from_api_response(u) for u in users_data]
                email_to_user = {u.email: u for u in all_users}
                
                # Match emails to users
                users_to_process = []
                not_found = []
                
                for email in emails:
                    user = email_to_user.get(email)
                    if user:
                        # Check if valid user
                        if len(user.id) >= 16 and user.id.startswith('113') and not user.is_robot:
                            users_to_process.append(user)
                        else:
                            self.console.print(f"[yellow]⚠ Пропуск {email}: некорректный ID пользователя[/yellow]")
                    else:
                        not_found.append(email)
                
                if not_found:
                    self.console.print(f"[yellow]⚠ {len(not_found)} email адресов не найдено в организации[/yellow]")
                
                if not users_to_process:
                    self.console.print("[yellow]Не найдено валидных пользователей для обработки.[/yellow]")
                    return
                
                self.console.print(f"[green]✓[/green] Найдено {len(users_to_process)} валидных пользователей")
                
                # Process audit
                self._process_audit(api_client, users_to_process)
        
        except ValueError as e:
            self.console.print(f"[red]✗ {e}[/red]")
        
        except FileNotFoundError:
            self.console.print(f"[red]✗ Файл не найден: {filename}[/red]")
        
        except Exception as e:
            self.console.print(f"[red]✗ Ошибка: {e}[/red]")
            logger.error(f"Unexpected error in audit from emails: {e}")
    
    def _process_audit(self, api_client: Y360APIClient, users: list) -> None:
        """
        Process audit for given users.
        
        Args:
            api_client: API client instance
            users: List of User objects
        """
        # Ask for output format before starting audit
        self.console.print()
        output_format = Prompt.ask(
            "Формат сохранения результатов",
            choices=["csv", "xlsx", "both"],
            default="xlsx"
        )
        
        self.console.print("\n[cyan]→[/cyan] Обработка аудита...\n")
        
        # Create audit processor
        processor = AuditProcessor(api_client)
        
        # Load all users for lookup
        self.console.print("[cyan]→[/cyan] Построение таблицы поиска пользователей...")
        with Progress(
            SpinnerColumn(),
            TextColumn("[progress.description]{task.description}"),
            console=self.console
        ) as progress:
            task = progress.add_task("Загрузка всех пользователей...", total=None)
            all_users_data = api_client.get_all_users()
            all_users = [User.from_api_response(u) for u in all_users_data]
            processor.load_users_lookup(all_users)
            progress.update(task, completed=True)
        
        # Process each user
        all_accesses = []
        processed = 0
        total_users = len(users)
        
        # Use Live display for updating progress
        from rich.live import Live
        from rich.text import Text
        
        with Live(console=self.console, refresh_per_second=4) as live:
            for user in users:
                # Update progress display
                progress_text = Text()
                progress_text.append("Обработка: ", style="cyan")
                progress_text.append(user.email, style="bold cyan")
                progress_text.append(f" (Обработано {processed}/{total_users})", style="cyan")
                live.update(progress_text)
                
                accesses = processor.process_user_resources(user)
                all_accesses.extend(accesses)
                processed += 1
        
        self.console.print(f"\n[green]✓[/green] Обработано {processed} пользователей")
        self.console.print(f"[green]✓[/green] Найдено {len(all_accesses)} записей доступа")
        
        # Show table of failed resources if any
        if processor.failed_resources:
            self.console.print(f"\n[yellow]⚠[/yellow] Ресурсов с ошибками доступа: {len(processor.failed_resources)}")
            
            failed_table = Table(title="Файлы с ошибками доступа (404)", border_style="yellow")
            failed_table.add_column("Email владельца", style="cyan", no_wrap=False)
            failed_table.add_column("Путь к ресурсу", style="yellow", no_wrap=False)
            
            for failed in processor.failed_resources:
                failed_table.add_row(failed['email'], failed['path'])
            
            self.console.print(failed_table)
        
        if not all_accesses:
            self.console.print("[yellow]Общие ресурсы не найдены.[/yellow]")
            return
        
        # Output format was already selected before audit
        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
        
        try:
            if output_format in ("csv", "both"):
                csv_filename = f"audit_report_{timestamp}.csv"
                FileHandler.save_audit_to_csv(all_accesses, csv_filename)
                self.console.print(f"[green]✓ Аудит сохранен в {csv_filename}[/green]")
            
            if output_format in ("xlsx", "both"):
                xlsx_filename = f"audit_report_{timestamp}.xlsx"
                FileHandler.save_audit_to_xlsx(all_accesses, xlsx_filename)
                self.console.print(f"[green]✓ Аудит сохранен в {xlsx_filename}[/green]")
        
        except Exception as e:
            self.console.print(f"[red]✗ Ошибка сохранения результатов: {e}[/red]")
            logger.error(f"Error saving audit results: {e}")

