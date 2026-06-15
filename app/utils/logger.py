import os
import logging
from logging.handlers import RotatingFileHandler

import app.models.database as db


class AppLogger:
    LOG_DIR = None
    _instance = None

    @staticmethod
    def get_instance() -> "AppLogger":
        if AppLogger._instance is None:
            AppLogger._instance = AppLogger()
        return AppLogger._instance

    def __init__(self):
        if AppLogger._instance is not None:
            raise RuntimeError("Use AppLogger.get_instance() instead")
        from app.utils.paths import data_dir
        self.LOG_DIR = data_dir()
        log_path = os.path.join(self.LOG_DIR, "app.log")
        handler = RotatingFileHandler(log_path, maxBytes=5 * 1024 * 1024, backupCount=3, encoding="utf-8")
        formatter = logging.Formatter("[%(asctime)s] %(levelname)s: %(message)s", datefmt="%Y-%m-%d %H:%M:%S")
        handler.setFormatter(formatter)
        self._logger = logging.getLogger("AppLogger")
        self._logger.setLevel(logging.DEBUG)
        self._logger.addHandler(handler)
        self._logger.propagate = False

    def info(self, message: str) -> None:
        self._logger.info(message)

    def warning(self, message: str) -> None:
        self._logger.warning(message)

    def error(self, message: str) -> None:
        self._logger.error(message)

    def debug(self, message: str) -> None:
        self._logger.debug(message)

    def log_application(self, job_id: int, platform: str, job_title: str, company: str, status: str, error_message: str = None) -> None:
        msg = f"[APPLICATION] job_id={job_id} platform={platform} title={job_title} company={company} status={status}"
        if error_message:
            msg += f" error={error_message}"
        self._logger.info(msg)
        db.log_application({
            "job_id": job_id,
            "platform": platform,
            "job_title": job_title,
            "company": company,
            "status": status,
            "error_message": error_message,
        })

    def get_recent_logs(self, limit: int = 50) -> list[dict]:
        return db.get_application_log(limit=limit)
