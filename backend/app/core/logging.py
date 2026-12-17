"""Structured console and rotating file logging setup."""

import logging
from logging.handlers import RotatingFileHandler
from pathlib import Path


def configure_logging(log_level: str, logs_dir: Path) -> logging.Logger:
    """Configure root and application loggers with console and rotating file output."""
    logs_dir.mkdir(parents=True, exist_ok=True)
    log_file = logs_dir / "iankhim_ultra.log"

    formatter = logging.Formatter(
        fmt="%(asctime)s | %(levelname)-8s | %(name)s | %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )

    root_logger = logging.getLogger()
    root_logger.setLevel(getattr(logging, log_level.upper(), logging.INFO))

    # Avoid duplicate handlers across reloads or test runs.
    root_logger.handlers.clear()

    console_handler = logging.StreamHandler()
    console_handler.setFormatter(formatter)
    root_logger.addHandler(console_handler)

    file_handler = RotatingFileHandler(
        log_file,
        maxBytes=2 * 1024 * 1024,
        backupCount=3,
        encoding="utf-8",
    )
    file_handler.setFormatter(formatter)
    root_logger.addHandler(file_handler)

    app_logger = logging.getLogger("iankhim_ultra")
    app_logger.info("Logging initialized (level=%s, file=%s)", log_level, log_file)
    return app_logger
