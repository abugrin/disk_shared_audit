"""Main application entry point."""
import sys
from rich.console import Console

from .config import ConfigManager
from .logger import LoggerConfig
from .menu import Menu


def main():
    """Main application function."""
    # Setup logging
    LoggerConfig.setup_logging()
    
    # Create console for rich output
    console = Console()
    
    # Load configuration
    config = ConfigManager()
    
    # Create and run menu
    menu = Menu(config, console)
    
    try:
        menu.show_banner()
        
        while True:
            choice = menu.show_main_menu()
            
            if choice == "1":
                menu.run_full_audit()
            
            elif choice == "2":
                menu.export_users()
            
            elif choice == "3":
                menu.run_audit_from_csv()
            
            elif choice == "4":
                menu.run_audit_from_emails()
            
            elif choice == "5":
                menu.show_settings_menu()
            
            elif choice == "6":
                console.print("\n[cyan]До свидания![/cyan]\n")
                break
    
    except KeyboardInterrupt:
        console.print("\n\n[yellow]Прервано пользователем[/yellow]")
        sys.exit(0)
    
    except Exception as e:
        console.print(f"\n[red]Критическая ошибка: {e}[/red]")
        sys.exit(1)


if __name__ == "__main__":
    main()

