# -*- coding: utf-8 -*-
"""
UI экраны приложения.
"""
from PyQt6.QtWidgets import (
    QMainWindow, QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
    QLineEdit, QComboBox, QDialog, QTableWidget, QTableWidgetItem,
    QMessageBox, QSpinBox, QAbstractItemView
)
from PyQt6.QtCore import Qt, pyqtSignal, QTimer, QElapsedTimer, QPointF
from PyQt6.QtGui import QFont, QColor, QKeyEvent, QPainter, QPen, QPolygonF
import math
from datetime import datetime
from typing import Optional
from functools import partial

from src.utils.config import RDO_PARAMS, REACTION_PARAMS, COLOR_MAP
from src.models.game_session import GameSession
from src.database.db_manager import DatabaseManager
from src.utils.statistics import StatisticsCalculator


class RotatingArrowWidget(QWidget):
    """Виджет для отображения вращающейся стрелки."""

    def __init__(self):
        super().__init__()
        self.current_angle = 0.0
        self.target_zone_start = 0.0
        self.target_zone_end = 60.0
        self.is_rotating = True
        self.setMinimumSize(300, 300)
    
    def update_arrow(self, angle: float, target_start: float, target_end: float, is_rotating: bool):
        """Обновляет состояние стрелки."""
        self.current_angle = angle
        self.target_zone_start = target_start
        self.target_zone_end = target_end
        self.is_rotating = is_rotating
        self.update()  # Перерисовываем виджет

    # Остановка стрелок происходит с клавиатуры (← ↑ →), поэтому мышь не обрабатываем.
    
    def paintEvent(self, event):
        """Рисует окружность, целевую зону и стрелку."""
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        
        # Центр и радиус
        center_x = self.width() // 2
        center_y = self.height() // 2
        radius = min(center_x, center_y) - 20
        
        # Рисуем окружность
        painter.setPen(QPen(QColor(100, 100, 100), 2))
        painter.drawEllipse(center_x - radius, center_y - radius, radius * 2, radius * 2)
        
        # Рисуем целевую зону (зеленая дуга)
        painter.setPen(QPen(QColor(0, 200, 0), 10))
        # В нашей системе: 0° сверху, вращение по часовой.
        # В Qt: 0° справа (3 часа), положительный span против часовой.
        # Поэтому: startQt = 90° - start, а span делаем отрицательным (по часовой).
        start_angle_qt = int((90 - self.target_zone_start) * 16)
        span_angle_qt = -int((self.target_zone_end - self.target_zone_start) * 16)
        painter.drawArc(
            center_x - radius,
            center_y - radius,
            radius * 2,
            radius * 2,
            start_angle_qt,
            span_angle_qt
        )
        
        # Рисуем стрелку
        arrow_length = radius - 10
        angle_rad = math.radians(self.current_angle - 90)  # -90 чтобы 0° был сверху
        arrow_tip_x = center_x + arrow_length * math.cos(angle_rad)
        arrow_tip_y = center_y + arrow_length * math.sin(angle_rad)
        
        # Цвет стрелки
        if self.is_rotating:
            arrow_color = QColor(200, 0, 0)  # Красная когда вращается
        else:
            arrow_color = QColor(0, 0, 200)  # Синяя когда остановлена
        
        painter.setPen(QPen(arrow_color, 4))
        painter.drawLine(center_x, center_y, int(arrow_tip_x), int(arrow_tip_y))
        
        # Рисуем наконечник стрелки (треугольник)
        arrow_head_size = 15
        angle1 = angle_rad + math.radians(150)
        angle2 = angle_rad - math.radians(150)
        
        point1_x = arrow_tip_x + arrow_head_size * math.cos(angle1)
        point1_y = arrow_tip_y + arrow_head_size * math.sin(angle1)
        point2_x = arrow_tip_x + arrow_head_size * math.cos(angle2)
        point2_y = arrow_tip_y + arrow_head_size * math.sin(angle2)
        
        triangle = QPolygonF([
            QPointF(arrow_tip_x, arrow_tip_y),
            QPointF(point1_x, point1_y),
            QPointF(point2_x, point2_y)
        ])
        
        painter.setBrush(arrow_color)
        painter.drawPolygon(triangle)



