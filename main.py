import sys
import os
import subprocess

# Ensure the app package is importable
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from PyQt6.QtWidgets import QApplication, QMessageBox
from PyQt6.QtCore import Qt

from app.gui.main_window import MainWindow
from app.models.database import init_db
from app.utils.logger import AppLogger


def _ensure_playwright_browsers() -> bool:
    """Check Playwright browsers are installed; if not, offer to install."""
    try:
        from playwright._repo_version import version
        browser_path = os.path.join(
            os.path.expanduser("~"), "AppData", "Local", "ms-playwright"
        )
        if os.path.isdir(browser_path) and any(
            d.startswith("chromium") for d in os.listdir(browser_path)
        ):
            return True
    except Exception:
        pass
    return False


def main():
    # High DPI support
    QApplication.setHighDpiScaleFactorRoundingPolicy(
        Qt.HighDpiScaleFactorRoundingPolicy.PassThrough
    )
    
    app = QApplication(sys.argv)
    app.setApplicationName("Job Auto-Apply")
    app.setOrganizationName("JobAutoApply")
    
    # Initialize database
    init_db()
    
    # Initialize logger
    logger = AppLogger.get_instance()
    logger.info("Application started")

    # Check Playwright browsers are installed
    if not _ensure_playwright_browsers():
        msg = QMessageBox()
        msg.setIcon(QMessageBox.Icon.Warning)
        msg.setWindowTitle("Playwright Browsers Required")
        msg.setText("Playwright browser engines are not installed.")
        msg.setInformativeText(
            "This app needs Chromium to automate job applications.\n\n"
            "Click Yes to install now (requires internet, ~200 MB),\n"
            "or install manually later with:\n"
            "  python -m playwright install chromium"
        )
        msg.setStandardButtons(
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
        )
        msg.setDefaultButton(QMessageBox.StandardButton.Yes)
        result = msg.exec()

        if result == QMessageBox.StandardButton.Yes:
            logger.info("Installing Playwright browsers...")
            msg2 = QMessageBox()
            msg2.setIcon(QMessageBox.Icon.Information)
            msg2.setWindowTitle("Installing...")
            msg2.setText("Installing Chromium browser engine. This may take a minute.")
            msg2.setStandardButtons(QMessageBox.StandardButton.NoButton)
            msg2.show()
            QApplication.processEvents()
            try:
                subprocess.run(
                    [sys.executable, "-m", "playwright", "install", "chromium"],
                    check=True, capture_output=True, timeout=300,
                )
                msg2.close()
            except Exception as e:
                msg2.close()
                QMessageBox.critical(
                    None, "Install Failed",
                    f"Could not install Playwright browsers:\n{e}\n\n"
                    f"Please run manually:\n  python -m playwright install chromium"
                )
                sys.exit(1)

    # Create and show main window
    window = MainWindow()
    window.show()
    
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
