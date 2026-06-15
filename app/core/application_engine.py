import asyncio
import os

from PyQt6.QtCore import QObject, pyqtSignal

from app.core.session_manager import (
    PLATFORM_LOGIN_URLS,
    is_login_page,
    platform_from_url,
    profile_dir,
    save_platform_session,
)
from app.models.database import update_job_status, log_application
from app.utils.logger import AppLogger


class ApplicationEngine(QObject):
    """
    Orchestrates supervised job applications in a visible browser.

    v2: Uses a persistent Chrome profile so logins survive restarts, pauses
    when a sign-in wall is detected, and lets the user complete Google/OAuth
    login manually before continuing.
    """

    status_changed = pyqtSignal(str)
    job_started = pyqtSignal(dict)
    job_completed = pyqtSignal(dict)
    progress_updated = pyqtSignal(int, int)
    awaiting_user = pyqtSignal(dict)
    login_required = pyqtSignal(dict)
    error_occurred = pyqtSignal(str)

    def __init__(self, resume_data: dict = None, parent=None):
        super().__init__(parent)
        self.resume_data = resume_data or {}
        self._running = False
        self._current_job = None
        self._context = None
        self._page = None
        self._playwright = None
        self._user_decision = None
        self._login_decision = None
        self._login_browser_open = False
        self.logger = AppLogger.get_instance()

    def set_resume_data(self, resume_data: dict):
        self.resume_data = resume_data

    async def _init_browser(self):
        """Launch a visible, persistent browser profile (keeps logins)."""
        from playwright.async_api import async_playwright

        if self._context:
            return

        self._playwright = await async_playwright().start()
        self._context = await self._playwright.chromium.launch_persistent_context(
            profile_dir(),
            headless=False,
            viewport={"width": 1280, "height": 900},
            user_agent=(
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                "AppleWebKit/537.36 (KHTML, like Gecko) "
                "Chrome/120.0.0.0 Safari/537.36"
            ),
            args=["--disable-blink-features=AutomationControlled"],
        )
        self._page = (
            self._context.pages[0]
            if self._context.pages
            else await self._context.new_page()
        )

    async def open_login_browser(self, platform: str = ""):
        """
        Open the shared browser so the user can log into job sites before applying.
        Call login_complete() when finished.
        """
        await self._init_browser()
        self._login_browser_open = True

        if platform and platform in PLATFORM_LOGIN_URLS:
            url = PLATFORM_LOGIN_URLS[platform]
            self.status_changed.emit(f"Opening {platform} login — sign in in the browser window.")
            await self._page.goto(url, wait_until="domcontentloaded", timeout=30000)
        else:
            self.status_changed.emit(
                "Browser open — visit Indeed, LinkedIn, or ZipRecruiter and sign in. "
                "Click 'I've Logged In' when done."
            )
            await self._page.goto("about:blank")

        try:
            await self._page.bring_to_front()
        except Exception:
            pass

    async def apply_to_jobs(self, jobs: list[dict]):
        self._running = True
        total = len(jobs)

        await self._init_browser()
        self.status_changed.emit(
            "Application browser is open. If a site asks you to sign in, "
            "log in there, then click 'I've Logged In' in the app."
        )

        for i, job in enumerate(jobs):
            if not self._running:
                break

            self._current_job = job
            self.job_started.emit(job)
            self.progress_updated.emit(i + 1, total)
            self.status_changed.emit(f"Opening {job['title']} at {job['company']}...")

            try:
                result = await self._apply_to_single_job(job)
                self.job_completed.emit(result)
            except Exception as e:
                self.error_occurred.emit(str(e))
                self.job_completed.emit({
                    "job_id": job.get("id"),
                    "platform": job.get("platform"),
                    "job_title": job.get("title"),
                    "company": job.get("company"),
                    "status": "failed",
                    "error_message": str(e),
                })

        await self.close()
        self.status_changed.emit("Application process completed.")

    async def _apply_to_single_job(self, job: dict) -> dict:
        url = job.get("apply_url", "")
        if not url:
            return self._fail_result(job, "No apply URL provided")

        try:
            await self._page.goto(url, wait_until="domcontentloaded", timeout=45000)
        except Exception as e:
            return self._fail_result(job, f"Could not load page: {e}")

        await asyncio.sleep(2)

        if not await self._wait_for_login_if_needed(job):
            return {
                "job_id": job.get("id"),
                "platform": job.get("platform"),
                "job_title": job.get("title"),
                "company": job.get("company"),
                "status": "skipped",
            }

        await self._auto_fill_form()

        self._user_decision = None
        self.awaiting_user.emit(job)
        self.status_changed.emit(
            "Review the application in the browser, then confirm or skip."
        )

        while self._user_decision is None and self._running:
            await asyncio.sleep(0.1)

        if self._user_decision == "skip":
            if job.get("id"):
                update_job_status(job["id"], "skipped")
            log_application({
                "job_id": job.get("id"),
                "platform": job.get("platform"),
                "job_title": job.get("title"),
                "company": job.get("company"),
                "status": "skipped",
            })
            return {
                "job_id": job.get("id"),
                "platform": job.get("platform"),
                "job_title": job.get("title"),
                "company": job.get("company"),
                "status": "skipped",
            }

        if self._user_decision == "confirm":
            success = await self._click_submit()

            if success:
                if job.get("id"):
                    update_job_status(job["id"], "applied")
                log_application({
                    "job_id": job.get("id"),
                    "platform": job.get("platform"),
                    "job_title": job.get("title"),
                    "company": job.get("company"),
                    "status": "success",
                })
                return {
                    "job_id": job.get("id"),
                    "platform": job.get("platform"),
                    "job_title": job.get("title"),
                    "company": job.get("company"),
                    "status": "success",
                }

            if job.get("id"):
                update_job_status(job["id"], "failed")
            log_application({
                "job_id": job.get("id"),
                "platform": job.get("platform"),
                "job_title": job.get("title"),
                "company": job.get("company"),
                "status": "failed",
                "error_message": "Could not find submit button",
            })
            return self._fail_result(job, "Could not find submit button")

        return self._fail_result(job, "Unknown decision")

    async def _wait_for_login_if_needed(self, job: dict) -> bool:
        """Pause until the user signs in or skips. Returns False if skipped."""
        max_prompts = 5
        for _ in range(max_prompts):
            if not await is_login_page(self._page):
                return True

            platform = platform_from_url(self._page.url)
            self._login_decision = None

            try:
                await self._page.bring_to_front()
            except Exception:
                pass

            self.login_required.emit({
                **job,
                "login_platform": platform,
                "current_url": self._page.url,
            })
            self.status_changed.emit(
                f"Sign-in required on {platform}. Use the browser window to log in "
                f"(Google/email works), then click 'I've Logged In'."
            )

            while self._login_decision is None and self._running:
                await asyncio.sleep(0.1)

            if self._login_decision == "skip":
                if job.get("id"):
                    update_job_status(job["id"], "skipped")
                log_application({
                    "job_id": job.get("id"),
                    "platform": job.get("platform"),
                    "job_title": job.get("title"),
                    "company": job.get("company"),
                    "status": "skipped",
                    "error_message": "Skipped at login",
                })
                return False

            await asyncio.sleep(1.5)
            await save_platform_session(self._context, platform)

        return not await is_login_page(self._page)

    async def _auto_fill_form(self):
        resume = self.resume_data

        field_map = {
            "name": resume.get("name", ""),
            "full_name": resume.get("name", ""),
            "first_name": (resume.get("name", "") or "").split()[0] if resume.get("name") else "",
            "last_name": (
                " ".join((resume.get("name", "") or "").split()[1:])
                if resume.get("name") and len(resume.get("name", "").split()) > 1
                else ""
            ),
            "email": resume.get("email", ""),
            "e-mail": resume.get("email", ""),
            "phone": resume.get("phone", ""),
            "telephone": resume.get("phone", ""),
            "phone_number": resume.get("phone", ""),
            "mobile": resume.get("phone", ""),
        }

        inputs = await self._page.query_selector_all(
            "input:not([type=hidden]):not([type=submit]):not([type=button])"
            ":not([type=checkbox]):not([type=radio])"
        )
        for inp in inputs:
            input_type = await inp.get_attribute("type")
            if input_type in ("file",):
                continue

            name_attr = (await inp.get_attribute("name") or "").lower()
            id_attr = (await inp.get_attribute("id") or "").lower()
            placeholder = (await inp.get_attribute("placeholder") or "").lower()
            aria_label = (await inp.get_attribute("aria-label") or "").lower()
            search_text = f"{name_attr} {id_attr} {placeholder} {aria_label}"

            for keyword, value in field_map.items():
                if keyword in search_text and value:
                    try:
                        await inp.fill(value)
                    except Exception:
                        pass
                    break

        textareas = await self._page.query_selector_all("textarea")
        for ta in textareas:
            name_attr = (await ta.get_attribute("name") or "").lower()
            id_attr = (await ta.get_attribute("id") or "").lower()
            search_text = f"{name_attr} {id_attr}"

            if any(kw in search_text for kw in ["cover", "letter", "message", "notes", "additional"]):
                try:
                    await ta.fill(self._generate_cover_letter())
                except Exception:
                    pass
                break

        file_inputs = await self._page.query_selector_all("input[type=file]")
        resume_path = resume.get("file_path", "")
        if resume_path and os.path.isfile(resume_path):
            for fi in file_inputs:
                try:
                    await fi.set_input_files(resume_path)
                except Exception:
                    pass

    def _generate_cover_letter(self) -> str:
        name = self.resume_data.get("name", "")
        skills = ", ".join(self.resume_data.get("skills", [])[:10])
        return f"""Dear Hiring Manager,

I am writing to express my interest in this position. With my background and skills including {skills}, I believe I would be a strong addition to your team.

I have attached my resume for your review and look forward to the opportunity to discuss how my experience aligns with your needs.

Best regards,
{name}"""

    async def _click_submit(self) -> bool:
        submit_selectors = [
            "button[type=submit]",
            "input[type=submit]",
            "button:has-text('Submit')",
            "button:has-text('Apply')",
            "button:has-text('Send')",
            "button:has-text('Next')",
            "button:has-text('Review')",
            "a:has-text('Submit')",
            "a:has-text('Apply')",
            "[data-testid*=submit]",
            "[data-qa*=submit]",
            "[data-qa*=apply]",
            "[data-qa*=next]",
        ]

        for selector in submit_selectors:
            try:
                btn = await self._page.query_selector(selector)
                if btn:
                    await btn.click()
                    await asyncio.sleep(2)
                    return True
            except Exception:
                continue

        try:
            buttons = await self._page.query_selector_all("button")
            for btn in buttons:
                text = (await btn.inner_text()).lower().strip()
                if any(kw in text for kw in ["submit", "apply", "send", "next", "continue"]):
                    await btn.click()
                    await asyncio.sleep(2)
                    return True
        except Exception:
            pass

        return False

    def confirm_apply(self):
        self._user_decision = "confirm"

    def skip_job(self):
        self._user_decision = "skip"

    def login_complete(self):
        """User finished signing in inside the browser."""
        self._login_decision = "done"

    def skip_login(self):
        """User wants to skip the current job because of login."""
        self._login_decision = "skip"

    def stop(self):
        self._running = False
        self._user_decision = "skip"
        self._login_decision = "skip"

    async def close(self):
        if self._context:
            await self._context.close()
            self._context = None
        if self._playwright:
            await self._playwright.stop()
            self._playwright = None
        self._page = None
        self._login_browser_open = False

    def _fail_result(self, job: dict, reason: str) -> dict:
        return {
            "job_id": job.get("id"),
            "platform": job.get("platform"),
            "job_title": job.get("title"),
            "company": job.get("company"),
            "status": "failed",
            "error_message": reason,
        }