class CircleLight(QWidget):
    """Один круговой индикатор (горит/не горит) с подписью клавиши."""

    def __init__(self, on_color: QColor, label: str = '', size: int = 80):
        super().__init__()
        self._on_color = on_color
        self._is_on = False
        self._size = size
        self._label = label
        self.setFixedSize(size, size)

    def set_label(self, label: str) -> None:
        self._label = label
        self.update()

    def set_on(self, is_on: bool) -> None:
        self._is_on = is_on
        self.update()

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)

        rect = self.rect().adjusted(6, 6, -6, -6)

        if self._is_on:
            fill = self._on_color
            border = QColor(60, 60, 60)
        else:
            fill = QColor(240, 240, 240)
            border = QColor(160, 160, 160)

        painter.setPen(QPen(border, 3))
        painter.setBrush(fill)
        painter.drawEllipse(rect)

        if self._label:
            painter.setPen(QColor(20, 20, 20))
            font = painter.font()
            font.setBold(True)
            font.setPointSize(18)
            painter.setFont(font)
            painter.drawText(self.rect(), Qt.AlignmentFlag.AlignCenter, self._label)


class ReactionLightsWidget(QWidget):
    """Виджет реакции: 4 кружка-индикатора (Red/Blue/Green/Yellow)."""

    SIGNALS = ['Red', 'Blue', 'Green', 'Yellow']
    KEY_ORDER = ['z', 'x', 'c', 'v']

    def __init__(self, key_mapping: dict | None = None):
        super().__init__()
        layout = QHBoxLayout()
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(12)
        layout.setAlignment(Qt.AlignmentFlag.AlignCenter)

        self._lights = {}

        # Создаем все индикаторы
        for signal_name in self.SIGNALS:
            qcolor = QColor(COLOR_MAP.get(signal_name, '#f0f0f0'))
            self._lights[signal_name.lower()] = CircleLight(qcolor, label='', size=80)

        # Раскладываем по порядку клавиш: z x c v
        key_mapping = key_mapping or {}
        used_signals: set[str] = set()

        for key in self.KEY_ORDER:
            for signal_name, mapped_key in key_mapping.items():
                if (mapped_key or '').lower() == key and signal_name in self.SIGNALS and signal_name not in used_signals:
                    layout.addWidget(self._lights[signal_name.lower()])
                    used_signals.add(signal_name)
                    break

        # Добавляем оставшиеся кружки (если какие-то не были замаплены)
        for signal_name in self.SIGNALS:
            if signal_name not in used_signals:
                layout.addWidget(self._lights[signal_name.lower()])

        self.setLayout(layout)

        self.set_key_labels(key_mapping)

    def show_stimulus(self, stimulus_value: str) -> None:
        self.clear()
        if not stimulus_value:
            return
        key = stimulus_value.lower()
        if key in self._lights:
            self._lights[key].set_on(True)

    def clear(self) -> None:
        for light in self._lights.values():
            light.set_on(False)

    def set_key_labels(self, key_mapping: dict) -> None:
        """Установить подписи клавиш по маппингу signal->key."""
        for signal_name in self.SIGNALS:
            key = (key_mapping or {}).get(signal_name, '')
            light = self._lights.get(signal_name.lower())
            if light is not None:
                light.set_label((key or '').upper())


