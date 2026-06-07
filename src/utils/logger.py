# -*- coding: utf-8 -*-
"""
Логирование событий с точными таймстемпами.
"""
import json
from datetime import datetime
from typing import List
from src.models.data_models import GameEvent, SessionSummary


class EventLogger:
    """Логирует все события сессии."""
    
    def __init__(self):
        self.events: List[GameEvent] = []
        self.session_start_time: datetime = None
    
    def start_session(self):
        """Начинает логирование сессии."""
        self.session_start_time = datetime.now()
        self.events = []
    
    def log_event(self, event: GameEvent) -> None:
        """Логирует событие."""
        self.events.append(event)
    
    def get_events(self) -> List[GameEvent]:
        """Возвращает все логированные события."""
        return self.events.copy()
    
    def export_to_json(self, filepath: str) -> None:
        """Экспортирует события в JSON."""
        data = [
            {
                'task_type': e.task_type,
                'event_type': e.event_type,
                'timestamp_ms': e.timestamp_ms,
                'stimulus_value': e.stimulus_value,
                'actual_response': e.actual_response,
                'is_correct': e.is_correct,
                'latency_ms': e.latency_ms,
            }
            for e in self.events
        ]
        with open(filepath, 'w', encoding='utf-8') as f:
            json.dump(data, f, indent=2)
    
    def clear(self):
        """Очищает логи."""
        self.events = []
        self.session_start_time = None
