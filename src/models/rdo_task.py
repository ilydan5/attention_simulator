# -*- coding: utf-8 -*-
"""
Логика РДО (Rotating Arrow Task - вращающаяся стрелка).
"""
import random
import time
from typing import Optional


class RDOTask:
    """Логика задачи с вращающейся стрелкой."""
    
    def __init__(self, params: dict):
        """
        Args:
            params: Словарь параметров (из config.RDO_PARAMS[difficulty])
        """
        self.params = params
        self.rotation_speed = params['rotation_speed_deg_per_sec']  # градусов/сек
        self.target_zone_degrees = params['target_zone_degrees']
        self.min_start_distance_from_zone_degrees = float(params.get('min_start_distance_from_zone_degrees', 0) or 0)
        self.total_rounds = params['total_rounds']
        
        # Текущее состояние
        self.current_angle = 0.0  # Текущий угол стрелки (0-360)
        self.target_angle_start = 0.0  # Начало целевой зоны
        self.target_angle_end = 0.0    # Конец целевой зоны
        self.current_round = 0
        self.is_rotating = False
        self.rotation_start_time = None

        # Внутренние флаги текущего раунда
        self._seen_target_zone_this_round = False
        self._missed_this_round = False
    
    def start_new_round(self):
        """Начинает новый раунд вращения."""
        infinite_rounds = self.total_rounds is None or int(self.total_rounds) <= 0
        if (not infinite_rounds) and self.current_round >= int(self.total_rounds):
            return False
        
        # Генерируем случайную целевую зону.
        # random.uniform может включать верхнюю границу, из-за чего end == 360.
        # Нам удобнее держать end < 360.
        self.target_angle_start = random.random() * (360 - self.target_zone_degrees)
        self.target_angle_end = self.target_angle_start + self.target_zone_degrees
        
        # Начинаем вращение с угла, который не слишком близко к целевой зоне
        self.current_angle = self._pick_start_angle_away_from_zone(self.min_start_distance_from_zone_degrees)
        self.is_rotating = True
        self.rotation_start_time = time.time()
        self.current_round += 1

        self._seen_target_zone_this_round = self._is_in_target_zone(self.current_angle)
        self._missed_this_round = False
        
        total_str = '∞' if infinite_rounds else str(int(self.total_rounds))
        print(f"DEBUG RDOTask: Раунд {self.current_round}/{total_str}, целевая зона: {self.target_angle_start:.1f}° - {self.target_angle_end:.1f}°")
        return True

    def _pick_start_angle_away_from_zone(self, min_distance_deg: float) -> float:
        """Выбирает стартовый угол так, чтобы он был не ближе min_distance_deg к зоне.

        Зона в этом проекте не wrap'ается (start<=end<360), но при расширении на
        min_distance может появиться wrap.
        """
        min_distance_deg = max(0.0, float(min_distance_deg or 0.0))

        # Если дистанция слишком большая — уменьшаем до максимально возможной
        max_margin = max(0.0, (360.0 - float(self.target_zone_degrees)) / 2.0 - 1e-6)
        if min_distance_deg > max_margin:
            min_distance_deg = max_margin

        # Запрещённый интервал = [zone_start - margin, zone_end + margin]
        raw_start = float(self.target_angle_start) - min_distance_deg
        raw_end = float(self.target_angle_end) + min_distance_deg

        if raw_start >= 0.0 and raw_end < 360.0:
            f_start = raw_start
            f_end = raw_end
            allowed = [(0.0, f_start), (f_end, 360.0)]
        else:
            f_start = raw_start % 360.0
            f_end = raw_end % 360.0
            # forbidden wraps: [0,f_end] U [f_start,360)
            allowed = [(f_end, f_start)]

        # Считаем суммарную длину доступных дуг
        lengths = [max(0.0, b - a) for a, b in allowed]
        total_len = sum(lengths)

        if total_len <= 1e-9:
            # Фоллбек: просто не в зоне
            for _ in range(100):
                angle = random.random() * 360.0
                if not self._is_in_target_zone(angle):
                    return angle
            return (float(self.target_angle_end) + min_distance_deg) % 360.0

        # Выбираем равномерно по длине дуги
        r = random.random() * total_len
        for (a, b), ln in zip(allowed, lengths):
            if ln <= 1e-12:
                continue
            if r <= ln:
                return a + r
            r -= ln

        # На всякий случай
        a, b = allowed[-1]
        return a if b <= a else (a + 0.5 * (b - a))

    def _is_in_target_zone(self, angle: float) -> bool:
        return self.target_angle_start <= angle <= self.target_angle_end

    @staticmethod
    def _sweep_crosses_angle(old_angle: float, new_angle: float, target_angle: float) -> bool:
        """Проверяет, пересекает ли движение old->new (по увеличению угла modulo 360) заданный угол."""
        old_angle = float(old_angle) % 360.0
        new_angle = float(new_angle) % 360.0
        target_angle = float(target_angle) % 360.0

        if new_angle == old_angle:
            return False

        if new_angle > old_angle:
            return old_angle <= target_angle <= new_angle
        # wrap
        return target_angle >= old_angle or target_angle <= new_angle

    @staticmethod
    def _sweep_intersects_interval(old_angle: float, new_angle: float, start: float, end: float) -> bool:
        """Есть ли пересечение пути old->new (по увеличению угла modulo 360) с [start,end].

        Предполагаем start <= end и end < 360.
        """
        old_angle = float(old_angle) % 360.0
        new_angle = float(new_angle) % 360.0
        start = float(start)
        end = float(end)

        if start <= old_angle <= end:
            return True
        if start <= new_angle <= end:
            return True

        if new_angle == old_angle:
            return False

        if new_angle > old_angle:
            # простой отрезок
            return not (new_angle < start or old_angle > end)

        # wrap: [old,360) U [0,new]
        return not (old_angle > end and new_angle < start)

    def passed_target_zone_without_stop(self, old_angle: float, new_angle: float) -> bool:
        """True, если в этом раунде стрелка прошла зелёную зону и не была остановлена.

        Логика:
        - сначала фиксируем, что стрелка была в зоне (или прошла через неё)
        - затем как только пересечён конец зоны (target_angle_end) — считаем miss
        """
        if not self.is_rotating:
            return False
        if self._missed_this_round:
            return False

        if self._sweep_intersects_interval(old_angle, new_angle, self.target_angle_start, self.target_angle_end):
            self._seen_target_zone_this_round = True

        if self._seen_target_zone_this_round and self._sweep_crosses_angle(old_angle, new_angle, self.target_angle_end):
            self._missed_this_round = True
            return True

        return False
    
    def update_rotation(self) -> float:
        """Обновляет угол стрелки.
        
        Returns:
            Текущий угол стрелки (0-360).
        """
        if not self.is_rotating or self.rotation_start_time is None:
            return self.current_angle
        
        elapsed = time.time() - self.rotation_start_time
        angle_delta = self.rotation_speed * elapsed
        self.current_angle = (self.current_angle + angle_delta) % 360
        self.rotation_start_time = time.time()
        
        return self.current_angle
    
    def stop_arrow(self) -> bool:
        """Останавливает стрелку и проверяет попадание в зону.
        
        Returns:
            True если стрелка в целевой зоне.
        """
        if not self.is_rotating:
            return False
        
        self.is_rotating = False

        # если остановили вручную — раунд не считается "miss" автоматически
        self._missed_this_round = False
        
        # Проверяем попадание в целевую зону
        in_zone = self.target_angle_start <= self.current_angle <= self.target_angle_end
        
        print(f"DEBUG RDOTask: Стрелка остановлена на {self.current_angle:.1f}°, целевая зона {self.target_angle_start:.1f}°-{self.target_angle_end:.1f}°, попадание={in_zone}")
        
        return in_zone
    
    def get_current_state(self) -> dict:
        """Возвращает текущее состояние для отображения."""
        infinite_rounds = self.total_rounds is None or int(self.total_rounds) <= 0
        return {
            'current_angle': self.current_angle,
            'target_angle_start': self.target_angle_start,
            'target_angle_end': self.target_angle_end,
            'is_rotating': self.is_rotating,
            'current_round': self.current_round,
            'total_rounds': None if infinite_rounds else int(self.total_rounds)
        }
    
    def reset(self):
        """Сброс задачи."""
        self.current_round = 0
        self.current_angle = 0.0
        self.is_rotating = False
        self.rotation_start_time = None
