# -*- coding: utf-8 -*-
"""
Конфигурация параметров тестов по уровню сложности.
"""

# Параметры РДО (Rotating Arrow Task - стрелка вращается по кругу)
RDO_PARAMS = {
    'easy': {
        'rotation_speed_deg_per_sec': 60,    # 1 оборот за 6 сек
        'target_zone_degrees': 60,           # Целевая зона 60 градусов (1/6 круга)
        'min_start_distance_from_zone_degrees': 30,  # Стрелка не стартует ближе, чем на N° к зоне
        'total_rounds': 20,                   # Количество попыток
        'interval_between_rounds_ms': 2000,  # Пауза между раундами
        'description': 'Easy: 60°/сек, большая зона'
    },
    'medium': {
        'rotation_speed_deg_per_sec': 70,    # 1 оборот за ~5.14 сек
        'target_zone_degrees': 45,           # Целевая зона 45 градусов
        'min_start_distance_from_zone_degrees': 30,
        'total_rounds': 30,
        'interval_between_rounds_ms': 1500,
        'description': 'Medium: 70°/сек, средняя зона'
    },
    'hard': {
        'rotation_speed_deg_per_sec': 80,    # 1 оборот за 4.5 сек
        'target_zone_degrees': 30,           # Целевая зона 30 градусов
        'min_start_distance_from_zone_degrees': 30,
        'total_rounds': 40,
        'interval_between_rounds_ms': 1000,
        'description': 'Hard: 80°/сек, маленькая зона'
    }
}

# Параметры Реакции на сигналы
REACTION_PARAMS = {
    'easy': {
        'signal_types': ['Red', 'Blue'],
        'key_mapping': {'Red': 'x', 'Blue': 'z'},
        'stimulus_duration_ms': 600,
        'inter_stimulus_interval_ms': 1500,
        'reaction_window_ms': 1500,
        'total_stimuli': 50,
        'error_distractor_rate': 0.0,
        'description': 'Easy: 2 цвета, большое окно ответа'
    },
    'medium': {
        'signal_types': ['Red', 'Blue', 'Green'],
        'key_mapping': {'Red': 'x', 'Blue': 'z', 'Green': 'c'},
        'stimulus_duration_ms': 500,
        'inter_stimulus_interval_ms': 1500,
        'reaction_window_ms': 1200,
        'total_stimuli': 80,
        'error_distractor_rate': 0.2,
        'description': 'Medium: 3 цвета, среднее окно ответа'
    },
    'hard': {
        'signal_types': ['Red', 'Blue', 'Green', 'Yellow'],
        'key_mapping': {'Red': 'x', 'Blue': 'z', 'Green': 'c', 'Yellow': 'v'},
        'stimulus_duration_ms': 400,
        'inter_stimulus_interval_ms': 1500,
        'reaction_window_ms': 1000,
        'total_stimuli': 100,
        'error_distractor_rate': 0.3,
        'description': 'Hard: 4 цвета, малое окно ответа'
    }
}

# Цвета для UI
COLOR_MAP = {
    'Red': '#FF6B6B',
    'Blue': '#4ECDC4',
    'Green': '#95E1D3',
    'Yellow': '#FFE66D'
}

# Макс времени на сессию (для случайного завершения)
SESSION_TIMEOUT_MS = 5 * 60 * 1000  # 5 минут
