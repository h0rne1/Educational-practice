"""
logger_config.py — настройка логирования для проекта delivery_system
"""
import logging
import os
from logging.handlers import RotatingFileHandler

LOG_DIR = os.path.join(os.path.dirname(__file__), "logs")
LOG_FILE = os.path.join(LOG_DIR, "delivery.log")


def setup_logger(name: str = "delivery", level: int = logging.INFO) -> logging.Logger:
    """
    Возвращает настроенный логгер с выводом в файл и консоль.
    """
    os.makedirs(LOG_DIR, exist_ok=True)

    logger = logging.getLogger(name)
    if logger.handlers:          # уже настроен — не дублируем хендлеры
        return logger

    logger.setLevel(level)
    fmt = logging.Formatter(
        "%(asctime)s [%(levelname)s] %(name)s: %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )

    # файловый хендлер с ротацией (5 МБ × 3 файла)
    fh = RotatingFileHandler(LOG_FILE, maxBytes=5 * 1024 * 1024, backupCount=3,
                             encoding="utf-8")
    fh.setFormatter(fmt)
    fh.setLevel(logging.DEBUG)

    # консольный хендлер
    ch = logging.StreamHandler()
    ch.setFormatter(fmt)
    ch.setLevel(logging.WARNING)

    logger.addHandler(fh)
    logger.addHandler(ch)
    return logger
