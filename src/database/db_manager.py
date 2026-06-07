# -*- coding: utf-8 -*-
"""
Менеджер базы данных SQLite.
"""
import sqlite3
import os
from datetime import datetime
from typing import List, Optional, Tuple
from src.models.data_models import SessionSummary, GameEvent


class DatabaseManager:
    """Управляет SQLite базой данных."""
    
    def __init__(self, db_path: str = None):
        if db_path is None:
            db_path = os.path.join(os.path.dirname(__file__), '..', '..', 'data', 'sessions.db')
        
        # Создаем директорию если ее нет
        os.makedirs(os.path.dirname(db_path), exist_ok=True)
        
        self.db_path = db_path
        self.conn = None
        
        self.connect()
        self.create_tables()
    
    def connect(self):
        """Подключается к БД."""
        self.conn = sqlite3.connect(self.db_path)
        self.conn.row_factory = sqlite3.Row
    
    def disconnect(self):
        """Отключается от БД."""
        if self.conn:
            self.conn.close()
    
    def create_tables(self):
        """Создает таблицы если их нет."""
        cursor = self.conn.cursor()
        
        # Таблица пользователей
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS users (
                user_id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)
        
        # Таблица сессий
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS sessions (
                session_id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                difficulty_level TEXT CHECK (difficulty_level IN ('easy', 'medium', 'hard')),
                start_time TIMESTAMP NOT NULL,
                end_time TIMESTAMP,
                duration_ms INTEGER,
                
                rdo_accuracy REAL,
                rdo_avg_response_time_ms REAL,
                rdo_total_attempts INTEGER,
                rdo_correct_attempts INTEGER,
                
                reaction_accuracy REAL,
                reaction_avg_response_time_ms REAL,
                reaction_total_attempts INTEGER,
                reaction_correct_attempts INTEGER,

                operator_state TEXT,
                
                combined_score REAL,
                
                FOREIGN KEY (user_id) REFERENCES users(user_id)
            )
        """)
        
        # Таблица событий
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS events (
                event_id INTEGER PRIMARY KEY AUTOINCREMENT,
                session_id INTEGER NOT NULL,
                task_type TEXT CHECK (task_type IN ('rdo', 'reaction')),
                event_type TEXT CHECK (event_type IN ('stimulus_shown', 'response_received')),
                
                stimulus_value TEXT,
                expected_response TEXT,
                actual_response TEXT,
                is_correct BOOLEAN,
                response_latency_ms INTEGER,
                timestamp_ms INTEGER,
                
                FOREIGN KEY (session_id) REFERENCES sessions(session_id)
            )
        """)
        
        # Индексы
        cursor.execute("""CREATE INDEX IF NOT EXISTS idx_sessions_user_difficulty 
                         ON sessions(user_id, difficulty_level)""")
        cursor.execute("""CREATE INDEX IF NOT EXISTS idx_events_session_task 
                         ON events(session_id, task_type)""")
        
        self.conn.commit()

        # На существующей БД колонок может не быть — делаем мягкую миграцию.
        self._ensure_sessions_operator_state_column()

    def _ensure_sessions_operator_state_column(self) -> None:
        """Добавляет колонку operator_state в sessions, если её ещё нет."""
        cursor = self.conn.cursor()
        cursor.execute("PRAGMA table_info(sessions)")
        columns = {row[1] for row in cursor.fetchall()}  # row[1] = name
        if 'operator_state' in columns:
            return
        cursor.execute("ALTER TABLE sessions ADD COLUMN operator_state TEXT")
        self.conn.commit()
    
    def insert_user(self, name: str) -> int:
        """Вставляет пользователя и возвращает user_id."""
        cursor = self.conn.cursor()
        cursor.execute("INSERT INTO users (name) VALUES (?)", (name,))
        self.conn.commit()
        return cursor.lastrowid
    
    def get_or_create_user(self, name: str) -> int:
        """Получает user_id или создает пользователя."""
        cursor = self.conn.cursor()
        cursor.execute("SELECT user_id FROM users WHERE name = ?", (name,))
        row = cursor.fetchone()
        
        if row:
            return row['user_id']
        else:
            return self.insert_user(name)
    
    def insert_session(self, summary: SessionSummary) -> int:
        """Вставляет сессию и возвращает session_id."""
        cursor = self.conn.cursor()
        
        cursor.execute("""
            INSERT INTO sessions (
                user_id, difficulty_level, start_time, end_time, duration_ms,
                rdo_accuracy, rdo_avg_response_time_ms, rdo_total_attempts, rdo_correct_attempts,
                reaction_accuracy, reaction_avg_response_time_ms, reaction_total_attempts, reaction_correct_attempts,
                combined_score
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            summary.user_id,
            summary.difficulty_level,
            summary.start_time.isoformat(),
            summary.end_time.isoformat() if summary.end_time else None,
            summary.duration_ms,
            summary.rdo_accuracy,
            summary.rdo_avg_response_time_ms,
            summary.rdo_total_attempts,
            summary.rdo_correct_attempts,
            summary.reaction_accuracy,
            summary.reaction_avg_response_time_ms,
            summary.reaction_total_attempts,
            summary.reaction_correct_attempts,
            summary.combined_score,
        ))
        
        self.conn.commit()
        return cursor.lastrowid
    
    def insert_events(self, session_id: int, events: List[GameEvent]):
        """Вставляет события сессии."""
        cursor = self.conn.cursor()

        # Таблица events ограничена CHECK по event_type.
        # Сохраняем только те типы, которые поддерживает схема.
        allowed_event_types = {'stimulus_shown', 'response_received'}
        
        for event in events:
            if event.event_type not in allowed_event_types:
                continue
            cursor.execute("""
                INSERT INTO events (
                    session_id, task_type, event_type,
                    stimulus_value, expected_response, actual_response,
                    is_correct, response_latency_ms, timestamp_ms
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                session_id,
                event.task_type,
                event.event_type,
                event.stimulus_value,
                event.expected_response,
                event.actual_response,
                event.is_correct,
                event.latency_ms,
                event.timestamp_ms,
            ))
        
        self.conn.commit()
    
    def get_sessions_by_user(self, user_id: int) -> List[dict]:
        """Получает все сессии пользователя."""
        cursor = self.conn.cursor()
        cursor.execute("""
            SELECT * FROM sessions WHERE user_id = ? ORDER BY start_time DESC
        """, (user_id,))
        
        return [dict(row) for row in cursor.fetchall()]
    
    def get_leaderboard(self, difficulty_level: Optional[str] = None, limit: int = 10) -> List[dict]:
        """Получает лидерборд по точности/времени (без отображения скора)."""
        cursor = self.conn.cursor()
        
        if difficulty_level:
            cursor.execute("""
                SELECT
                    s.session_id,
                    u.name,
                    s.difficulty_level,
                    s.rdo_accuracy,
                    s.rdo_avg_response_time_ms,
                    s.reaction_accuracy,
                    s.reaction_avg_response_time_ms,
                    s.operator_state,
                    s.start_time
                FROM sessions s
                JOIN users u ON s.user_id = u.user_id
                WHERE s.difficulty_level = ?
                ORDER BY ((s.rdo_accuracy + s.reaction_accuracy) / 2.0) DESC,
                         ((s.rdo_avg_response_time_ms + s.reaction_avg_response_time_ms) / 2.0) ASC,
                         s.start_time DESC
                LIMIT ?
            """, (difficulty_level, limit))
        else:
            cursor.execute("""
                SELECT
                    s.session_id,
                    u.name,
                    s.difficulty_level,
                    s.rdo_accuracy,
                    s.rdo_avg_response_time_ms,
                    s.reaction_accuracy,
                    s.reaction_avg_response_time_ms,
                    s.operator_state,
                    s.start_time
                FROM sessions s
                JOIN users u ON s.user_id = u.user_id
                ORDER BY ((s.rdo_accuracy + s.reaction_accuracy) / 2.0) DESC,
                         ((s.rdo_avg_response_time_ms + s.reaction_avg_response_time_ms) / 2.0) ASC,
                         s.start_time DESC
                LIMIT ?
            """, (limit,))
        
        return [dict(row) for row in cursor.fetchall()]

    def delete_session(self, session_id: int) -> None:
        """Удаляет одну сессию и связанные события.

        Используется для удаления отдельных записей в лидерборде.
        """
        cursor = self.conn.cursor()
        cursor.execute("DELETE FROM events WHERE session_id = ?", (session_id,))
        cursor.execute("DELETE FROM sessions WHERE session_id = ?", (session_id,))
        self.conn.commit()

    def update_session_operator_state(self, session_id: int, operator_state: Optional[str]) -> None:
        """Обновляет состояние оператора для одной сессии."""
        cursor = self.conn.cursor()
        cursor.execute(
            "UPDATE sessions SET operator_state = ? WHERE session_id = ?",
            (operator_state, session_id),
        )
        self.conn.commit()
    
    def export_to_csv(self, filepath: str):
        """Экспортирует все сессии в CSV."""
        cursor = self.conn.cursor()
        cursor.execute("""
            SELECT 
                u.name, s.difficulty_level, s.start_time, s.duration_ms,
                s.rdo_accuracy, s.rdo_avg_response_time_ms,
                s.reaction_accuracy, s.reaction_avg_response_time_ms,
                s.operator_state
            FROM sessions s
            JOIN users u ON s.user_id = u.user_id
            ORDER BY s.start_time DESC
        """)
        
        rows = cursor.fetchall()
        
        import csv
        with open(filepath, 'w', newline='', encoding='utf-8') as f:
            writer = csv.writer(f)
            writer.writerow([
                'Участник', 'Уровень', 'Время начала', 'Длительность (мс)',
                'РДО точность', 'РДО время (мс)',
                'Реакция точность', 'Реакция время (мс)',
                'Состояние'
            ])
            
            for row in rows:
                writer.writerow([
                    row['name'],
                    row['difficulty_level'],
                    row['start_time'],
                    row['duration_ms'],
                    f"{row['rdo_accuracy']*100:.1f}%",
                    f"{row['rdo_avg_response_time_ms']:.0f}",
                    f"{row['reaction_accuracy']*100:.1f}%",
                    f"{row['reaction_avg_response_time_ms']:.0f}",
                    row['operator_state'] or '',
                ])

    def clear_leaderboard_data(self) -> None:
        """Очищает данные лидерборда.

        Лидерборд строится из таблицы sessions, а также связанных events.
        Пользователей (users) не удаляем.
        """
        cursor = self.conn.cursor()
        cursor.execute("DELETE FROM events")
        cursor.execute("DELETE FROM sessions")
        self.conn.commit()
