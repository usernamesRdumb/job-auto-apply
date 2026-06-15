from PyQt6.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QLabel,
                              QLineEdit, QComboBox, QCheckBox, QPushButton,
                              QGroupBox, QFormLayout, QListWidget, QMessageBox,
                              QProgressBar, QTextEdit)
from PyQt6.QtCore import pyqtSignal, Qt, QThread
from PyQt6.QtGui import QFont

from app.models import database as db
from app.core.linkedin_scraper import LinkedInScraper
from app.core.indeed_scraper import IndeedScraper
from app.core.ziprecruiter_scraper import ZipRecruiterScraper
from app.core.matcher import match_job
from app.utils.logger import AppLogger

import asyncio
import json


class SearchWorker(QThread):
    finished = pyqtSignal(list, int)
    error = pyqtSignal(str)
    progress = pyqtSignal(str)

    def __init__(self, criteria_data: dict):
        super().__init__()
        self.criteria_data = criteria_data

    def run(self):
        try:
            loop = asyncio.new_event_loop()
            asyncio.set_event_loop(loop)
            jobs, criteria_id = loop.run_until_complete(self._search())
            loop.close()
            self.finished.emit(jobs, criteria_id)
        except Exception as e:
            self.error.emit(str(e))

    async def _search(self):
        criteria = self.criteria_data
        keywords = criteria.get("keywords", "")
        location = criteria.get("location", "")
        remote_only = criteria.get("remote_only", False)
        date_posted = criteria.get("date_posted", "")
        platforms_str = criteria.get("platforms", "linkedin,indeed,ziprecruiter")

        criteria_id = db.save_criteria(criteria)

        platforms = [p.strip().lower() for p in platforms_str.split(",") if p.strip()]
        all_jobs = []

        scraper_classes = {
            "indeed": IndeedScraper,
            "linkedin": LinkedInScraper,
            "ziprecruiter": ZipRecruiterScraper,
        }
        scrapers = [
            scraper_classes[name](headless=False)
            for name in platforms
            if name in scraper_classes
        ]

        if not scrapers:
            raise ValueError(
                "No supported platforms selected. Choose indeed, linkedin, or ziprecruiter."
            )

        resume = db.get_latest_resume()
        skills = resume.get("skills", []) if resume else []

        for scraper in scrapers:
            try:
                self.progress.emit(f"Searching {scraper.PLATFORM_NAME}...")
                listings = await scraper.search(keywords, location, remote_only, date_posted)

                for listing in listings:
                    score = match_job(skills, listing.description, listing.title)
                    listing.match_score = score
                    listing.status = "new"

                    job_dict = listing.to_dict()
                    job_dict["search_criteria_id"] = criteria_id
                    all_jobs.append(job_dict)

                self.progress.emit(f"Found {len(listings)} jobs on {scraper.PLATFORM_NAME}")
            except Exception as e:
                self.progress.emit(f"Error searching {scraper.PLATFORM_NAME}: {e}")
            finally:
                await scraper.close()

        if all_jobs:
            db.save_jobs_batch(all_jobs)

        return all_jobs, criteria_id


