import sys
from PyQt6.QtWidgets import (QMainWindow, QTabWidget, QMessageBox,
                              QStatusBar, QMenuBar, QMenu)
from PyQt6.QtCore import Qt
from PyQt6.QtGui import QAction

from app.gui.dashboard import DashboardTab
from app.gui.criteria_tab import CriteriaTab
from app.gui.resume_tab import ResumeTab
from app.gui.jobs_tab import JobsTab
from app.gui.apply_tab import ApplyTab
from app.gui.logs_tab import LogsTab

from app.core.application_engine import ApplicationEngine
from app.models import database as db


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Job Auto-Apply")
        self.setMinimumSize(1200, 800)

        # Init database
        db.init_db()

        # Application engine (shared across tabs)
        self.engine = ApplicationEngine()

        # Build UI
        self._create_menu_bar()
        self._create_tabs()
        self._create_status_bar()

        # Connect cross-tab signals
        self._connect_signals()

    def _create_menu_bar(self):
        menubar = self.menuBar()
        file_menu = menubar.addMenu("&File")
        exit_action = QAction("E&xit", self)
        exit_action.setShortcut("Ctrl+Q")
        exit_action.triggered.connect(self.close)
        file_menu.addAction(exit_action)

        help_menu = menubar.addMenu("&Help")
        about_action = QAction("&About", self)
        about_action.triggered.connect(self._show_about)
        help_menu.addAction(about_action)

    def _create_tabs(self):
        self.tab_widget = QTabWidget()
        self.dashboard_tab = DashboardTab()
        self.criteria_tab = CriteriaTab()
        self.resume_tab = ResumeTab()
        self.jobs_tab = JobsTab()
        self.apply_tab = ApplyTab(self.engine)
        self.logs_tab = LogsTab()

        self.tab_widget.addTab(self.dashboard_tab, "Dashboard")
        self.tab_widget.addTab(self.criteria_tab, "Search Criteria")
        self.tab_widget.addTab(self.resume_tab, "Resume")
        self.tab_widget.addTab(self.jobs_tab, "Jobs")
        self.tab_widget.addTab(self.apply_tab, "Apply")
        self.tab_widget.addTab(self.logs_tab, "Logs")

        self.setCentralWidget(self.tab_widget)

    def _create_status_bar(self):
        self.status_bar = QStatusBar()
        self.setStatusBar(self.status_bar)
        self.status_bar.showMessage("Ready")

    def _connect_signals(self):
        self.dashboard_tab.open_resume_tab.connect(
            lambda: self.tab_widget.setCurrentWidget(self.resume_tab)
        )
        self.dashboard_tab.open_search_tab.connect(
            lambda: self.tab_widget.setCurrentWidget(self.criteria_tab)
        )
        self.criteria_tab.jobs_found.connect(self._on_jobs_found)
        self.jobs_tab.jobs_selected.connect(self._on_jobs_selected)
        self.apply_tab.apply_completed.connect(self._on_apply_completed)
        self.engine.status_changed.connect(self.status_bar.showMessage)

    def _on_jobs_found(self, jobs, criteria_id):
        self.jobs_tab.load_jobs(jobs, criteria_id)
        self.tab_widget.setCurrentWidget(self.jobs_tab)
        self.status_bar.showMessage(f"Found {len(jobs)} jobs")

    def _on_jobs_selected(self, selected_jobs):
        self.apply_tab.set_jobs(selected_jobs)
        self.tab_widget.setCurrentWidget(self.apply_tab)

    def _on_apply_completed(self):
        self.logs_tab.refresh_logs()

    def _show_about(self):
        QMessageBox.about(self, "About Job Auto-Apply",
            "Job Auto-Apply v2.0\n\n"
            "Search and apply to jobs across LinkedIn, Indeed, and ZipRecruiter.\n"
            "Applications use a visible browser so you can sign in when needed.\n\n"
            "Built with Python, PyQt6, and Playwright.")
