from abc import ABC, abstractmethod
from dataclasses import dataclass, field, asdict
from typing import Optional


@dataclass
class JobListing:
    platform: str
    platform_job_id: str  # Unique ID from the platform for dedup
    title: str
    company: str
    location: str
    description: str
    salary: str = ""
    posted_date: str = ""
    apply_url: str = ""
    match_score: float = 0.0
    status: str = "new"

    def to_dict(self) -> dict:
        return asdict(self)


class JobScraper(ABC):
    """
    Base class for job platform scrapers.
    
    Each subclass implements search() for its specific platform.
    The base class handles Playwright browser lifecycle.
    """
    
    PLATFORM_NAME = ""  # Override in subclass
    
    def __init__(self, headless: bool = False):
        self.headless = headless
        self._browser = None
        self._context = None
        self._page = None
    
    @abstractmethod
    async def search(self, keywords: str, location: str = "", 
                     remote_only: bool = False, date_posted: str = "",
                     max_results: int = 50) -> list[JobListing]:
        """
        Search for jobs on the platform.
        Returns list of JobListing objects.
        """
        pass
    
    async def _init_browser(self):
        """Initialize Playwright browser instance."""
        from playwright.async_api import async_playwright
        self._playwright = await async_playwright().start()
        self._browser = await self._playwright.chromium.launch(
            headless=self.headless,
            args=["--disable-blink-features=AutomationControlled"],
        )
        self._context = await self._browser.new_context(
            viewport={"width": 1400, "height": 900},
            user_agent=(
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                "AppleWebKit/537.36 (KHTML, like Gecko) "
                "Chrome/120.0.0.0 Safari/537.36"
            ),
        )
        await self._context.add_init_script(
            "Object.defineProperty(navigator, 'webdriver', {get: () => undefined})"
        )
        self._page = await self._context.new_page()
    
    async def close(self):
        """Close browser and clean up."""
        if self._browser:
            await self._browser.close()
            self._browser = None
        if getattr(self, '_playwright', None):
            await self._playwright.stop()
            self._playwright = None
    
    def _normalize_date(self, date_str: str) -> str:
        """Convert platform-specific date strings to ISO format."""
        pass  # Override in subclass if needed
