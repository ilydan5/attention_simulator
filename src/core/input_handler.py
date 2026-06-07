# -*- coding: utf-8 -*-
"""
Менеджер обработки ввода с клавиатуры.
"""
from typing import Callable, Dict, Optional


class InputHandler:
    """Обработчик ввода с клавиатуры.
    
    Отвечает за маппинг клавиш и приоритеты между двумя тестами.
    """
    
    def __init__(self):
        self._callbacks: Dict[str, Callable] = {}
    
    def register_key_callback(self, key: str, task_type: str, callback: Callable) -> None:
        """Регистрирует callback для клавиши.
        
        Args:
            key: Клавиша (например, 'x', 'z', 'c').
            task_type: 'rdo' или 'reaction'.
            callback: Функция, которая будет вызвана при нажатии.
        """
        full_key = f"{key}:{task_type}"
        print(f"DEBUG InputHandler: Регистрация клавиши '{key}' для task_type='{task_type}' → full_key='{full_key}'")
        self._callbacks[full_key] = callback
    
    def handle_key_press(self, key: str) -> bool:
        """Обрабатывает нажатие клавиши.
        
        Args:
            key: Нажатая клавиша.
        
        Returns:
            True если было обработано.
        """
        print(f"DEBUG InputHandler: handle_key_press('{key}'), зарегистрированные клавиши: {list(self._callbacks.keys())}")
        
        # Сначала пытаемся обработать как reaction (приоритет выше)
        full_key_reaction = f"{key}:reaction"
        if full_key_reaction in self._callbacks:
            print(f"DEBUG InputHandler: Найдена reaction клавиша '{full_key_reaction}', вызываем callback")
            self._callbacks[full_key_reaction](key)
            return True
        
        # Затем как RDO
        full_key_rdo = f"{key}:rdo"
        if full_key_rdo in self._callbacks:
            print(f"DEBUG InputHandler: Найдена RDO клавиша '{full_key_rdo}', вызываем callback")
            self._callbacks[full_key_rdo](key)
            return True
        
        print(f"DEBUG InputHandler: Клавиша '{key}' не найдена ни в одном маппинге")
        return False
    
    def clear(self):
        """Очищает все callbacks."""
        self._callbacks.clear()
