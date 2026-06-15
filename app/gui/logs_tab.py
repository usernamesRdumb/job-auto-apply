from PyQt6.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QLabel,
                              QTableWidget, QTableWidgetItem, QPushButton,
                              QHeaderView, QComboBox, QGroupBox, QGridLayout,
                              QTextEdit)
from PyQt6.QtCore import Qt
from PyQt6.QtGui import QFont, QColor, QBrush

from app.models import database as db
from app.utils.logger import AppLogger


class LogsTab(QWidget):
    def __init__(self):
        super().__init__()
        self.logger = AppLogger.get_instance()
        self._build_ui()
        self.refresh_logs()
    
    def _build_ui(self):
        layout = QVBoxLayout()
        
        # Header
        header = QLabel("Application Logs")
        header.setFont(QFont("Segoe UI", 16, QFont.Weight.Bold))
        layout.addWidget(header)
        
        # Stats bar
        stats_group = QGroupBox("Statistics")
        stats_layout = QHBoxLayout()
        
        self.total_stat = QLabel("Total: 0")
        self.total_stat.setStyleSheet("font-weight: bold; padding: 5px;")
        stats_layout.addWidget(self.total_stat)
        
        self.success_stat = QLabel("✅ Success: 0")
        self.success_stat.setStyleSheet("color: #2e7d32; padding: 5px;")
        stats_layout.addWidget(self.success_stat)
        
        self.failed_stat = QLabel("❌ Failed: 0")
        self.failed_stat.setStyleSheet("color: #c62828; padding: 5px;")
        stats_layout.addWidget(self.failed_stat)
        
        self.skipped_stat = QLabel("⏭ Skipped: 0")
        self.skipped_stat.setStyleSheet("color: #f57f17; padding: 5px;")
        stats_layout.addWidget(self.skipped_stat)
        
        stats_layout.addStretch()
        stats_group.setLayout(stats_layout)
        layout.addWidget(stats_group)
        
        # Filter bar
        filter_layout = QHBoxLayout()
        
        self.filter_status = QComboBox()
        self.filter_status.addItems(["All", "Success", "Failed", "Skipped"])
        self.filter_status.currentTextChanged.connect(self._apply_filter)
        filter_layout.addWidget(QLabel("Status:"))
        filter_layout.addWidget(self.filter_status)
        
        self.refresh_btn = QPushButton("🔄 Refresh")
        self.refresh_btn.clicked.connect(self.refresh_logs)
        filter_layout.addWidget(self.refresh_btn)
        
        self.clear_btn = QPushButton("🗑 Clear Logs")
        self.clear_btn.clicked.connect(self._clear_logs)
        filter_layout.addWidget(self.clear_btn)
        
        filter_layout.addStretch()
        layout.addLayout(filter_layout)
        
        # Logs table
        self.table = QTableWidget()
        self.table.setColumnCount(7)
        self.table.setHorizontalHeaderLabels([
            "Timestamp", "Platform", "Job Title", "Company", "Status", "Error", "Job ID"
        ])
        self.table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.table.setAlternatingRowColors(True)
        self.table.horizontalHeader().setStretchLastSection(True)
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.table.setSortingEnabled(True)
        
        layout.addWidget(self.table)
        
        # Detail view
        self.detail_text = QTextEdit()
        self.detail_text.setReadOnly(True)
        self.detail_text.setMaximumHeight(100)
        self.detail_text.setPlaceholderText("Click a log entry to see details...")
        layout.addWidget(self.detail_text)
        
        self.table.itemClicked.connect(self._show_detail)
        
        self.setLayout(layout)
    
    def refresh_logs(self):
        """Reload logs from database and update the table."""
        stats = db.get_application_stats()
        self.total_stat.setText(f"Total: {stats.get('total', 0)}")
        self.success_stat.setText(f"✅ Success: {stats.get('success', 0)}")
        self.failed_stat.setText(f"❌ Failed: {stats.get('failed', 0)}")
        self.skipped_stat.setText(f"⏭ Skipped: {stats.get('skipped', 0)}")
        
        self.logs = db.get_application_log(limit=500)
        self._populate_table(self.logs)
    
    def _populate_table(self, logs: list[dict]):
        self.table.setRowCount(len(logs))
        
        for row, log in enumerate(logs):
            self.table.setItem(row, 0, QTableWidgetItem(log.get("applied_at", "")))
            self.table.setItem(row, 1, QTableWidgetItem(log.get("platform", "")))
            self.table.setItem(row, 2, QTableWidgetItem(log.get("job_title", "")))
            self.table.setItem(row, 3, QTableWidgetItem(log.get("company", "")))
            
            status = log.get("status", "")
            status_item = QTableWidgetItem(status)
            if status == "success":
                status_item.setForeground(QBrush(QColor("#2e7d32")))
            elif status == "failed":
                status_item.setForeground(QBrush(QColor("#c62828")))
            elif status == "skipped":
                status_item.setForeground(QBrush(QColor("#f57f17")))
            self.table.setItem(row, 4, status_item)
            
            self.table.setItem(row, 5, QTableWidgetItem(log.get("error_message", "")))
            self.table.setItem(row, 6, QTableWidgetItem(str(log.get("job_id", ""))))
    
    def _apply_filter(self):
        status_filter = self.filter_status.currentText().lower()
        
        if status_filter == "all":
            filtered = self.logs
        else:
            filtered = [l for l in self.logs if l.get("status", "") == status_filter]
        
        self._populate_table(filtered)
    
    def _show_detail(self, item):
        row = item.row()
        logs = self.logs if hasattr(self, 'logs') else []
        
        # Need to get the right filtered list
        status_filter = self.filter_status.currentText().lower()
        if status_filter == "all":
            filtered = logs
        else:
            filtered = [l for l in logs if l.get("status", "") == status_filter]
        
        if 0 <= row < len(filtered):
            log = filtered[row]
            detail = f"<b>Job:</b> {log.get('job_title', '')}<br>"
            detail += f"<b>Company:</b> {log.get('company', '')}<br>"
            detail += f"<b>Platform:</b> {log.get('platform', '')}<br>"
            detail += f"<b>Status:</b> {log.get('status', '')}<br>"
            detail += f"<b>Time:</b> {log.get('applied_at', '')}<br>"
            if log.get('error_message'):
                detail += f"<b>Error:</b> {log.get('error_message', '')}"
            self.detail_text.setHtml(detail)
    
    def _clear_logs(self):
        """Clear all application logs (confirmation first)."""
        # For now, just refresh. A real implementation would delete.
        self.refresh_logs()
