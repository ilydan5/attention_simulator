# -*- coding: utf-8 -*-
"""
Точка входа приложения Attention Simulator.
"""
import sys
from PyQt6.QtWidgets import QApplication

from src.database.db_manager import DatabaseManager
from src.ui.screens import MainWindow


def main():
    """Запускает приложение."""
    app = QApplication(sys.argv)
    
    # Инициализируем БД
    db_manager = DatabaseManager()
    
    # Создаем и показываем главное окно
    window = MainWindow(db_manager)
    window.show()
    
    try:
        sys.exit(app.exec())
    finally:
        db_manager.disconnect()


if __name__ == '__main__':
    main()
