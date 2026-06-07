# -*- coding: utf-8 -*-
"""
Модели данных (dataclasses).
"""
from dataclasses import dataclass, field
from typing import Optional
from datetime import datetime

@dataclass
class GameEvent:
    """Событие в игровой сессии."""
    task_type: str              # 'rdo' или 'reaction'
    event_type: str             # 'stimulus_shown', 'response_received'
    timestamp_ms: int           # Относительно начала сессии
    stimulus_value: Optional[str] = None
    expected_response: Optional[str] = None
    actual_response: Optional[str] = None
    is_correct: Optional[bool] = None
    latency_ms: Optional[int] = None


@dataclass
class SessionSummary:
    """Итог сессии."""
    session_id: Optional[int]
    user_id: int
    user_name: str
    difficulty_level: str
    start_time: datetime
    end_time: Optional[datetime] = None
    duration_ms: int = 0
    
    # РДО метрики
    rdo_accuracy: float = 0.0
    rdo_avg_response_time_ms: float = 0.0
    rdo_total_attempts: int = 0
    rdo_correct_attempts: int = 0
    
    # Реакция метрики
    reaction_accuracy: float = 0.0
    reaction_avg_response_time_ms: float = 0.0
    reaction_total_attempts: int = 0
    reaction_correct_attempts: int = 0
    
    # Комбинированный скор
    combined_score: float = 0.0
    
    # Все события
    events: list[GameEvent] = field(default_factory=list)


@dataclass
class Stimulus:
    """Стимул для показа."""
    task_type: str              # 'rdo' или 'reaction'
    value: str                  # Какой стимул (символ или цвет)
    show_at_ms: int            # Когда показать (ms от начала)
    duration_ms: int           # Как долго показывать
    expected_response: Optional[str] = None  # Какой ответ ожидается (для РДО)