class StartScreen(QWidget):
    """Экран выбора участника и начала сессии."""
    
    session_started = pyqtSignal(str, str, str, int)  # user_name, user_id, difficulty, duration_sec
    show_leaderboard = pyqtSignal()
    
    def __init__(self, db_manager: DatabaseManager):
        super().__init__()
        self.db_manager = db_manager
        self.setup_ui()
    
    def setup_ui(self):
        """Инициализирует UI."""
        layout = QVBoxLayout()
        
        # Заголовок
        title = QLabel('Когнитивный тест - Двойное задание')
        title_font = QFont()
        title_font.setPointSize(18)
        title_font.setBold(True)
        title.setFont(title_font)
        layout.addWidget(title)
        
        # Ввод имени
        layout.addWidget(QLabel('Ваше имя:'))
        self.name_input = QLineEdit()
        layout.addWidget(self.name_input)
        
        # Выбор уровня сложности
        layout.addWidget(QLabel('Уровень сложности:'))
        self.difficulty_combo = QComboBox()
        self.difficulty_combo.addItems(['easy', 'medium', 'hard'])
        layout.addWidget(self.difficulty_combo)

        # Длительность теста
        layout.addWidget(QLabel('Длительность теста (сек):'))
        self.duration_spin = QSpinBox()
        self.duration_spin.setRange(30, 1800)  # 30 сек ... 30 минут
        self.duration_spin.setSingleStep(30)
        self.duration_spin.setValue(120)  # 2 минуты по умолчанию
        layout.addWidget(self.duration_spin)
        
        # Описание уровней
        desc_easy = f"Easy: {RDO_PARAMS['easy']['description']}"
        self.desc_label = QLabel(desc_easy)
        self.desc_label.setStyleSheet("color: gray;")
        layout.addWidget(self.desc_label)
        
        self.difficulty_combo.currentTextChanged.connect(self._update_description)
        
        # Кнопки
        button_layout = QHBoxLayout()
        
        start_btn = QPushButton('Начать сессию')
        start_btn.clicked.connect(self._on_start_clicked)
        button_layout.addWidget(start_btn)

        leaderboard_btn = QPushButton('Лидерборд')
        leaderboard_btn.clicked.connect(lambda: self.show_leaderboard.emit())
        button_layout.addWidget(leaderboard_btn)
        
        layout.addLayout(button_layout)
        layout.addStretch()
        
        self.setLayout(layout)
    
    def _update_description(self, difficulty: str):
        """Обновляет описание уровня."""
        rdo_desc = RDO_PARAMS[difficulty]['description']
        reaction_desc = REACTION_PARAMS[difficulty]['description']
        self.desc_label.setText(f"РДО: {rdo_desc} | Реакция: {reaction_desc}")
    
    def _on_start_clicked(self):
        """Обрабатывает нажатие кнопки Start."""
        print("DEBUG: Кнопка 'Начать сессию' нажата")
        name = self.name_input.text().strip()
        difficulty = self.difficulty_combo.currentText()
        print(f"DEBUG: Имя='{name}', Сложность='{difficulty}'")
        
        if not name:
            print("DEBUG: Имя пустое, показываем предупреждение")
            QMessageBox.warning(self, 'Ошибка', 'Пожалуйста, введите имя')
            return
        
        print("DEBUG: Получаем/создаем пользователя в БД")
        try:
            user_id = self.db_manager.get_or_create_user(name)
            print(f"DEBUG: user_id={user_id}, излучаем сигнал session_started")
            duration_sec = int(self.duration_spin.value())
            self.session_started.emit(name, str(user_id), difficulty, duration_sec)
        except Exception as e:
            print(f"ERROR: Ошибка при создании пользователя: {e}")
            import traceback
            traceback.print_exc()
            QMessageBox.critical(self, 'Ошибка', f'Ошибка при создании пользователя: {e}')


