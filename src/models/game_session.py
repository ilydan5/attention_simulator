# -*- coding: utf-8 -*-
"""
Главный контроллер игровой сессии.
"""
import time
from datetime import datetime
from typing import Optional, List
from PyQt6.QtCore import QTimer, QElapsedTimer, QThread, pyqtSignal
import random

from src.models.data_models import GameEvent, SessionSummary
from src.models.rdo_task import RDOTask
from src.models.reaction_task import ReactionTask
from src.core.event_bus import EventBus
from src.core.input_handler import InputHandler
from src.utils.config import RDO_PARAMS, REACTION_PARAMS
from src.utils.config import SESSION_TIMEOUT_MS
from src.utils.logger import EventLogger
from src.utils.statistics import StatisticsCalculator


class GameSession:
    """Менеджер игровой сессии."""
    
    def __init__(self, user_id: int, user_name: str, difficulty: str, session_duration_ms: Optional[int] = None):
        self.user_id = user_id
        self.user_name = user_name
        self.difficulty = difficulty  # 'easy', 'medium', 'hard'

        # Длительность сессии (мс). Если не задана — используем дефолт из конфига.
        self.session_duration_ms = int(session_duration_ms) if session_duration_ms is not None else int(SESSION_TIMEOUT_MS)
        
        # Задачи
        # РДО: 3 независимые стрелки (для управления клавишами ← ↑ →)
        self.rdo_tasks = [RDOTask(RDO_PARAMS[difficulty]) for _ in range(3)]
        # Backward-compat (если где-то ожидают одиночную rdo_task)
        self.rdo_task = self.rdo_tasks[0]
        self.reaction_task = ReactionTask(REACTION_PARAMS[difficulty])

        # При завершении по таймеру РДО не должен заканчиваться по лимиту раундов.
        # 0/None трактуем как "бесконечно".
        for task in self.rdo_tasks:
            task.total_rounds = 0
        
        # Синхронизация
        self.event_bus = EventBus()
        self.input_handler = InputHandler()
        self.logger = EventLogger()
        
        # Таймеры
        self.session_timer = QElapsedTimer()
        self.rdo_timer = None
        self.reaction_timer = None
        self.rdo_thread = None
        self.reaction_thread = None
        
        # Состояние
        self.is_running = False
        self.start_time: Optional[datetime] = None
        self.end_time: Optional[datetime] = None
        
        # Параметры стимулов
        self.rdo_params = RDO_PARAMS[difficulty]
        self.reaction_params = REACTION_PARAMS[difficulty]
        
        # Текущие стимулы
        self.current_rdo_stimulus: Optional[str] = None
        self.current_reaction_stimulus: Optional[str] = None
        self.current_rdo_show_time: Optional[int] = None
        self.current_reaction_show_time: Optional[int] = None

        # Таймстемпы начала текущих раундов РДО по каждой стрелке (для latency)
        self.current_rdo_round_start_time_ms: List[Optional[int]] = [None, None, None]
        
        # Счетчики
        self.rdo_stimuli_shown = 0
        self.reaction_stimuli_shown = 0

        # Токен текущего стимула реакции (защита от поздних singleShot таймеров)
        self._reaction_token = 0
    
    def start(self):
        """Начинает сессию."""
        self.is_running = True
        self.start_time = datetime.now()
        self.logger.start_session()
        self.session_timer.start()
        
        # Генерируем последовательность только для теста реакции
        self.reaction_task.generate_sequence()
        
        # Регистрируем обработчики ввода
        self._setup_input_handlers()
        
        # Подписываемся на события
        self._setup_event_listeners()
        
        # Запускаем таймеры стимулов
        self._start_stimulus_timers()
    
    def stop(self):
        """Останавливает сессию и возвращает итоги."""
        self.is_running = False
        self.end_time = datetime.now()

        current_time = self.session_timer.elapsed()

        # Останавливаем таймеры
        if self.rdo_timer:
            self.rdo_timer.stop()
        if self.reaction_timer:
            self.reaction_timer.stop()

        # РДО: если какие-то стрелки так и не были остановлены до конца сессии,
        # считаем это "miss" и логируем как некорректную попытку.
        self._log_rdo_misses_on_stop(current_time)

        # Вычисляем метрики
        summary = self._calculate_summary()

        return summary

    def _log_rdo_misses_on_stop(self, current_time_ms: int) -> None:
        """Логирует промахи РДО для незавершённых (вращающихся) стрелок."""
        if not self.rdo_tasks:
            return

        for arrow_index, task in enumerate(self.rdo_tasks):
            if not task.is_rotating:
                continue

            start_ms = self.current_rdo_round_start_time_ms[arrow_index]
            latency_ms: Optional[int] = None
            if start_ms is not None:
                latency_ms = max(0, int(current_time_ms) - int(start_ms))

            # "Miss" = отсутствие ответа до конца сессии, поэтому is_correct=False.
            event = GameEvent(
                task_type='rdo',
                event_type='response_received',
                timestamp_ms=int(current_time_ms),
                stimulus_value=f"{arrow_index}:miss",
                expected_response=f"zone_{int(task.target_angle_start)}-{int(task.target_angle_end)}",
                actual_response=None,
                is_correct=False,
                latency_ms=latency_ms,
            )
            self.event_bus.emit(event)
            self.logger.log_event(event)

            # Замораживаем состояние
            task.is_rotating = False
    
    def _setup_input_handlers(self):
        """Регистрирует обработчики ввода."""
        # РДО: клавиши-стрелки ← ↑ → останавливают соответствующую стрелку
        self.input_handler.register_key_callback('left', 'rdo',
            lambda key: self._handle_rdo_stop(0))
        self.input_handler.register_key_callback('up', 'rdo',
            lambda key: self._handle_rdo_stop(1))
        self.input_handler.register_key_callback('right', 'rdo',
            lambda key: self._handle_rdo_stop(2))
        
        # Реакция на сигналы: по маппингу из config
        for signal, key in self.reaction_params['key_mapping'].items():
            self.input_handler.register_key_callback(key, 'reaction',
                lambda k, sig=signal: self._handle_reaction_response(k))
    
    def _setup_event_listeners(self):
        """Подписывается на события."""
        self.event_bus.subscribe('rdo:stimulus_shown', self._on_rdo_stimulus_shown)
        self.event_bus.subscribe('reaction:stimulus_shown', self._on_reaction_stimulus_shown)
    
    def _start_stimulus_timers(self):
        """Запускает таймеры генерации стимулов."""
        # Таймер для обновления вращения стрелки (60 FPS)
        self.rdo_timer = QTimer()
        self.rdo_timer.timeout.connect(self._update_rdo_rotation)
        self.rdo_timer.start(16)  # ~60 FPS
        
        # Таймер реакции делаем одноразовым, чтобы можно было вставить
        # "пустой" интервал (когда ничего не горит) между стимулами.
        self.reaction_timer = QTimer()
        self.reaction_timer.setSingleShot(True)
        self.reaction_timer.timeout.connect(self._show_next_reaction_stimulus)
        
        # Начинаем первый раунд РДО (для каждой стрелки)
        for idx, task in enumerate(self.rdo_tasks):
            if task.start_new_round():
                self.current_rdo_round_start_time_ms[idx] = self.session_timer.elapsed()
        
        # Показываем первый стимул реакции
        self._show_next_reaction_stimulus()
    
    def _update_rdo_rotation(self):
        """Обновляет угол вращения стрелки."""
        if not self.is_running:
            return

        if not any(task.is_rotating for task in self.rdo_tasks):
            return

        now_ms = int(self.session_timer.elapsed())

        # Обновляем углы
        angles: list[int] = []
        for idx, task in enumerate(self.rdo_tasks):
            if task.is_rotating:
                old_angle = float(task.current_angle)
                new_angle = float(task.update_rotation())

                # Автоматический miss: стрелка прошла целевую зону и не была остановлена
                if task.passed_target_zone_without_stop(old_angle, new_angle):
                    self._handle_rdo_miss(idx, now_ms)

                angles.append(int(task.current_angle))
            else:
                angles.append(int(task.current_angle))
        
        # Излучаем событие обновления
        event = GameEvent(
            task_type='rdo',
            event_type='arrow_update',
            timestamp_ms=now_ms,
            stimulus_value=','.join(map(str, angles))
        )
        self.event_bus.emit(event)

    def _handle_rdo_miss(self, arrow_index: int, current_time_ms: int) -> None:
        """Фиксирует промах РДО: стрелка прошла зону без остановки."""
        if not self.is_running:
            return

        if arrow_index < 0 or arrow_index >= len(self.rdo_tasks):
            return

        task = self.rdo_tasks[arrow_index]
        if not task.is_rotating:
            return

        start_ms = self.current_rdo_round_start_time_ms[arrow_index]
        latency_ms: Optional[int] = None
        if start_ms is not None:
            latency_ms = max(0, int(current_time_ms) - int(start_ms))

        task.is_rotating = False

        event = GameEvent(
            task_type='rdo',
            event_type='response_received',
            timestamp_ms=int(current_time_ms),
            stimulus_value=f"{arrow_index}:miss",
            expected_response=f"zone_{int(task.target_angle_start)}-{int(task.target_angle_end)}",
            actual_response=None,
            is_correct=False,
            latency_ms=latency_ms,
        )
        self.event_bus.emit(event)
        self.logger.log_event(event)

        # Обновляем UI, даже если это была последняя вращающаяся стрелка
        angles = [int(t.current_angle) for t in self.rdo_tasks]
        self.event_bus.emit(
            GameEvent(
                task_type='rdo',
                event_type='arrow_update',
                timestamp_ms=int(current_time_ms),
                stimulus_value=','.join(map(str, angles)),
            )
        )

        pause = int(self.rdo_params['interval_between_rounds_ms'])
        QTimer.singleShot(pause, lambda idx=arrow_index: self._start_next_rdo_round(idx))
    
    def _show_next_rdo_stimulus(self):
        """Начинает новый раунд вращения стрелки (не используется)."""
        pass
    
    def _show_next_reaction_stimulus(self):
        """Показывает следующий сигнал для теста реакции."""
        if not self.is_running:
            return
        
        stimulus = self.reaction_task.get_next_stimulus()
        if stimulus is None:
            # Реакция дошла до конца последовательности — запускаем новую,
            # чтобы тест продолжался до завершения сессии.
            self.reaction_task.generate_sequence()
            stimulus = self.reaction_task.get_next_stimulus()
            if stimulus is None:
                return
        
        # Увеличиваем токен: все таймеры привязываем к конкретному стимулу
        self._reaction_token += 1
        token = self._reaction_token

        self.current_reaction_stimulus = stimulus
        self.current_reaction_show_time = self.session_timer.elapsed()
        self.reaction_stimuli_shown += 1
        
        # Излучаем событие
        event = GameEvent(
            task_type='reaction',
            event_type='stimulus_shown',
            timestamp_ms=self.current_reaction_show_time,
            stimulus_value=stimulus
        )
        self.event_bus.emit(event)
        self.logger.log_event(event)

        # Планируем "выключение" стимула и следующий стимул с гарантированным
        # интервалом, когда ничего не горит.
        duration_ms = int(self.reaction_params.get('stimulus_duration_ms', 500))
        inter_ms = int(self.reaction_params.get('inter_stimulus_interval_ms', 1000))
        window_ms = int(self.reaction_params.get('reaction_window_ms', duration_ms))
        min_blank_ms = 150

        # Следующий стимул не должен появляться раньше конца окна реакции,
        # иначе ответы/пропуски начнут пересекаться между стимулами.
        next_delay_ms = max(inter_ms, window_ms, duration_ms + min_blank_ms)
        if next_delay_ms <= window_ms:
            next_delay_ms = window_ms + 1

        QTimer.singleShot(duration_ms, lambda t=token: self._clear_reaction_stimulus(t))
        QTimer.singleShot(window_ms, lambda t=token: self._handle_reaction_timeout(t))

        if self.reaction_timer is not None:
            self.reaction_timer.stop()
            self.reaction_timer.start(next_delay_ms)

    def _clear_reaction_stimulus(self, token: int):
        """Гасит текущий стимул реакции (только визуально)."""
        if not self.is_running:
            return

        if token != self._reaction_token:
            return

        event = GameEvent(
            task_type='reaction',
            event_type='stimulus_cleared',
            timestamp_ms=self.session_timer.elapsed(),
            stimulus_value=None
        )
        self.event_bus.emit(event)

    def _handle_reaction_timeout(self, token: int):
        """Фиксирует пропуск стимула реакции по таймауту."""
        if not self.is_running:
            return

        if token != self._reaction_token:
            return

        # Если уже ответили (или стимул был сброшен другим образом) — ничего не делаем.
        if self.current_reaction_stimulus is None or self.current_reaction_show_time is None:
            return

        current_time = self.session_timer.elapsed()
        latency = max(0, current_time - self.current_reaction_show_time)

        # Если по какой-то причине окно реакции уже превышено — всё равно логируем пропуск.
        expected_key = self.reaction_task.get_expected_key(self.current_reaction_stimulus)
        event = GameEvent(
            task_type='reaction',
            event_type='response_received',
            timestamp_ms=current_time,
            stimulus_value=self.current_reaction_stimulus,
            expected_response=expected_key,
            actual_response=None,
            is_correct=False,
            latency_ms=latency,
        )
        self.event_bus.emit(event)
        self.logger.log_event(event)

        # Закрываем стимул — поздние ответы больше не принимаем.
        self.current_reaction_stimulus = None
    
    def _handle_rdo_stop(self, arrow_index: int) -> None:
        """Остановить одну из стрелок РДО по индексу."""
        if not self.is_running:
            return

        if arrow_index < 0 or arrow_index >= len(self.rdo_tasks):
            return

        task = self.rdo_tasks[arrow_index]
        if not task.is_rotating:
            return

        current_time = self.session_timer.elapsed()

        latency_ms: Optional[int] = None
        start_ms = self.current_rdo_round_start_time_ms[arrow_index]
        if start_ms is not None:
            latency_ms = max(0, current_time - start_ms)

        is_correct = task.stop_arrow()
        stopped_angle = task.current_angle

        # Принудительно обновляем UI, особенно когда остановлена последняя вращающаяся стрелка.
        angles = [int(t.current_angle) for t in self.rdo_tasks]
        self.event_bus.emit(
            GameEvent(
                task_type='rdo',
                event_type='arrow_update',
                timestamp_ms=self.session_timer.elapsed(),
                stimulus_value=','.join(map(str, angles)),
            )
        )

        event = GameEvent(
            task_type='rdo',
            event_type='response_received',
            timestamp_ms=current_time,
            stimulus_value=f"{arrow_index}:{int(stopped_angle)}",
            expected_response=f"zone_{int(task.target_angle_start)}-{int(task.target_angle_end)}",
            actual_response=str(int(stopped_angle)),
            is_correct=is_correct,
            latency_ms=latency_ms
        )
        self.event_bus.emit(event)
        self.logger.log_event(event)

        print(
            f"DEBUG GameSession: РДО[{arrow_index}] остановка, попадание={is_correct}, угол={stopped_angle:.1f}"
        )

        pause = int(self.rdo_params['interval_between_rounds_ms'])
        QTimer.singleShot(pause, lambda idx=arrow_index: self._start_next_rdo_round(idx))

    def _start_next_rdo_round(self, arrow_index: int):
        """Запускает следующий раунд РДО для конкретной стрелки."""
        if not self.is_running:
            return

        if arrow_index < 0 or arrow_index >= len(self.rdo_tasks):
            return

        task = self.rdo_tasks[arrow_index]
        success = task.start_new_round()
        if success:
            self.current_rdo_round_start_time_ms[arrow_index] = self.session_timer.elapsed()
            event = GameEvent(
                task_type='rdo',
                event_type='round_started',
                timestamp_ms=self.session_timer.elapsed(),
                stimulus_value=f"arrow_{arrow_index}_round_{task.current_round}"
            )
            self.event_bus.emit(event)
            self.logger.log_event(event)
    
    def _handle_reaction_response(self, key: str):
        """Обрабатывает ответ на реакцию."""
        if not self.is_running or self.current_reaction_stimulus is None:
            return
        
        current_time = self.session_timer.elapsed()
        latency = current_time - self.current_reaction_show_time
        
        # Проверяем только если ответ в окне реакции
        if latency > self.reaction_params['reaction_window_ms']:
            return  # Ответ слишком поздний, игнорируем
        
        is_correct = self.reaction_task.is_correct_response(self.current_reaction_stimulus, key)
        expected_key = self.reaction_task.get_expected_key(self.current_reaction_stimulus)
        
        event = GameEvent(
            task_type='reaction',
            event_type='response_received',
            timestamp_ms=current_time,
            stimulus_value=self.current_reaction_stimulus,
            expected_response=expected_key,
            actual_response=key,
            is_correct=is_correct,
            latency_ms=latency
        )
        
        self.event_bus.emit(event)
        self.logger.log_event(event)

        # Засчитываем только первый ответ на показанный стимул.
        # Иначе многократные нажатия по одному и тому же сигналу искажают
        # точность и среднее время ответа.
        self.current_reaction_stimulus = None
    
    def _on_rdo_stimulus_shown(self, event: GameEvent):
        """Callback для события показа РДО стимула."""
        # Здесь может быть логика обновления UI
        pass
    
    def _on_reaction_stimulus_shown(self, event: GameEvent):
        """Callback для события показа стимула реакции."""
        # Здесь может быть логика обновления UI
        pass
    
    def _calculate_summary(self) -> SessionSummary:
        """Вычисляет итоги сессии."""
        events = self.logger.get_events()
        duration_ms = self.session_timer.elapsed()
        
        # Метрики РДО
        rdo_acc, rdo_time, rdo_total, rdo_correct = \
            StatisticsCalculator.calculate_task_metrics(events, 'rdo')
        
        # Метрики Реакции
        reaction_acc, reaction_time, reaction_total, reaction_correct = \
            StatisticsCalculator.calculate_task_metrics(events, 'reaction')
        
        # Комбинированный скор
        combined_score = StatisticsCalculator.calculate_combined_score(
            rdo_acc, reaction_acc, rdo_time, reaction_time
        )
        
        summary = SessionSummary(
            session_id=None,
            user_id=self.user_id,
            user_name=self.user_name,
            difficulty_level=self.difficulty,
            start_time=self.start_time,
            end_time=self.end_time,
            duration_ms=duration_ms,
            rdo_accuracy=rdo_acc,
            rdo_avg_response_time_ms=rdo_time,
            rdo_total_attempts=rdo_total,
            rdo_correct_attempts=rdo_correct,
            reaction_accuracy=reaction_acc,
            reaction_avg_response_time_ms=reaction_time,
            reaction_total_attempts=reaction_total,
            reaction_correct_attempts=reaction_correct,
            combined_score=combined_score,
            events=events
        )
        
        return summary
    
    def handle_key_press(self, key: str) -> bool:
        """Обрабатывает нажатие клавиши. Возвращает True если обработано."""
        print(f"DEBUG GameSession: handle_key_press('{key}'), is_running={self.is_running}")
        if not self.is_running:
            print("DEBUG GameSession: Сессия не запущена, игнорируем")
            return False
        result = self.input_handler.handle_key_press(key)
        print(f"DEBUG GameSession: input_handler.handle_key_press вернул {result}")
        return result

    def request_rdo_stop(self) -> bool:
        """Запросить остановку стрелки РДО (например, по ЛКМ).

        Returns:
            True если запрос принят (стрелка вращалась), иначе False.
        """
        # Сохраняем поведение для совместимости: останавливаем первую стрелку.
        if not self.is_running or not self.rdo_tasks[0].is_rotating:
            return False
        self._handle_rdo_stop(0)
        return True

    def get_rdo_states(self) -> List[dict]:
        """Состояния всех стрелок РДО (для UI)."""
        return [task.get_current_state() for task in self.rdo_tasks]
