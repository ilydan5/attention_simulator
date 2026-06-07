# -*- coding: utf-8 -*-
"""
Логика задачи реакции на сигналы.
"""
import random
from typing import List, Optional, Dict


class ReactionTask:
    """Логика задачи реакции на сигналы (signal-response)."""
    
    def __init__(self, params: dict):
        """
        Args:
            params: Словарь параметров (из config.REACTION_PARAMS[difficulty])
        """
        self.params = params
        self.signal_types = params['signal_types']
        self.key_mapping = params['key_mapping']  # signal -> key
        self.total_stimuli = params['total_stimuli']
        self.reaction_window_ms = params['reaction_window_ms']
        self.error_distractor_rate = params['error_distractor_rate']
        
        self.sequence: List[str] = []
        self.current_index = 0
    
    def generate_sequence(self) -> List[str]:
        """Генерирует последовательность сигналов (цветов).
        
        Returns:
            Список сигналов.
        """
        sequence = []
        for i in range(self.total_stimuli):
            sequence.append(random.choice(self.signal_types))
        
        self.sequence = sequence
        self.current_index = 0
        return sequence
    
    def get_next_stimulus(self) -> Optional[str]:
        """Возвращает следующий сигнал."""
        if self.current_index < len(self.sequence):
            signal = self.sequence[self.current_index]
            self.current_index += 1
            return signal
        return None
    
    def is_correct_response(self, signal: str, key_pressed: str) -> bool:
        """Проверяет правильность ответа.
        
        Args:
            signal: Показанный сигнал.
            key_pressed: Нажатая клавиша.
        
        Returns:
            True если ответ правильный.
        """
        expected_key = self.key_mapping.get(signal)
        return key_pressed.lower() == expected_key.lower() if expected_key else False
    
    def get_expected_key(self, signal: str) -> Optional[str]:
        """Возвращает ожидаемую клавишу для сигнала."""
        return self.key_mapping.get(signal)
    
    def reset(self):
        """Сброс задачи."""
        self.current_index = 0
        self.sequence = []
