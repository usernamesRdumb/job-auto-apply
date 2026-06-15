from PyQt6.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QLabel,
                              QTableWidget, QTableWidgetItem, QPushButton,
                              QHeaderView, QComboBox, QLineEdit, QGroupBox,
                              QCheckBox, QSplitter, QTextEdit)
from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtGui import QFont, QColor, QBrush

from app.models import database as db
from app.utils.logger import AppLogger


class JobsTab(QWidget):
    jobs_selected = pyqtSignal(list)

    def __init__(self):
        super().__init__()
        self.jobs = []
        self.criteria_id = None
        self.logger = AppLogger.get_instance()
        self._build_ui()

    def _build_ui(self):
        layout = QVBoxLayout()

        header = QLabel("Found Jobs")
        header.setFont(QFont("Segoe UI", 16, QFont.Weight.Bold))
        layout.addWidget(header)

        filter_layout = QHBoxLayout()
        self.filter_status = QComboBox()
        self.filter_status.addItems(["All", "New", "Reviewed", "Applied", "Skipped", "Failed"])
        self.filter_status.currentTextChanged.connect(self._apply_filter)
        filter_layout.addWidget(QLabel("Status:"))
        filter_layout.addWidget(self.filter_status)

        self.search_input = QLineEdit()
        self.search_input.setPlaceholderText("Search jobs...")
        self.search_input.textChanged.connect(self._apply_filter)
        filter_layout.addWidget(self.search_input)

        self.min_score_combo = QComboBox()
        self.min_score_combo.addItems(["Any score", "50%+", "60%+", "70%+", "80%+", "90%+"])
        self.min_score_combo.currentTextChanged.connect(self._apply_filter)
        filter_layout.addWidget(QLabel("Min Match:"))
        filter_layout.addWidget(self.min_score_combo)

        layout.addLayout(filter_layout)

        self.table = QTableWidget()
        self.table.setColumnCount(8)
        self.table.setHorizontalHeaderLabels([
            "Match", "Platform", "Title", "Company", "Location",
            "Salary", "Posted", "Status"
        ])
        self.table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.table.setSelectionMode(QTableWidget.SelectionMode.MultiSelection)
        self.table.setAlternatingRowColors(True)
        self.table.horizontalHeader().setStretchLastSection(True)
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.table.setSortingEnabled(True)
        self.table.itemSelectionChanged.connect(self._on_selection_changed)

        layout.addWidget(self.table)

        self.preview_text = QTextEdit()
        self.preview_text.setReadOnly(True)
        self.preview_text.setMaximumHeight(150)
        self.preview_text.setPlaceholderText("Click a job to see description...")
        layout.addWidget(self.preview_text)

        self.table.itemClicked.connect(self._show_preview)

        btn_layout = QHBoxLayout()
        self.apply_btn = QPushButton("Apply to Selected")
        self.apply_btn.clicked.connect(self._send_selected)
        self.apply_btn.setEnabled(False)
        btn_layout.addWidget(self.apply_btn)

        self.refresh_btn = QPushButton("Refresh")
        self.refresh_btn.clicked.connect(self._refresh_from_db)
        btn_layout.addWidget(self.refresh_btn)
        btn_layout.addStretch()

        layout.addLayout(btn_layout)
        self.setLayout(layout)

    def load_jobs(self, jobs: list, criteria_id: int):
        self.jobs = jobs
        self.criteria_id = criteria_id
        self._populate_table(jobs)
        self.logger.info(f"Loaded {len(jobs)} jobs in Jobs tab")

    def _populate_table(self, jobs: list):
        self.table.setRowCount(len(jobs))

        for row, job in enumerate(jobs):
            score = job.get("match_score", 0) * 100
            score_item = QTableWidgetItem(f"{score:.0f}%")
            # Store the full job dict in the score item so _show_preview can
            # retrieve the correct job regardless of any active filter.
            score_item.setData(Qt.ItemDataRole.UserRole, job)

            if score >= 70:
                score_item.setForeground(QBrush(QColor("#2e7d32")))
            elif score >= 40:
                score_item.setForeground(QBrush(QColor("#f57f17")))
            else:
                score_item.setForeground(QBrush(QColor("#c62828")))

            self.table.setItem(row, 0, score_item)
            self.table.setItem(row, 1, QTableWidgetItem(job.get("platform", "")))
            self.table.setItem(row, 2, QTableWidgetItem(job.get("title", "")))
            self.table.setItem(row, 3, QTableWidgetItem(job.get("company", "")))
            self.table.setItem(row, 4, QTableWidgetItem(job.get("location", "")))
            self.table.setItem(row, 5, QTableWidgetItem(job.get("salary", "")))
            self.table.setItem(row, 6, QTableWidgetItem(job.get("posted_date", "")))
            self.table.setItem(row, 7, QTableWidgetItem(job.get("status", "new")))

    def _show_preview(self, item):
        row = item.row()
        # Retrieve the job dict stored directly in the score cell (column 0),
        # so the preview is always correct even after filtering.
        score_item = self.table.item(row, 0)
        job = score_item.data(Qt.ItemDataRole.UserRole) if score_item else None
        if not job:
            return
        desc = job.get("description", "")
        salary = job.get("salary") or "Not listed"
        preview = f"<b>{job.get('title', '')}</b> at <b>{job.get('company', '')}</b>\n"
        preview += f"Location: {job.get('location', 'N/A')}\n"
        preview += f"Salary: {salary}\n"
        preview += f"Platform: {job.get('platform', '')} | Posted: {job.get('posted_date', '')}\n\n"
        preview += f"{desc[:2000]}..." if len(desc) > 2000 else desc
        self.preview_text.setHtml(preview.replace("\n", "<br>"))

    def _on_selection_changed(self):
        selected = len(self.table.selectedItems()) > 0
        self.apply_btn.setEnabled(selected)

    def _send_selected(self):
        rows = set()
        for item in self.table.selectedItems():
            rows.add(item.row())

        selected_jobs = []
        for r in sorted(rows):
            score_item = self.table.item(r, 0)
            if score_item:
                job = score_item.data(Qt.ItemDataRole.UserRole)
                if job:
                    selected_jobs.append(job)

        if selected_jobs:
            self.jobs_selected.emit(selected_jobs)

    def _apply_filter(self):
        status_filter = self.filter_status.currentText().lower()
        search_text = self.search_input.text().lower()
        score_text = self.min_score_combo.currentText()

        min_score = 0
        if score_text.startswith("50"):
            min_score = 0.5
        elif score_text.startswith("60"):
            min_score = 0.6
        elif score_text.startswith("70"):
            min_score = 0.7
        elif score_text.startswith("80"):
            min_score = 0.8
        elif score_text.startswith("90"):
            min_score = 0.9

        filtered = []
        for job in self.jobs:
            if status_filter != "all" and job.get("status", "new") != status_filter:
                continue
            if search_text and search_text not in job.get("title", "").lower() and search_text not in job.get("company", "").lower():
                continue
            if job.get("match_score", 0) < min_score:
                continue
            filtered.append(job)

        self._populate_table(filtered)

    def _refresh_from_db(self):
        if self.criteria_id:
            self.jobs = db.get_jobs_by_criteria(self.criteria_id)
            self._populate_table(self.jobs)
