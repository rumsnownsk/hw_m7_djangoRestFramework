import logging
from pathlib import Path

# from config.settings import BASE_DIR
from django.conf import settings


def custom_logger(name: str, filename: str, level=logging.INFO) -> logging.Logger:
    """Возвращает логгер, который пишет и в консоль, и в указанный файл."""
    logger = logging.getLogger(name)

    if logger.handlers:          # уже настроен — не дублируем (важно при autoreload!)
        return logger

    log_path = settings.BASE_DIR / "logs" / filename

    logger.setLevel(level)

    formatter = logging.Formatter(
        "%(asctime)s [%(levelname)s] %(name)s: %(message)s"
    )

    file_handler = logging.FileHandler(log_path, encoding="utf-8")
    file_handler.setFormatter(formatter)
    logger.addHandler(file_handler)

    console = logging.StreamHandler()
    console.setFormatter(formatter)
    logger.addHandler(console)

    return logger