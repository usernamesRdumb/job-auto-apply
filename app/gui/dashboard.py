from PyQt6.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QLabel,
                              QGroupBox, QGridLayout, QPushButton)
from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtGui import QFont

from app.models import database as db


class DashboardTab(QWidget):
    open_resume_tab = pyqtSignal()
    open_search_tab = pyqtSignal()

    def __init__(self):
        super().__init__()
        layout = QVBoxLayout()

        header = QLabel("Job Auto-Apply Dashboard")
        header.setFont(QFont("Segoe UI", 18, QFont.Weight.Bold))
        header.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(header)

        subtitle = QLabel("Search, match, and apply to jobs automatically")
        subtitle.setAlignment(Qt.AlignmentFlag.AlignCenter)
        subtitle.setStyleSheet("color: #666; margin-bottom: 20px;")
        layout.addWidget(subtitle)

        stats_group = QGroupBox("Application Statistics")
        stats_grid = QGridLayout()

        self.total_label = QLabel("Total Applications: 0")
        self.success_label = QLabel("Successful: 0")
        self.failed_label = QLabel("Failed: 0")
        self.skipped_label = QLabel("Skipped: 0")

        for i, lbl in enumerate([self.total_label, self.success_label, self.failed_label, self.skipped_label]):
            lbl.setFont(QFont("Segoe UI", 12))
            lbl.setStyleSheet("padding: 10px;")
            stats_grid.addWidget(lbl, 0, i)

        stats_group.setLayout(stats_grid)
        layout.addWidget(stats_group)

        actions_group = QGroupBox("Quick Actions")
        actions_layout = QHBoxLayout()

        upload_btn = QPushButton("Upload Resume")
        upload_btn.clicked.connect(self.open_resume_tab.emit)
        search_btn = QPushButton("Search Jobs")
        search_btn.clicked.connect(self.open_search_tab.emit)

        actions_layout.addWidget(upload_btn)
        actions_layout.addWidget(search_btn)
        actions_layout.addStretch()

        actions_group.setLayout(actions_layout)
        layout.addWidget(actions_group)

        layout.addStretch()
        self.setLayout(layout)

    def refresh_stats(self):
        stats = db.get_application_stats()
        self.total_label.setText(f"Total Applications: {stats.get('total', 0)}")
        self.success_label.setText(f"Successful: {stats.get('success', 0)}")
        self.failed_label.setText(f"Failed: {stats.get('failed', 0)}")
        self.skipped_label.setText(f"Skipped: {stats.get('skipped', 0)}")
