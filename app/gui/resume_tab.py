import os
from PyQt6.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QLabel,
                              QPushButton, QGroupBox, QFormLayout, QLineEdit,
                              QTextEdit, QListWidget, QFileDialog, QMessageBox,
                              QSplitter, QTabWidget)
from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtGui import QFont

from app.core.resume_parser import parse_resume
from app.models import database as db
from app.utils.logger import AppLogger


class ResumeTab(QWidget):
    resume_updated = pyqtSignal(dict)

    def __init__(self):
        super().__init__()
        self.resume_data = None
        self.logger = AppLogger.get_instance()
        self._build_ui()

    def _build_ui(self):
        layout = QVBoxLayout()

        header = QLabel("Resume / CV")
        header.setFont(QFont("Segoe UI", 16, QFont.Weight.Bold))
        layout.addWidget(header)

        upload_layout = QHBoxLayout()
        self.upload_btn = QPushButton("Upload Resume (PDF/DOCX)")
        self.upload_btn.clicked.connect(self.upload_resume)
        upload_layout.addWidget(self.upload_btn)

        self.file_label = QLabel("No file selected")
        self.file_label.setStyleSheet("color: #666;")
        upload_layout.addWidget(self.file_label)
        upload_layout.addStretch()
        layout.addLayout(upload_layout)

        form_group = QGroupBox("Parsed Resume Data (editable)")
        form_layout = QFormLayout()

        self.name_input = QLineEdit()
        form_layout.addRow("Name:", self.name_input)

        self.email_input = QLineEdit()
        form_layout.addRow("Email:", self.email_input)

        self.phone_input = QLineEdit()
        form_layout.addRow("Phone:", self.phone_input)

        self.skills_input = QTextEdit()
        self.skills_input.setPlaceholderText("Comma-separated skills")
        self.skills_input.setMaximumHeight(100)
        form_layout.addRow("Skills:", self.skills_input)

        self.experience_text = QTextEdit()
        self.experience_text.setPlaceholderText("Work experience (parsed from resume)")
        self.experience_text.setMaximumHeight(150)
        form_layout.addRow("Experience:", self.experience_text)

        self.education_text = QTextEdit()
        self.education_text.setPlaceholderText("Education (parsed from resume)")
        self.education_text.setMaximumHeight(100)
        form_layout.addRow("Education:", self.education_text)

        form_group.setLayout(form_layout)
        layout.addWidget(form_group)

        btn_layout = QHBoxLayout()
        self.save_btn = QPushButton("Save Resume Data")
        self.save_btn.clicked.connect(self.save_resume)
        self.save_btn.setEnabled(False)
        btn_layout.addWidget(self.save_btn)

        self.clear_btn = QPushButton("Clear")
        self.clear_btn.clicked.connect(self.clear_form)
        btn_layout.addWidget(self.clear_btn)
        btn_layout.addStretch()
        layout.addLayout(btn_layout)

        self._load_existing_resume()

        layout.addStretch()
        self.setLayout(layout)

    def upload_resume(self):
        file_path, _ = QFileDialog.getOpenFileName(
            self, "Select Resume", "", "Resume Files (*.pdf *.docx);;All Files (*)"
        )
        if not file_path:
            return

        self.file_label.setText(os.path.basename(file_path))

        try:
            self.resume_data = parse_resume(file_path)
            self.resume_data["file_path"] = file_path
            self._populate_form()
            self.save_btn.setEnabled(True)
            self.logger.info(f"Resume parsed: {file_path}")
        except Exception as e:
            QMessageBox.critical(self, "Parse Error", f"Failed to parse resume: {e}")
            self.logger.error(f"Resume parse error: {e}")

    def _populate_form(self):
        if not self.resume_data:
            return
        self.name_input.setText(self.resume_data.get("name", ""))
        self.email_input.setText(self.resume_data.get("email", ""))
        self.phone_input.setText(self.resume_data.get("phone", ""))

        skills = self.resume_data.get("skills", [])
        self.skills_input.setText(", ".join(skills) if skills else "")

        exp = self.resume_data.get("experience", [])
        exp_text = ""
        for e in exp:
            if isinstance(e, dict):
                exp_text += f"{e.get('title', '')} at {e.get('company', '')} ({e.get('dates', '')})\n{e.get('description', '')}\n\n"
        self.experience_text.setText(exp_text.strip())

        edu = self.resume_data.get("education", [])
        edu_text = ""
        for e in edu:
            if isinstance(e, dict):
                edu_text += f"{e.get('degree', '')} - {e.get('institution', '')} ({e.get('year', '')})\n"
        self.education_text.setText(edu_text.strip())

    def save_resume(self):
        data = {
            "name": self.name_input.text().strip(),
            "email": self.email_input.text().strip(),
            "phone": self.phone_input.text().strip(),
            "skills": [s.strip() for s in self.skills_input.toPlainText().split(",") if s.strip()],
            "experience": [{"title": "", "company": "", "dates": "", "description": self.experience_text.toPlainText()}],
            "education": [{"degree": self.education_text.toPlainText(), "institution": "", "year": ""}],
            "raw_text": self.resume_data.get("raw_text", "") if self.resume_data else "",
            "file_path": self.resume_data.get("file_path", "") if self.resume_data else "",
        }

        if self.resume_data and self.resume_data.get("raw_text"):
            data["raw_text"] = self.resume_data["raw_text"]
        if self.resume_data and self.resume_data.get("file_path"):
            data["file_path"] = self.resume_data["file_path"]

        resume_id = db.save_resume(data)
        self.resume_updated.emit(data)
        self.logger.info(f"Resume saved (id={resume_id})")
        QMessageBox.information(self, "Saved", "Resume data saved successfully!")

    def clear_form(self):
        self.name_input.clear()
        self.email_input.clear()
        self.phone_input.clear()
        self.skills_input.clear()
        self.experience_text.clear()
        self.education_text.clear()
        self.file_label.setText("No file selected")
        self.resume_data = None
        self.save_btn.setEnabled(False)

    def _load_existing_resume(self):
        resume = db.get_latest_resume()
        if resume:
            self.resume_data = resume
            self._populate_form()
            self.save_btn.setEnabled(True)
            if resume.get("file_path"):
                self.file_label.setText(os.path.basename(resume["file_path"]))
