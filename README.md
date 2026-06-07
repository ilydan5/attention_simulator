В данном репозитории представлен исходный код ВКР Ильина Д.А. по теме "Методика для проведения предсменного контроля у операторов на основе биометрических показателей".

## Структура проекта

- `bioradio/` — примеры исходных CSV файлов, полученных с BioRadio (несколько участников).
- `data/` — сгенерированные/объединённые датасеты и база данных:
	- `data/dataset_all_participants.csv` — объединённый датасет биометрических признаков;
	- `data/leaderboard_state_label.csv` — объединённый датасет поведенческих метрик.
    - `data/means_by_user_state_test.csv` — метка для обучения.
- `model/` — ноутбук/скрипты для обучения модели (`attention_prediction_model.ipynb`).
- `preprocessing/` — ноутбуки для очистки и извлечения признаков (`bioradio_processing_only.ipynb`).
- `src/` — исходный код приложения:
	- `src/core/` — ядро приложения и обработка событий (`event_bus.py`, `input_handler.py`).
	- `src/database/` — менеджер БД и интерфейсы (`db_manager.py`).
	- `src/models/` — модели данных и задачи (`data_models.py`, `game_session.py`, `rdo_task.py`, `reaction_task.py`).
	- `src/resources/` — вспомогательные ресурсы.
	- `src/ui/` — экраны и окна интерфейса (`screens.py`).
	- `src/utils/` — утилиты и конфигурация (`config.py`, `logger.py`, `statistics.py`).