class GameSessionScreen(QWidget):
    """Экран активной игровой сессии."""
    
    session_ended = pyqtSignal(object)  # SessionSummary
    
    def __init__(self, game_session: GameSession):
        super().__init__()
        self.game_session = game_session
        self.setup_ui()
        
        # Подписываемся на события сессии
        self.game_session.event_bus.subscribe('rdo:arrow_update', self._on_arrow_update)
        self.game_session.event_bus.subscribe('rdo:round_started', self._on_rdo_round_started)
        self.game_session.event_bus.subscribe('reaction:stimulus_shown', self._on_reaction_stimulus)
        self.game_session.event_bus.subscribe('reaction:stimulus_cleared', self._on_reaction_stimulus_cleared)
        
        # Таймер сессии
        self.session_timer = QTimer()
        self.session_timer.timeout.connect(self._update_stats)
        self.session_timer.start(100)  # Обновляем каждые 100 мс
        
        # Таймер автозавершения (если надо)
        self.auto_end_timer = QTimer()
        self.auto_end_timer.timeout.connect(self._check_auto_end)
        self.auto_end_timer.start(250)
    
    def setup_ui(self):
        """Инициализирует UI."""
        layout = QVBoxLayout()
        layout.setContentsMargins(12, 12, 12, 12)
        layout.setSpacing(10)
        
        # Устанавливаем фокус на виджет для обработки клавиш
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        
        # Заголовок
        title = QLabel('Выполняйте оба теста одновременно')
        title_font = QFont()
        title_font.setPointSize(14)
        title_font.setBold(True)
        title.setFont(title_font)
        title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(title)
        
        # Основной контейнер для двух тестов (вертикально: РДО сверху)
        main_layout = QVBoxLayout()
        main_layout.setContentsMargins(0, 0, 0, 0)
        main_layout.setSpacing(10)
        main_layout.setAlignment(Qt.AlignmentFlag.AlignTop | Qt.AlignmentFlag.AlignHCenter)
        
        # === ЛЕВАЯ ПАНЕЛЬ: РДО ===
        rdo_layout = QVBoxLayout()
        rdo_layout.setContentsMargins(0, 0, 0, 0)
        rdo_layout.setSpacing(6)
        rdo_layout.setAlignment(Qt.AlignmentFlag.AlignHCenter)
        rdo_title = QLabel('РДО (Остановите стрелки в зеленой зоне)')
        rdo_title.setFont(QFont('Arial', 12, QFont.Weight.Bold))
        rdo_title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        rdo_layout.addWidget(rdo_title)
        
        # 3 виджета со стрелками (← ↑ →)
        arrows_row = QHBoxLayout()
        arrows_row.setContentsMargins(0, 0, 0, 0)
        arrows_row.setSpacing(12)
        arrows_row.setAlignment(Qt.AlignmentFlag.AlignCenter)

        self.arrow_widgets: list[RotatingArrowWidget] = []
        for _ in range(3):
            w = RotatingArrowWidget()
            w.setMinimumSize(220, 220)
            w.setFocusPolicy(Qt.FocusPolicy.NoFocus)
            self.arrow_widgets.append(w)
            arrows_row.addWidget(w)

        rdo_layout.addLayout(arrows_row)

        rdo_instr = QLabel('Остановите стрелки клавишами:  ← (левая)   ↑ (средняя)   → (правая)')
        rdo_instr.setStyleSheet("color: gray; font-size: 10px;")
        rdo_instr.setAlignment(Qt.AlignmentFlag.AlignCenter)
        rdo_layout.addWidget(rdo_instr)
        
        self.rdo_stats = QLabel('Попыток: 0 | Попаданий: 0%')
        self.rdo_stats.setAlignment(Qt.AlignmentFlag.AlignCenter)
        rdo_layout.addWidget(self.rdo_stats)
        
        main_layout.addLayout(rdo_layout)

        main_layout.addSpacing(12)
        
        # === ПРАВАЯ ПАНЕЛЬ: Реакция ===
        reaction_layout = QVBoxLayout()
        reaction_layout.setContentsMargins(0, 0, 0, 0)
        reaction_layout.setSpacing(6)
        reaction_layout.setAlignment(Qt.AlignmentFlag.AlignHCenter)
        reaction_title = QLabel('Реакция на сигналы')
        reaction_title.setFont(QFont('Arial', 12, QFont.Weight.Bold))
        reaction_title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        reaction_layout.addWidget(reaction_title)
        
        self.reaction_lights = ReactionLightsWidget(self.game_session.reaction_params['key_mapping'])
        reaction_layout.addWidget(self.reaction_lights, alignment=Qt.AlignmentFlag.AlignHCenter)
        
        # Маппинг клавиш
        reaction_keys = self.game_session.reaction_params['key_mapping']
        keys_str = ', '.join([f"{k}→{v.upper()}" for k, v in reaction_keys.items()])
        reaction_instr = QLabel(f'Нажимайте правильную кнопку:\n{keys_str}')
        reaction_instr.setStyleSheet("color: gray; font-size: 10px;")
        reaction_instr.setAlignment(Qt.AlignmentFlag.AlignCenter)
        reaction_layout.addWidget(reaction_instr)
        
        self.reaction_stats = QLabel('Точность: --% | Время: -- мс')
        self.reaction_stats.setAlignment(Qt.AlignmentFlag.AlignCenter)
        reaction_layout.addWidget(self.reaction_stats)
        
        main_layout.addLayout(reaction_layout)
        
        layout.addLayout(main_layout)
        
        # Нижняя панель со статистикой
        bottom_layout = QHBoxLayout()
        bottom_layout.setContentsMargins(0, 6, 0, 0)
        
        self.time_label = QLabel('Время: 0 сек')
        bottom_layout.addWidget(self.time_label)
        
        bottom_layout.addStretch()
        
        end_btn = QPushButton('Завершить')
        end_btn.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        end_btn.clicked.connect(self._on_end_clicked)
        bottom_layout.addWidget(end_btn)
        
        layout.addLayout(bottom_layout)
        
        self.setLayout(layout)
    
    def _on_arrow_update(self, event):
        """Обновляет отображение вращающейся стрелки."""
        states = self.game_session.get_rdo_states()
        for i, state in enumerate(states[: len(self.arrow_widgets)]):
            self.arrow_widgets[i].update_arrow(
                state['current_angle'],
                state['target_angle_start'],
                state['target_angle_end'],
                state['is_rotating']
            )
    
    def _on_rdo_round_started(self, event):
        """Обновляет информацию о новом раунде РДО."""
        states = self.game_session.get_rdo_states()
        for i, state in enumerate(states[: len(self.arrow_widgets)]):
            self.arrow_widgets[i].update_arrow(
                state['current_angle'],
                state['target_angle_start'],
                state['target_angle_end'],
                state['is_rotating']
            )
    
    def _on_rdo_stimulus(self, event):
        """Обновляет стимул РДО (не используется для вращающейся стрелки)."""
        pass
    
    def _on_reaction_stimulus(self, event):
        """Обновляет стимул реакции."""
        self.reaction_lights.show_stimulus(event.stimulus_value)

    def _on_reaction_stimulus_cleared(self, event):
        """Гасит все кружки между стимулами."""
        self.reaction_lights.clear()
    
    def _update_stats(self):
        """Обновляет статистику на экране."""
        elapsed_ms = self.game_session.session_timer.elapsed()
        elapsed_sec = elapsed_ms / 1000
        self.time_label.setText(f'Время: {elapsed_sec:.1f} сек')
        
        # Вычисляем текущие метрики
        events = self.game_session.logger.get_events()
        
        rdo_acc, rdo_time, rdo_total, _ = StatisticsCalculator.calculate_task_metrics(events, 'rdo')
        reaction_acc, reaction_time, _, _ = StatisticsCalculator.calculate_task_metrics(events, 'reaction')
        
        # Для РДО показываем количество попыток и процент попаданий (для 3 стрелок суммарно)
        self.rdo_stats.setText(f'Попыток: {rdo_total} | Попаданий: {int(rdo_acc*100)}%')
        
        self.reaction_stats.setText(f'Точность: {int(reaction_acc*100)}% | Время: {reaction_time:.0f} мс')
        
        combined = StatisticsCalculator.calculate_combined_score(rdo_acc, reaction_acc, rdo_time, reaction_time)
        _ = combined
    
    def _check_auto_end(self):
        """Проверяет, нужно ли автоматически завершить сессию."""
        # Завершаем сессию по таймеру, заданному при старте.
        elapsed_ms = self.game_session.session_timer.elapsed()
        if elapsed_ms >= int(self.game_session.session_duration_ms):
            self._on_end_clicked()
    
    def _on_end_clicked(self):
        """Завершает сессию."""
        self.session_timer.stop()
        self.auto_end_timer.stop()
        
        summary = self.game_session.stop()
        self.session_ended.emit(summary)
    
    def keyPressEvent(self, event: QKeyEvent):
        """Обрабатывает нажатие клавиши."""
        print(f"DEBUG GameSessionScreen: keyPressEvent - key={event.key()}, text='{event.text()}', isAutoRepeat={event.isAutoRepeat()}")
        if not event.isAutoRepeat():  # Игнорируем повторы
            # Для стрелок event.text() обычно пустой — берём Qt.Key
            if event.key() == Qt.Key.Key_Left:
                key = 'left'
            elif event.key() == Qt.Key.Key_Up:
                key = 'up'
            elif event.key() == Qt.Key.Key_Right:
                key = 'right'
            else:
                key = (event.text() or '').lower()
            print(f"DEBUG GameSessionScreen: Передаем в game_session.handle_key_press('{key}')")
            result = self.game_session.handle_key_press(key)
            print(f"DEBUG GameSessionScreen: handle_key_press вернул {result}")
    
    def showEvent(self, event):
        """Вызывается когда виджет показывается."""
        super().showEvent(event)
        print("DEBUG GameSessionScreen: showEvent - устанавливаем фокус")
        self.setFocus()  # Устанавливаем фокус когда экран показывается


