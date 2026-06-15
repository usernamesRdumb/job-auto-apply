import re
import hashlib
import urllib.parse
from datetime import datetime, timezone, timedelta
from typing import Optional

from app.core.job_scraper import JobScraper, JobListing


_CARD_SELECTOR = (
    "div.job_seen_beacon, "
    "div[data-jk], "
    "li[data-jk], "
    "div.resultContent, "
    "div.slider_item"
)


class IndeedScraper(JobScraper):
    PLATFORM_NAME = "indeed"

    async def search(self, keywords: str, location: str = "",
                     remote_only: bool = False, date_posted: str = "",
                     max_results: int = 50) -> list[JobListing]:
        await self._init_browser()

        url = (
            f"https://www.indeed.com/jobs?q={urllib.parse.quote(keywords)}"
            f"&l={urllib.parse.quote(location)}"
        )

        if remote_only:
            url += "&sc=0kf%3Aattr%28DSQF7%29%3B"

        date_map = {"24h": "1", "3d": "3", "7d": "7", "30d": "30"}
        if date_posted in date_map:
            url += f"&fromage={date_map[date_posted]}"

        await self._page.goto(url, timeout=30000, wait_until="domcontentloaded")
        await self._page.wait_for_timeout(4000)

        if "blocked" in (await self._page.title()).lower():
            return []

        try:
            await self._page.wait_for_selector(_CARD_SELECTOR, timeout=15000)
        except Exception:
            return []

        listings: list[JobListing] = []
        seen_ids: set[str] = set()

        while len(listings) < max_results:
            cards = await self._page.query_selector_all(_CARD_SELECTOR)
            added_on_page = 0
            for card in cards:
                if len(listings) >= max_results:
                    break
                try:
                    listing = await self._extract_job_from_card(card)
                    if listing and listing.platform_job_id not in seen_ids:
                        seen_ids.add(listing.platform_job_id)
                        listings.append(listing)
                        added_on_page += 1
                except Exception:
                    continue

            if len(listings) >= max_results:
                break
            if added_on_page == 0:
                break
            if not await self._go_next_page():
                break

        search_url = url
        for listing in listings:
            if not listing.description:
                listing.description = await self._fetch_description(
                    listing.platform_job_id, search_url
                )

        return listings

    async def _extract_job_from_card(self, card) -> Optional[JobListing]:
        # Try multiple selectors for the job link / ID
        link_elem = await card.query_selector(
            "a[data-jk], h2 a[id^='jobTitle'], a[id^='jobTitle']"
        )
        if not link_elem:
            return None

        platform_job_id = (await link_elem.get_attribute("data-jk") or "").strip()

        # Title: prefer the <span> inside the link, then the link text itself
        title_span = await link_elem.query_selector("span[id^='jobTitle'], span[title]")
        if title_span:
            title = (await title_span.inner_text()).strip()
        else:
            title = (await link_elem.inner_text()).strip()

        # Fallback: try h2 directly on the card
        if not title:
            h2 = await card.query_selector("h2")
            title = (await h2.inner_text()).strip() if h2 else ""

        company_elem = await card.query_selector(
            '[data-testid="company-name"], .companyName, '
            'span[data-testid="company-name"]'
        )
        company = (await company_elem.inner_text()).strip() if company_elem else ""

        location_elem = await card.query_selector(
            '[data-testid="text-location"], .companyLocation, '
            'div[data-testid="text-location"]'
        )
        location = (await location_elem.inner_text()).strip() if location_elem else ""

        salary_elem = await card.query_selector(
            ".salary-snippet-container, .salary-snippet, .salary-only, "
            ".salary, [data-testid='attribute_snippet_testid'], "
            ".metadata.salary-snippet-container"
        )
        salary = (await salary_elem.inner_text()).strip() if salary_elem else ""

        posted_elem = await card.query_selector(
            ".date, .result-foot-container .date, "
            ".result-footer span, [data-testid='myJobsStateDate'], "
            "span.date"
        )
        posted_raw = (await posted_elem.inner_text()).strip() if posted_elem else ""
        posted_date = self._parse_relative_date(posted_raw)

        href = await link_elem.get_attribute("href") or ""
        apply_url = (
            f"https://www.indeed.com/viewjob?jk={platform_job_id}"
            if platform_job_id
            else (
                f"https://www.indeed.com{href}"
                if href.startswith("/")
                else href
            )
        )

        if not title:
            return None

        return JobListing(
            platform=self.PLATFORM_NAME,
            platform_job_id=platform_job_id or hashlib.md5(
                apply_url.encode("utf-8")
            ).hexdigest()[:16],
            title=title,
            company=company,
            location=location,
            description="",
            salary=salary,
            posted_date=posted_date,
            apply_url=apply_url,
        )

    async def _fetch_description(self, job_id: str, fallback_url: str) -> str:
        if not job_id:
            return ""
        try:
            await self._page.goto(
                f"https://www.indeed.com/viewjob?jk={job_id}",
                timeout=20000,
                wait_until="domcontentloaded",
            )
            await self._page.wait_for_timeout(1500)
            desc_elem = await self._page.query_selector(
                "#jobDescriptionText, .jobsearch-JobComponent-description"
            )
            if desc_elem:
                return (await desc_elem.inner_text()).strip()
        except Exception:
            pass
        try:
            await self._page.goto(fallback_url, timeout=20000, wait_until="domcontentloaded")
        except Exception:
            pass
        return ""

    async def _go_next_page(self) -> bool:
        try:
            next_btn = await self._page.query_selector(
                "a[data-testid='pagination-page-next'], "
                "[aria-label='Next Page'], "
                ".pagination a[aria-label='Next']"
            )
            if not next_btn:
                return False
            is_disabled = await next_btn.get_attribute("aria-disabled")
            if is_disabled == "true":
                return False
            await next_btn.click()
            await self._page.wait_for_timeout(4000)
            await self._page.wait_for_selector(_CARD_SELECTOR, timeout=15000)
            return True
        except Exception:
            return False

    def _parse_relative_date(self, raw: str) -> str:
        if not raw:
            return ""
        raw = raw.lower().strip()
        now = datetime.now(timezone.utc)
        patterns = [
            (r"(\d+)\s*(minute|min|m)\s*ago", lambda m: now - timedelta(minutes=int(m.group(1)))),
            (r"(\d+)\s*(hour|hr|h)\s*ago", lambda m: now - timedelta(hours=int(m.group(1)))),
            (r"(\d+)\s*(day|d)\s*ago", lambda m: now - timedelta(days=int(m.group(1)))),
            (r"(\d+)\s*(week|wk|w)\s*ago", lambda m: now - timedelta(weeks=int(m.group(1)))),
            (r"(\d+)\s*(month|mo)\s*ago", lambda m: now - timedelta(days=int(m.group(1)) * 30)),
            (r"just\s*now", lambda _: now),
            (r"today", lambda _: now),
            (r"yesterday", lambda _: now - timedelta(days=1)),
            (r"30\+", lambda _: now - timedelta(days=30)),
        ]
        for pattern, handler in patterns:
            m = re.search(pattern, raw)
            if m:
                dt = handler(m)
                return dt.strftime("%Y-%m-%dT%H:%M:%SZ")
        return raw

    def _extract_salary(self, text: str) -> str:
        if not text:
            return ""
        patterns = [
            r"\$\d{1,3}(?:,\d{3})*(?:\s*-\s*\$?\d{1,3}(?:,\d{3})*)?(?:\s*(?:/|per)\s*(?:hr|hour|year|yr|annum|month))?",
            r"\$\d{1,3}(?:,\d{3})*(?:\s*-\s*\$?\d{1,3}(?:,\d{3})*)?",
        ]
        for pat in patterns:
            m = re.search(pat, text)
            if m:
                return m.group(0)
        return ""
