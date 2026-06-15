#!/usr/bin/env python3
"""Build a single-file .exe for Job Auto-Apply.

Usage:
    python build_exe.py

Produces:
    dist/JobAutoApply.exe                (standalone exe - share this file)
    dist/install_browsers.bat            (one-time setup for Playwright)
    dist/README.txt                      (usage instructions)
"""

import shutil
import subprocess
import sys
from pathlib import Path

PROJECT = Path(__file__).parent
DIST_DIR = PROJECT / "dist"
APP_NAME = "JobAutoApply"

REQUIRED_PKGS = ["PyInstaller", "playwright", "PyQt6"]

EXCLUDES = [
    "torch", "tensorflow", "tensorflow-estimator", "tensorflow-intel",
    "tensorflow-io-gcs-filesystem", "scipy", "scipy.spatial",
    "scipy.sparse.csgraph", "scipy.linalg",
    "pandas", "matplotlib", "PIL", "Pillow",
    "numpy", "sklearn", "scikit", "scikit-learn",
    "pyarrow", "pygame", "opencv", "cv2",
    "plotly", "bokeh", "django", "flask", "fastapi",
    "jupyter", "notebook", "ipykernel", "ipython",
    "h5py", "grpc", "imageio", "imageio_ffmpeg",
    "pygments", "lxml", "tortoise", "uvicorn",
    "pydantic", "flask-cors", "Flask-SocketIO",
    "socketio", "python-socketio",
    "jinja2", "setuptools", "pkg_resources",
    "PIL.ImageFilter",
]

HIDDEN_IMPORTS = [
    "app.core", "app.gui", "app.models", "app.utils",
    "playwright.async_api", "playwright.sync_api",
    "pdfplumber", "docx", "cryptography.fernet",
]


def main():
    print("=== Building Job Auto-Apply EXE ===\n")

    missing = [p for p in REQUIRED_PKGS if not __import__(p.replace("-", "_"))]
    if missing:
        print(f"Missing: {', '.join(missing)}")
        print("Run: pip install -r requirements.txt")
        sys.exit(1)

    for d in [PROJECT / "build", DIST_DIR]:
        shutil.rmtree(d, ignore_errors=True)

    cmd = [
        sys.executable, "-m", "PyInstaller",
        "--name", APP_NAME,
        "--noconfirm", "--clean",
        "--onefile",
        "--windowed",
        "--add-data", f"requirements.txt;.",
    ]
    for mod in HIDDEN_IMPORTS:
        cmd.extend(["--hidden-import", mod])
    for mod in EXCLUDES:
        cmd.extend(["--exclude-module", mod])
    cmd.append(str(PROJECT / "main.py"))

    result = subprocess.run(cmd, cwd=PROJECT)
    if result.returncode != 0:
        sys.exit(result.returncode)

    (DIST_DIR / "install_browsers.bat").write_text(
        "@echo off\n"
        "echo Installing Chromium for Job Auto-Apply...\n"
        "echo (one-time setup, ~200 MB download)\n"
        "echo.\n"
        f'"%~dp0{APP_NAME}.exe"\n'
        "echo.\n"
        "echo Done! Run JobAutoApply.exe to start.\n"
        "pause\n"
    )

    (DIST_DIR / "README.txt").write_text(
        "Job Auto-Apply\n"
        "==============\n\n"
        "1. Run install_browsers.bat (one-time, needs internet)\n"
        "2. Run JobAutoApply.exe\n\n"
        "Your data (database, browser profile) lives in a 'data'\n"
        "folder next to the exe and persists between sessions.\n"
    )

    exe_path = DIST_DIR / f"{APP_NAME}.exe"
    size_mb = exe_path.stat().st_size / 1024 / 1024
    print(f"\n=== Build complete! ===")
    print(f"Single-file exe: {exe_path} ({size_mb:.0f} MB)")
    print(f"Share the whole dist/ folder. Users need:")
    print(f"  1. JobAutoApply.exe")
    print(f"  2. install_browsers.bat (run once)")
    print(f"\nZip the dist/ folder to distribute.")


if __name__ == "__main__":
    main()
