"""
Logger — Railway va lokal muhit uchun moslashtirilgan.
Railway da fayl yozish imkoni bo'lmasa faqat stdout ga yozadi.
"""
import logging
import os
from logging.handlers import RotatingFileHandler


def setup_logger(name: str = "bot") -> logging.Logger:
    logger = logging.getLogger(name)
    logger.setLevel(logging.INFO)
    if logger.handlers:
        return logger

    fmt = logging.Formatter(
        "%(asctime)s | %(levelname)-8s | %(name)s | %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )

    # Stdout handler — Railway logs uchun (har doim)
    ch = logging.StreamHandler()
    ch.setFormatter(fmt)
    logger.addHandler(ch)

    # File handler — lokal development uchun (xatolik bo'lsa o'tkazib yuboradi)
    try:
        log_dir = os.environ.get("LOG_DIR", "logs")
        os.makedirs(log_dir, exist_ok=True)
        log_path = os.path.join(log_dir, "bot.log")
        fh = RotatingFileHandler(
            log_path,
            maxBytes=5 * 1024 * 1024,
            backupCount=3,
            encoding="utf-8",
        )
        fh.setFormatter(fmt)
        logger.addHandler(fh)
    except (OSError, PermissionError):
        # Railway read-only filesystem yoki permission yo'q — skip
        pass

    return logger


logger = setup_logger("bot")