class CriteriaTab(QWidget):
    jobs_found = pyqtSignal(list, int)

    def __init__(self):
        super().__init__()
        self.worker = None
        self.logger = AppLogger.get_instance()
        self._build_ui()

    def _build_ui(self):
        layout = QVBoxLayout()

        header = QLabel("Job Search Criteria")
        header.setFont(QFont("Segoe UI", 16, QFont.Weight.Bold))
        layout.addWidget(header)

        form_group = QGroupBox("Search Settings")
        form_layout = QFormLayout()

        self.keywords_input = QLineEdit()
        self.keywords_input.setPlaceholderText("e.g., Software Engineer, Data Scientist")
        form_layout.addRow("Keywords:", self.keywords_input)

        self.location_input = QLineEdit()
        self.location_input.setPlaceholderText("e.g., New York, NY or Remote")
        form_layout.addRow("Location:", self.location_input)

        self.remote_check = QCheckBox("Remote only")
        form_layout.addRow("", self.remote_check)

        self.date_combo = QComboBox()
        self.date_combo.addItems(["Any time", "Past 24 hours", "Past 3 days", "Past 7 days", "Past 30 days"])
        self.date_combo.setCurrentIndex(0)
        form_layout.addRow("Date Posted:", self.date_combo)

        self.platforms_list = QListWidget()
        self.platforms_list.setSelectionMode(
            self.platforms_list.SelectionMode.MultiSelection
        )
        platforms = ["linkedin", "indeed", "ziprecruiter"]
        for p in platforms:
            self.platforms_list.addItem(p)
        for i in range(self.platforms_list.count()):
            self.platforms_list.item(i).setSelected(True)
        form_layout.addRow("Platforms:", self.platforms_list)

        form_group.setLayout(form_layout)
        layout.addWidget(form_group)

        btn_layout = QHBoxLayout()
        self.search_btn = QPushButton("Search Jobs")
        self.search_btn.clicked.connect(self.start_search)
        btn_layout.addWidget(self.search_btn)

        self.clear_btn = QPushButton("Clear")
        self.clear_btn.clicked.connect(self.clear_form)
        btn_layout.addWidget(self.clear_btn)
        btn_layout.addStretch()
        layout.addLayout(btn_layout)

        self.progress_bar = QProgressBar()
        self.progress_bar.setVisible(False)
        layout.addWidget(self.progress_bar)

        self.status_text = QTextEdit()
        self.status_text.setReadOnly(True)
        self.status_text.setMaximumHeight(120)
        self.status_text.setVisible(False)
        layout.addWidget(self.status_text)

        layout.addStretch()
        self.setLayout(layout)

    def start_search(self):
        keywords = self.keywords_input.text().strip()
        if not keywords:
            QMessageBox.warning(self, "Missing Keywords", "Please enter job search keywords.")
            return

        location = self.location_input.text().strip()
        remote_only = self.remote_check.isChecked()

        date_map = {
            "Any time": "",
            "Past 24 hours": "24h",
            "Past 3 days": "3d",
            "Past 7 days": "7d",
            "Past 30 days": "30d",
        }
        date_posted = date_map.get(self.date_combo.currentText(), "")

        platforms = [item.text() for item in self.platforms_list.selectedItems()]
        if not platforms:
            QMessageBox.warning(
                self,
                "No Platforms Selected",
                "Please select at least one job platform to search.",
            )
            return

        criteria_data = {
            "name": f"{keywords} - {location or 'Anywhere'}",
            "keywords": keywords,
            "location": location,
            "remote_only": remote_only,
            "date_posted": date_posted,
            "platforms": ",".join(platforms),
        }

        self.search_btn.setEnabled(False)
        self.progress_bar.setVisible(True)
        self.progress_bar.setRange(0, 0)
        self.status_text.setVisible(True)
        self.status_text.clear()
        self.status_text.append(
            f"Starting search for \"{keywords}\""
            + (f" in {location}" if location else "")
            + f" on {', '.join(platforms)}..."
        )
        self.logger.info(
            f"Job search started: keywords={keywords!r}, location={location!r}, "
            f"platforms={platforms}"
        )

        self.worker = SearchWorker(criteria_data)
        self.worker.finished.connect(self._on_search_finished)
        self.worker.error.connect(self._on_search_error)
        self.worker.progress.connect(self._append_progress)
        self.worker.start()

    def _append_progress(self, message: str):
        self.status_text.append(message)
        self.logger.info(message)

    def _on_search_finished(self, jobs, criteria_id):
        self.search_btn.setEnabled(True)
        self.progress_bar.setVisible(False)
        summary = f"Search complete! Found {len(jobs)} jobs."
        self.status_text.append(summary)
        self.logger.info(summary)
        self.jobs_found.emit(jobs, criteria_id)
        if not jobs:
            QMessageBox.information(
                self,
                "Search Complete",
                "The search finished but no jobs were found.\n\n"
                "Try different keywords, a broader location, or another platform.",
            )

    def _on_search_error(self, error_msg):
        self.search_btn.setEnabled(True)
        self.progress_bar.setVisible(False)
        self.status_text.append(f"ERROR: {error_msg}")
        self.logger.error(f"Job search error: {error_msg}")
        QMessageBox.critical(self, "Search Error", f"An error occurred: {error_msg}")

    def clear_form(self):
        self.keywords_input.clear()
        self.location_input.clear()
        self.remote_check.setChecked(False)
        self.date_combo.setCurrentIndex(0)
        for i in range(self.platforms_list.count()):
            self.platforms_list.item(i).setSelected(True)