class ResultScreen(QWidget):
    """Экран результатов."""
    
    back_to_start = pyqtSignal()
    
    def __init__(self, db_manager: DatabaseManager):
        super().__init__()
        self.db_manager = db_manager
        self.summary = None
    
    def setup_ui(self):
        """Инициализирует UI."""
        layout = QVBoxLayout()
        
        title = QLabel('Результаты сессии')
        title_font = QFont()
        title_font.setPointSize(18)
        title_font.setBold(True)
        title.setFont(title_font)
        layout.addWidget(title)
        
        # Результаты
        self.result_text = QLabel('')
        self.result_text.setFont(QFont('Courier', 10))
        self.result_text.setAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignTop)
        layout.addWidget(self.result_text)
        
        layout.addStretch()
        
        # Кнопки
        button_layout = QHBoxLayout()
        
        back_btn = QPushButton('В начало')
        back_btn.clicked.connect(lambda: self.back_to_start.emit())
        button_layout.addWidget(back_btn)
        
        export_btn = QPushButton('Экспортировать')
        export_btn.clicked.connect(self._on_export)
        button_layout.addWidget(export_btn)
        
        layout.addLayout(button_layout)
        
        self.setLayout(layout)
    
    def show_results(self, summary):
        """Показывает результаты."""
        self.summary = summary
        
        result_text = StatisticsCalculator.generate_summary(summary)
        self.result_text.setText(result_text)
    
    def _on_export(self):
        """Экспортирует события в JSON и CSV (каждые 10 секунд)."""
        if self.summary:
            stamp = datetime.now().strftime('%Y%m%d_%H%M%S')
            filepath = f"session_{self.summary.user_name}_{stamp}.json"
            from src.utils.logger import EventLogger
            logger = EventLogger()
            for event in self.summary.events:
                logger.log_event(event)
            logger.export_to_json(filepath)

            # CSV со статистикой каждые 10 секунд
            csv_path = StatisticsCalculator.export_time_windows_to_csv(self.summary, window_sec=10)
            
            QMessageBox.information(self, 'Успех', f'JSON: {filepath}\nCSV (10s): {csv_path}')


