# -*- coding: utf-8 -*-
"""
Event Bus для обмена событиями между компонентами.
"""
from typing import Callable, Dict, List
from src.models.data_models import GameEvent


class EventBus:
    """Центральный диспетчер событий."""
    
    def __init__(self):
        self._listeners: Dict[str, List[Callable]] = {}
    
    def subscribe(self, event_type: str, callback: Callable) -> None:
        """Подписаться на событие.
        
        Args:
            event_type: 'rdo:stimulus_shown', 'reaction:response_received', и т.д.
            callback: Функция, которая будет вызвана при событии.
        """
        if event_type not in self._listeners:
            self._listeners[event_type] = []
        self._listeners[event_type].append(callback)
    
    def unsubscribe(self, event_type: str, callback: Callable) -> None:
        """Отписаться от события."""
        if event_type in self._listeners:
            self._listeners[event_type] = [
                cb for cb in self._listeners[event_type] if cb != callback
            ]
    
    def emit(self, event: GameEvent) -> None:
        """Испустить событие."""
        key = f"{event.task_type}:{event.event_type}"
        if key in self._listeners:
            for callback in self._listeners[key]:
                try:
                    callback(event)
                except Exception as e:
                    print(f"Error in event listener for {key}: {e}")
    
    def clear(self):
        """Очистить всех слушателей."""
        self._listeners.clear()
