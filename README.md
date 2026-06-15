# Job Auto-Apply

A desktop app that searches LinkedIn, Indeed, and ZipRecruiter for jobs matching your criteria, then helps you apply to them with auto-filled forms -- all through a visible browser you control.

## Features

- **Job search** across LinkedIn, Indeed, and ZipRecruiter in one shot
- **Resume parsing** from PDF or DOCX -- extracts name, email, phone, and skills automatically
- **Smart matching** scores jobs against your resume and search criteria
- **Auto-fill** populates application forms with your contact info, resume file, and a generated cover letter
- **Supervised apply** -- you review each pre-filled application before it submits; nothing goes out without your confirmation
- **Persistent login sessions** -- sign in once per platform; credentials survive restarts
- **Application history** tracked in a local SQLite database with a logs view

## For non-coders (using the .exe)

1. Download the latest release from the Releases page or get the `JobAutoApply` folder from someone who built it
2. Run `install_browsers.bat` (one-time setup, downloads Chromium ~200 MB)
3. Run `JobAutoApply.exe`

The app stores your data (database, browser profile, logs) in a `data/` folder next to the exe. It persists between sessions.

## For developer frens

### Requirements

- Python 3.11+
- Windows (tested on Windows 11)

### Setup

```bash
git clone <repo-url>
cd job-auto-apply

# Create a virtual environment (recommended)
python -m venv venv
.\venv\Scripts\activate

# Install dependencies
pip install -r requirements.txt

# Install Playwright browser engine
python -m playwright install chromium
```

### Run

```bash
python main.py
```

### Build a standalone .exe

```bash
pip install pyinstaller
python build_exe.py
```

Output goes to `dist/JobAutoApply/`.

## Workflow

1. **Resume tab** -- load your PDF or DOCX resume
2. **Search Criteria tab** -- set keywords, location, remote preference, and max results
3. **Jobs tab** -- review scraped listings; check the ones you want to apply to
4. **Apply tab** -- the app opens a browser, auto-fills each form, and waits for you to confirm or skip before moving on
5. **Logs tab** -- see the full history of applied, skipped, and failed applications

### Logging into job sites

The browser uses a persistent Chrome profile, so you only need to sign in once. If a site requires login mid-apply, the app pauses and prompts you to log in in the browser window, then click I've Logged In to continue. You can also pre-login before starting a batch via the Open Login Browser button on the Apply tab.

## Project structure

```
main.py                      Entry point
build_exe.py                 PyInstaller build script
pyproject.toml               Package metadata for pip
requirements.txt             Python dependencies
app/
  core/
    job_scraper.py           Base scraper class
    indeed_scraper.py
    linkedin_scraper.py
    ziprecruiter_scraper.py
    resume_parser.py         PDF/DOCX parsing
    matcher.py               Job-to-resume scoring
    application_engine.py    Browser automation + apply loop
    session_manager.py       Persistent login sessions
  gui/
    main_window.py
    dashboard.py
    criteria_tab.py
    resume_tab.py
    jobs_tab.py
    apply_tab.py
    logs_tab.py
  models/
    database.py              SQLite via raw queries
  utils/
    encryption.py            Fernet key stored in data/.crypto_key
    logger.py
data/
  job_applier.db             Local job + application history
  app.log
```

## Dependencies

| Package | Purpose |
|---|---|
| PyQt6 | Desktop UI |
| Playwright | Browser automation |
| pdfplumber | PDF resume parsing |
| python-docx | DOCX resume parsing |
| cryptography | Local data encryption |