class LeaderboardScreen(QWidget):
    """Экран лидерборда (без отображения скора)."""

    back_to_start = pyqtSignal()

    def __init__(self, db_manager: DatabaseManager):
        super().__init__()
        self.db_manager = db_manager
        self.setup_ui()

    def setup_ui(self):
        """Инициализирует UI."""
        layout = QVBoxLayout()

        title = QLabel('Лидерборд')
        title_font = QFont()
        title_font.setPointSize(18)
        title_font.setBold(True)
        title.setFont(title_font)
        layout.addWidget(title)

        # Фильтр по сложности
        filter_layout = QHBoxLayout()
        filter_layout.addWidget(QLabel('Фильтр по сложности:'))
        self.difficulty_filter = QComboBox()
        self.difficulty_filter.addItems(['Все', 'easy', 'medium', 'hard'])
        self.difficulty_filter.currentTextChanged.connect(self._refresh_leaderboard)
        filter_layout.addWidget(self.difficulty_filter)
        filter_layout.addStretch()
        layout.addLayout(filter_layout)

        # Таблица
        self.table = QTableWidget()
        self.table.setColumnCount(8)
        self.table.setHorizontalHeaderLabels([
            'Участник',
            'Уровень',
            'РДО точн.',
            'РДО время',
            'Реакц. точн.',
            'Реакц. время',
            'Дата',
            'Состояние'
        ])
        self.table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.table.setColumnWidth(0, 150)
        self.table.setColumnWidth(1, 90)
        self.table.setColumnWidth(2, 90)
        self.table.setColumnWidth(3, 90)
        self.table.setColumnWidth(4, 100)
        self.table.setColumnWidth(5, 100)
        self.table.setColumnWidth(6, 120)
        self.table.setColumnWidth(7, 140)
        layout.addWidget(self.table)

        # Кнопки
        button_layout = QHBoxLayout()

        back_btn = QPushButton('Вернуться')
        back_btn.clicked.connect(lambda: self.back_to_start.emit())
        button_layout.addWidget(back_btn)

        clear_btn = QPushButton('Очистить лидерборд')
        clear_btn.clicked.connect(self._on_clear_leaderboard)
        button_layout.addWidget(clear_btn)

        delete_btn = QPushButton('Удалить запись')
        delete_btn.clicked.connect(self._on_delete_selected_record)
        button_layout.addWidget(delete_btn)

        export_btn = QPushButton('Экспортировать CSV')
        export_btn.clicked.connect(self._on_export_csv)
        button_layout.addWidget(export_btn)

        layout.addLayout(button_layout)
        self.setLayout(layout)

    def _refresh_leaderboard(self):
        """Обновляет лидерборд."""
        difficulty = self.difficulty_filter.currentText()
        difficulty = None if difficulty == 'Все' else difficulty

        leaderboard = self.db_manager.get_leaderboard(difficulty_level=difficulty, limit=20)
        self.table.setRowCount(len(leaderboard))

        for row, record in enumerate(leaderboard):
            name_item = QTableWidgetItem(record['name'])
            # Храним session_id в UserRole у первого столбца
            name_item.setData(Qt.ItemDataRole.UserRole, record.get('session_id'))
            self.table.setItem(row, 0, name_item)
            self.table.setItem(row, 1, QTableWidgetItem(record['difficulty_level']))
            self.table.setItem(row, 2, QTableWidgetItem(f"{int((record['rdo_accuracy'] or 0)*100)}%"))
            self.table.setItem(row, 3, QTableWidgetItem(f"{(record['rdo_avg_response_time_ms'] or 0):.0f} мс"))
            self.table.setItem(row, 4, QTableWidgetItem(f"{int((record['reaction_accuracy'] or 0)*100)}%"))
            self.table.setItem(row, 5, QTableWidgetItem(f"{(record['reaction_avg_response_time_ms'] or 0):.0f} мс"))
            self.table.setItem(row, 6, QTableWidgetItem(str(record['start_time'])[:10]))

            session_id = record.get('session_id')
            state_combo = QComboBox()
            state_combo.addItems(['нормальное', 'утомление', 'оптимальное'])
            current_state = (record.get('operator_state') or '').strip().lower()
            if current_state in {'нормальное', 'утомление', 'оптимальное'}:
                state_combo.blockSignals(True)
                state_combo.setCurrentText(current_state)
                state_combo.blockSignals(False)
            else:
                # По умолчанию показываем "нормальное", но не записываем в БД,
                # пока пользователь явно не изменит значение.
                state_combo.blockSignals(True)
                state_combo.setCurrentText('нормальное')
                state_combo.blockSignals(False)

            if session_id is not None:
                state_combo.currentTextChanged.connect(
                    partial(self._on_operator_state_changed, int(session_id))
                )
            self.table.setCellWidget(row, 7, state_combo)

    def _on_operator_state_changed(self, session_id: int, new_state: str) -> None:
        """Сохраняет выбранное состояние в БД."""
        try:
            self.db_manager.update_session_operator_state(session_id, new_state)
        except Exception as e:
            QMessageBox.critical(self, 'Ошибка', f'Не удалось сохранить состояние: {e}')

    def _get_selected_session_id(self) -> Optional[int]:
        """Возвращает session_id выбранной строки или None."""
        row = self.table.currentRow()
        if row < 0:
            return None
        item = self.table.item(row, 0)
        if item is None:
            return None
        session_id = item.data(Qt.ItemDataRole.UserRole)
        return int(session_id) if session_id is not None else None

    def _on_delete_selected_record(self):
        """Удаляет одну выбранную запись из лидерборда (сессию + события)."""
        session_id = self._get_selected_session_id()
        if session_id is None:
            QMessageBox.warning(self, 'Нет выбора', 'Выберите строку в таблице, которую нужно удалить.')
            return

        row = self.table.currentRow()
        name = self.table.item(row, 0).text() if self.table.item(row, 0) else ''
        date = self.table.item(row, 6).text() if self.table.item(row, 6) else ''
        difficulty = self.table.item(row, 1).text() if self.table.item(row, 1) else ''

        reply = QMessageBox.question(
            self,
            'Подтверждение',
            f'Удалить запись?\n\nУчастник: {name}\nУровень: {difficulty}\nДата: {date}',
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        if reply != QMessageBox.StandardButton.Yes:
            return

        try:
            self.db_manager.delete_session(session_id)
            self._refresh_leaderboard()
            QMessageBox.information(self, 'Готово', 'Запись удалена')
        except Exception as e:
            QMessageBox.critical(self, 'Ошибка', f'Не удалось удалить запись: {e}')

    def _on_export_csv(self):
        """Экспортирует сессии в CSV (без скора)."""
        filepath = f"leaderboard_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv"
        self.db_manager.export_to_csv(filepath)
        QMessageBox.information(self, 'Успех', f'Данные экспортированы в {filepath}')

    def _on_clear_leaderboard(self):
        """Очищает данные лидерборда (sessions + events)."""
        reply = QMessageBox.question(
            self,
            'Подтверждение',
            'Удалить все данные лидерборда?\n\nБудут удалены все сессии и события. Пользователи останутся.',
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        if reply != QMessageBox.StandardButton.Yes:
            return

        try:
            self.db_manager.clear_leaderboard_data()
            self._refresh_leaderboard()
            QMessageBox.information(self, 'Готово', 'Лидерборд очищен')
        except Exception as e:
            QMessageBox.critical(self, 'Ошибка', f'Не удалось очистить лидерборд: {e}')

    def showEvent(self, event):
        """Обновляет лидерборд при показе."""
        super().showEvent(event)
        self._refresh_leaderboard()


class MainWindow(QMainWindow):
    """Главное окно приложения."""
    
    def __init__(self, db_manager: DatabaseManager):
        super().__init__()
        self.db_manager = db_manager
        self.setWindowTitle('Attention Simulator - Когнитивный тест')
        self.setGeometry(100, 100, 1200, 700)
        
        # Создаем экраны
        self.start_screen = StartScreen(db_manager)
        self.result_screen = None
        self.leaderboard_screen = None
        
        self.current_screen = None
        
        # Сигналы
        self.start_screen.session_started.connect(self._on_session_started)
        self.start_screen.show_leaderboard.connect(self._on_show_leaderboard)
        
        # Показываем стартовый экран
        self._show_screen(self.start_screen)
    
    def _show_screen(self, screen):
        """Показывает экран."""
        # Сохраняем текущий экран от удаления
        if self.current_screen is not None:
            self.current_screen.setParent(None)  # Отвязываем от родителя
        
        self.setCentralWidget(screen)
        self.current_screen = screen
    
    def _on_session_started(self, user_name: str, user_id: str, difficulty: str, duration_sec: int):
        """Начинает игровую сессию."""
        print(f"DEBUG MainWindow: _on_session_started вызван: user_name={user_name}, user_id={user_id}, difficulty={difficulty}, duration_sec={duration_sec}")
        try:
            game_session = GameSession(int(user_id), user_name, difficulty, session_duration_ms=int(duration_sec) * 1000)
            print("DEBUG MainWindow: GameSession создана, запускаем start()")
            game_session.start()
            print("DEBUG MainWindow: GameSession.start() завершена")
            
            game_screen = GameSessionScreen(game_session)
            game_screen.session_ended.connect(
                lambda summary: self._on_session_ended(summary, game_session)
            )
            
            print("DEBUG MainWindow: Показываем GameSessionScreen")
            self._show_screen(game_screen)
        except Exception as e:
            print(f"ERROR MainWindow: Ошибка при запуске сессии: {e}")
            import traceback
            traceback.print_exc()
            QMessageBox.critical(self, 'Ошибка', f'Ошибка при запуске сессии: {e}')
    
    def _on_session_ended(self, summary, game_session):
        """Завершает сессию и показывает результаты."""
        # Сохраняем в БД
        summary.session_id = self.db_manager.insert_session(summary)
        self.db_manager.insert_events(summary.session_id, summary.events)

        # Автоэкспорт CSV со статистикой каждые 10 секунд
        try:
            csv_path = StatisticsCalculator.export_time_windows_to_csv(summary, window_sec=10)
            print(f"DEBUG MainWindow: Time-series CSV сохранен: {csv_path}")
        except Exception as e:
            print(f"ERROR MainWindow: Не удалось сохранить time-series CSV: {e}")
        
        # Показываем результаты
        self.result_screen = ResultScreen(self.db_manager)
        self.result_screen.setup_ui()
        self.result_screen.show_results(summary)
        self.result_screen.back_to_start.connect(self._on_back_to_start)
        
        self._show_screen(self.result_screen)
    
    def _on_back_to_start(self):
        """Возвращается на стартовый экран."""
        self._show_screen(self.start_screen)

    def _on_show_leaderboard(self):
        """Показывает лидерборд."""
        self.leaderboard_screen = LeaderboardScreen(self.db_manager)
        self.leaderboard_screen.back_to_start.connect(self._on_back_to_start)
        self._show_screen(self.leaderboard_screen)
