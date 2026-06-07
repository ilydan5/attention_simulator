# -*- coding: utf-8 -*-
"""
Расчет статистики по сессии.
"""
import csv
import math
import os
import re
from typing import List, Tuple, Optional
from src.models.data_models import GameEvent, SessionSummary


class StatisticsCalculator:
    """Вычисляет метрики точности и времени реакции."""

    @staticmethod
    def _safe_filename_component(text: str) -> str:
        text = (text or '').strip()
        if not text:
            return 'unknown'
        text = re.sub(r'[^0-9A-Za-zА-Яа-я_\-]+', '_', text)
        text = re.sub(r'_+', '_', text).strip('_')
        return text[:80] if text else 'unknown'

    @staticmethod
    def calculate_metrics_by_time_windows(
        events: List[GameEvent],
        duration_ms: int,
        window_ms: int = 10_000,
    ) -> List[dict]:
        """Статистика по окнам времени (например, каждые 10 секунд).

        Возвращает список словарей, по одному на окно: [start_ms, end_ms).
        """
        duration_ms = max(0, int(duration_ms or 0))
        window_ms = max(1, int(window_ms or 10_000))

        if duration_ms == 0:
            return []

        windows_count = int(math.ceil(duration_ms / window_ms))
        results: List[dict] = []

        for idx in range(windows_count):
            start_ms = idx * window_ms
            end_ms = min(duration_ms, (idx + 1) * window_ms)

            # Окна считаем как [start, end), но последний интервал делаем включающим end,
            # чтобы события с timestamp_ms == duration_ms не выпадали из статистики.
            is_last_window = (idx == windows_count - 1)
            if is_last_window:
                window_events = [e for e in events if start_ms <= int(e.timestamp_ms) <= end_ms]
            else:
                window_events = [e for e in events if start_ms <= int(e.timestamp_ms) < end_ms]

            # Попытки и miss по тестам
            response_events = [
                e for e in window_events
                if e.event_type == 'response_received' and e.task_type in ('rdo', 'reaction')
            ]
            rdo_responses = [e for e in response_events if e.task_type == 'rdo']
            reaction_responses = [e for e in response_events if e.task_type == 'reaction']

            rdo_attempts = len(rdo_responses)
            reaction_attempts = len(reaction_responses)

            rdo_misses = sum(1 for e in rdo_responses if e.actual_response is None or e.actual_response == '')
            reaction_misses = sum(1 for e in reaction_responses if e.actual_response is None or e.actual_response == '')

            # Для корректной агрегации метрик по окнам в метрики сессии
            # нужны суммы latency и количество валидных latency.
            rdo_latency_sum_ms = sum(
                int(e.latency_ms)
                for e in rdo_responses
                if e.latency_ms is not None and int(e.latency_ms) > 0
            )
            rdo_latency_count = sum(
                1
                for e in rdo_responses
                if e.latency_ms is not None and int(e.latency_ms) > 0
            )
            reaction_latency_sum_ms = sum(
                int(e.latency_ms)
                for e in reaction_responses
                if e.latency_ms is not None and int(e.latency_ms) > 0
            )
            reaction_latency_count = sum(
                1
                for e in reaction_responses
                if e.latency_ms is not None and int(e.latency_ms) > 0
            )

            rdo_acc, rdo_time, rdo_total, rdo_correct = StatisticsCalculator.calculate_task_metrics(window_events, 'rdo')
            reaction_acc, reaction_time, reaction_total, reaction_correct = StatisticsCalculator.calculate_task_metrics(window_events, 'reaction')

            results.append({
                'window_index': idx + 1,
                'start_ms': start_ms,
                'end_ms': end_ms,
                'rdo_accuracy': rdo_acc,
                'rdo_avg_response_time_ms': rdo_time,
                'rdo_total_attempts': rdo_total,
                'rdo_correct_attempts': rdo_correct,
                'reaction_accuracy': reaction_acc,
                'reaction_avg_response_time_ms': reaction_time,
                'reaction_total_attempts': reaction_total,
                'reaction_correct_attempts': reaction_correct,
                'rdo_attempts': rdo_attempts,
                'rdo_misses': rdo_misses,
                'reaction_attempts': reaction_attempts,
                'reaction_misses': reaction_misses,
                'rdo_latency_sum_ms': rdo_latency_sum_ms,
                'rdo_latency_count': rdo_latency_count,
                'reaction_latency_sum_ms': reaction_latency_sum_ms,
                'reaction_latency_count': reaction_latency_count,
            })

        return results

    @staticmethod
    def export_time_windows_to_csv(
        session_summary: SessionSummary,
        window_sec: int = 10,
        filepath: Optional[str] = None,
    ) -> str:
        """Экспортирует метрики каждые N секунд в CSV.

        Returns:
            Путь к сохраненному CSV.
        """
        window_ms = int(window_sec) * 1000
        rows = StatisticsCalculator.calculate_metrics_by_time_windows(
            events=session_summary.events or [],
            duration_ms=int(session_summary.duration_ms or 0),
            window_ms=window_ms,
        )

        # Папка data рядом с проектом
        data_dir = os.path.join(os.path.dirname(__file__), '..', '..', 'data')
        data_dir = os.path.abspath(data_dir)
        os.makedirs(data_dir, exist_ok=True)

        if filepath is None:
            safe_name = StatisticsCalculator._safe_filename_component(session_summary.user_name)
            sid = session_summary.session_id if session_summary.session_id is not None else 'noid'
            filename = f"session_{sid}_{safe_name}_{session_summary.difficulty_level}_timeseries_{int(window_sec)}s.csv"
            filepath = os.path.join(data_dir, filename)

        # Для Excel на Windows удобнее UTF-8 с BOM
        with open(filepath, 'w', newline='', encoding='utf-8-sig') as f:
            writer = csv.writer(f, delimiter=';')
            writer.writerow([
                'session_id', 'user_name', 'difficulty',
                'window_index',
                'start_s', 'end_s',
                'rdo_accuracy', 'rdo_avg_response_time_ms',
                'reaction_accuracy', 'reaction_avg_response_time_ms',
                'rdo_attempts', 'rdo_misses',
                'reaction_attempts', 'reaction_misses',
                'rdo_total_attempts', 'rdo_correct_attempts',
                'reaction_total_attempts', 'reaction_correct_attempts',
                'rdo_latency_sum_ms', 'rdo_latency_count',
                'reaction_latency_sum_ms', 'reaction_latency_count',
            ])

            for r in rows:
                writer.writerow([
                    session_summary.session_id,
                    session_summary.user_name,
                    session_summary.difficulty_level,
                    r['window_index'],
                    f"{r['start_ms'] / 1000:.1f}",
                    f"{r['end_ms'] / 1000:.1f}",
                    f"{r['rdo_accuracy']:.6f}",
                    f"{r['rdo_avg_response_time_ms']:.1f}",
                    f"{r['reaction_accuracy']:.6f}",
                    f"{r['reaction_avg_response_time_ms']:.1f}",
                    r.get('rdo_attempts', 0),
                    r.get('rdo_misses', 0),
                    r.get('reaction_attempts', 0),
                    r.get('reaction_misses', 0),
                    r.get('rdo_total_attempts', 0),
                    r.get('rdo_correct_attempts', 0),
                    r.get('reaction_total_attempts', 0),
                    r.get('reaction_correct_attempts', 0),
                    r.get('rdo_latency_sum_ms', 0),
                    r.get('rdo_latency_count', 0),
                    r.get('reaction_latency_sum_ms', 0),
                    r.get('reaction_latency_count', 0),
                ])

        return filepath
    
    @staticmethod
    def calculate_task_metrics(events: List[GameEvent], task_type: str) -> Tuple[float, float, int, int]:
        """Вычисляет метрики для одного теста.
        
        Args:
            events: Список событий.
            task_type: 'rdo' или 'reaction'.
        
        Returns:
            (accuracy, avg_response_time_ms, total_attempts, correct_attempts)
        """
        task_events = [e for e in events if e.task_type == task_type and e.event_type == 'response_received']
        
        if not task_events:
            return 0.0, 0.0, 0, 0
        
        correct = sum(1 for e in task_events if e.is_correct)
        total = len(task_events)
        
        accuracy = correct / total if total > 0 else 0.0

        # Среднее время ответа:
        # Для реакции и РДО считаем по всем попыткам (включая ошибки/промахи),
        # чтобы метрика отражала общую производительность.
        latencies = [
            e.latency_ms
            for e in task_events
            if e.latency_ms is not None and e.latency_ms > 0
        ]
        avg_response_time = sum(latencies) / len(latencies) if latencies else 0.0
        
        return accuracy, avg_response_time, total, correct
    
    @staticmethod
    def calculate_combined_score(rdo_accuracy: float, reaction_accuracy: float,
                                  rdo_response_time: float, reaction_response_time: float) -> float:
        """Вычисляет комбинированный скор.
        
        Формула: 50% accuracy + 50% speed
        Speed Factor = max(0, 1 - avg_response_time / 1000)
        """
        # Accuracy component (50% веса)
        accuracy_score = (rdo_accuracy + reaction_accuracy) / 2
        
        # Speed component (50% веса)
        rdo_speed = max(0, 1 - (rdo_response_time / 1000))
        reaction_speed = max(0, 1 - (reaction_response_time / 1000))
        speed_score = (rdo_speed + reaction_speed) / 2
        
        # Combined
        combined = 0.5 * accuracy_score + 0.5 * speed_score
        return min(1.0, max(0.0, combined))  # Clamp to [0, 1]
    
    @staticmethod
    def generate_summary(session_summary: SessionSummary) -> str:
        """Генерирует текстовое резюме."""
        rdo_acc = int(session_summary.rdo_accuracy * 100)
        reaction_acc = int(session_summary.reaction_accuracy * 100)
        
        summary = f"""
=== РЕЗУЛЬТАТЫ СЕССИИ ===
Участник: {session_summary.user_name}
Уровень: {session_summary.difficulty_level.upper()}
Длительность: {session_summary.duration_ms / 1000:.1f} сек

РДО (2-back):
  Точность: {rdo_acc}% ({session_summary.rdo_correct_attempts}/{session_summary.rdo_total_attempts})
    Среднее время ответа (включая промахи): {session_summary.rdo_avg_response_time_ms:.0f} мс

Реакция на сигналы:
  Точность: {reaction_acc}% ({session_summary.reaction_correct_attempts}/{session_summary.reaction_total_attempts})
    Среднее время ответа (включая пропуски): {session_summary.reaction_avg_response_time_ms:.0f} мс

"""
        return summary
