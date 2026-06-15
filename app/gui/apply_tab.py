from PyQt6.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QLabel,
                              QPushButton, QGroupBox, QTextEdit, QProgressBar,
                              QMessageBox, QComboBox)
from PyQt6.QtCore import Qt, pyqtSignal, QThread
from PyQt6.QtGui import QFont

import asyncio
from app.models import database as db
from app.utils.logger import AppLogger


class AsyncWorker(QThread):
    finished = pyqtSignal()

    def __init__(self, coro):
        super().__init__()
        self.coro = coro

    def run(self):
        asyncio.run(self.coro)


class ApplyTab(QWidget):
    apply_completed = pyqtSignal()

    def __init__(self, engine):
        super().__init__()
        self.engine = engine
        self.jobs = []
        self.current_job_index = 0
        self.results = []
        self.logger = AppLogger.get_instance()
        self._worker = None
        self._build_ui()
        self._connect_engine()

    def _build_ui(self):
        layout = QVBoxLayout()

        header = QLabel("Supervised Job Application")
        header.setFont(QFont("Segoe UI", 16, QFont.Weight.Bold))
        layout.addWidget(header)

        login_group = QGroupBox("Account login (required for most applications)")
        login_layout = QVBoxLayout()

        login_help = QLabel(
            "Applications open in a real Chrome window (not headless). "
            "Log in with Google or email when prompted, then click "
            "\"I've Logged In\". Your login is saved for future sessions."
        )
        login_help.setWordWrap(True)
        login_help.setStyleSheet("color: #444;")
        login_layout.addWidget(login_help)

        login_btn_row = QHBoxLayout()
        self.platform_combo = QComboBox()
        self.platform_combo.addItems([
            "All platforms (open browser)",
            "Indeed",
            "LinkedIn",
            "ZipRecruiter",
        ])
        login_btn_row.addWidget(self.platform_combo)

        self.open_login_btn = QPushButton("Open Browser to Log In")
        self.open_login_btn.clicked.connect(self._open_login_browser)
        login_btn_row.addWidget(self.open_login_btn)

        self.login_done_btn = QPushButton("I've Logged In")
        self.login_done_btn.clicked.connect(self._login_complete)
        self.login_done_btn.setEnabled(False)
        self.login_done_btn.setStyleSheet(
            "background-color: #1565c0; color: white; padding: 8px 16px;"
            " border-radius: 4px;"
        )
        login_btn_row.addWidget(self.login_done_btn)
        login_btn_row.addStretch()
        login_layout.addLayout(login_btn_row)
        login_group.setLayout(login_layout)
        layout.addWidget(login_group)

        self.status_label = QLabel("Ready. Select jobs from the Jobs tab to begin.")
        self.status_label.setStyleSheet("padding: 8px; background: #e3f2fd; border-radius: 4px;")
        layout.addWidget(self.status_label)

        self.progress_bar = QProgressBar()
        self.progress_bar.setVisible(False)
        layout.addWidget(self.progress_bar)

        job_group = QGroupBox("Current Job")
        job_layout = QVBoxLayout()

        self.job_title_label = QLabel("No job selected")
        self.job_title_label.setFont(QFont("Segoe UI", 12, QFont.Weight.Bold))
        job_layout.addWidget(self.job_title_label)

        self.job_info_label = QLabel("")
        job_layout.addWidget(self.job_info_label)

        self.job_description = QTextEdit()
        self.job_description.setReadOnly(True)
        self.job_description.setMaximumHeight(250)
        self.job_description.setPlaceholderText("Job description will appear here...")
        job_layout.addWidget(self.job_description)

        job_group.setLayout(job_layout)
        layout.addWidget(job_group)

        btn_layout = QHBoxLayout()

        self.confirm_btn = QPushButton("✅ Confirm & Apply")
        self.confirm_btn.clicked.connect(self._confirm)
        self.confirm_btn.setEnabled(False)
        self.confirm_btn.setStyleSheet(
            "background-color: #2e7d32; color: white; padding: 10px 20px;"
            " font-size: 14px; border-radius: 4px;"
        )
        btn_layout.addWidget(self.confirm_btn)

        self.skip_btn = QPushButton("⏭ Skip Job")
        self.skip_btn.clicked.connect(self._skip)
        self.skip_btn.setEnabled(False)
        self.skip_btn.setStyleSheet(
            "background-color: #f57f17; color: white; padding: 10px 20px;"
            " font-size: 14px; border-radius: 4px;"
        )
        btn_layout.addWidget(self.skip_btn)

        self.stop_btn = QPushButton("⏹ Stop")
        self.stop_btn.clicked.connect(self._stop)
        self.stop_btn.setEnabled(False)
        self.stop_btn.setStyleSheet(
            "background-color: #c62828; color: white; padding: 10px 20px;"
            " font-size: 14px; border-radius: 4px;"
        )
        btn_layout.addWidget(self.stop_btn)

        btn_layout.addStretch()
        layout.addLayout(btn_layout)

        self.results_text = QTextEdit()
        self.results_text.setReadOnly(True)
        self.results_text.setMaximumHeight(150)
        self.results_text.setPlaceholderText("Application results will appear here...")
        layout.addWidget(self.results_text)

        layout.addStretch()
        self.setLayout(layout)

    def _connect_engine(self):
        self.engine.status_changed.connect(self._on_status)
        self.engine.job_started.connect(self._on_job_started)
        self.engine.job_completed.connect(self._on_job_completed)
        self.engine.progress_updated.connect(self._on_progress)
        self.engine.awaiting_user.connect(self._on_awaiting_user)
        self.engine.login_required.connect(self._on_login_required)
        self.engine.error_occurred.connect(self._on_error)

    def set_jobs(self, jobs: list[dict]):
        self.jobs = jobs
        self.current_job_index = 0
        self.results = []
        self.status_label.setText(f"Ready to apply to {len(jobs)} jobs.")

        resume = db.get_latest_resume()
        if resume:
            self.engine.set_resume_data(resume)
        else:
            QMessageBox.warning(self, "No Resume",
                "No resume data found. Please upload your resume first.")
            return

        self._start_apply()

    def _start_apply(self):
        self.confirm_btn.setEnabled(False)
        self.skip_btn.setEnabled(False)
        self.stop_btn.setEnabled(True)
        self.progress_bar.setVisible(True)
        self.progress_bar.setMaximum(len(self.jobs))
        self.progress_bar.setValue(0)
        self.results_text.clear()

        self._run_async(self.engine.apply_to_jobs(self.jobs))

    def _run_async(self, coro):
        self._worker = AsyncWorker(coro)
        self._worker.finished.connect(self._on_all_done)
        self._worker.start()

    def _on_status(self, message: str):
        self.status_label.setText(message)

    def _on_job_started(self, job: dict):
        self.job_title_label.setText(f"{job.get('title', '')} at {job.get('company', '')}")
        info = f"Platform: {job.get('platform', '')} | "
        info += f"Location: {job.get('location', 'N/A')} | "
        info += f"Salary: {job.get('salary', 'Not listed')}"
        self.job_info_label.setText(info)

        desc = job.get('description', '')
        self.job_description.setText(desc[:3000] if len(desc) > 3000 else desc)

    def _on_job_completed(self, result: dict):
        self.results.append(result)
        status = result.get('status', 'unknown')
        msg = f"{result.get('job_title', '')} @ {result.get('company', '')}: {status}"
        if result.get('error_message'):
            msg += f" - {result['error_message']}"
        self.results_text.append(msg)

        if status == 'success':
            self.logger.info(f"Applied: {result.get('job_title')} @ {result.get('company')}")
        else:
            self.logger.warning(f"Job {status}: {result.get('job_title')} @ {result.get('company')}")

    def _on_progress(self, current: int, total: int):
        self.progress_bar.setValue(current)

    def _on_awaiting_user(self, job: dict):
        self.login_done_btn.setEnabled(False)
        self.confirm_btn.setEnabled(True)
        self.skip_btn.setEnabled(True)
        self.status_label.setText("Review the form in the browser, then confirm or skip.")

    def _on_login_required(self, job: dict):
        platform = job.get("login_platform", "this site")
        self.login_done_btn.setEnabled(True)
        self.confirm_btn.setEnabled(False)
        self.skip_btn.setEnabled(True)
        self.status_label.setText(
            f"Sign in required on {platform}. Use the Chrome window to log in "
            f"(Google sign-in works), then click \"I've Logged In\"."
        )
        self.logger.info(f"Login required for {job.get('title')} ({platform})")

    def _open_login_browser(self):
        selection = self.platform_combo.currentText()
        platform_map = {
            "Indeed": "indeed",
            "LinkedIn": "linkedin",
            "ZipRecruiter": "ziprecruiter",
        }
        platform = platform_map.get(selection, "")
        self.login_done_btn.setEnabled(True)
        self.open_login_btn.setEnabled(False)
        self._worker = AsyncWorker(self.engine.open_login_browser(platform))
        self._worker.finished.connect(lambda: self.open_login_btn.setEnabled(True))
        self._worker.start()

    def _login_complete(self):
        self.engine.login_complete()
        self.login_done_btn.setEnabled(False)
        self.open_login_btn.setEnabled(True)
        self.status_label.setText("Login saved. You can start applying to jobs.")
        self.logger.info("User confirmed login complete")

    def _on_error(self, error: str):
        self.results_text.append(f"ERROR: {error}")
        self.logger.error(f"Engine error: {error}")

    def _confirm(self):
        self.confirm_btn.setEnabled(False)
        self.skip_btn.setEnabled(False)
        self.engine.confirm_apply()
        self.logger.info("User confirmed application")

    def _skip(self):
        self.confirm_btn.setEnabled(False)
        self.skip_btn.setEnabled(False)
        on_login = "Sign in required" in self.status_label.text()
        self.login_done_btn.setEnabled(False)
        if on_login:
            self.engine.skip_login()
        else:
            self.engine.skip_job()
        self.logger.info("User skipped application")

    def _stop(self):
        self.engine.stop()
        self.confirm_btn.setEnabled(False)
        self.skip_btn.setEnabled(False)
        self.stop_btn.setEnabled(False)
        self.status_label.setText("Application process stopped.")
        self.apply_completed.emit()

    def _on_all_done(self):
        self.confirm_btn.setEnabled(False)
        self.skip_btn.setEnabled(False)
        self.login_done_btn.setEnabled(False)
        self.open_login_btn.setEnabled(True)
        self.stop_btn.setEnabled(False)
        self.progress_bar.setVisible(False)
        self.job_title_label.setText("All jobs processed")
        self.status_label.setText("Application process completed.")
        self.apply_completed.emit()
