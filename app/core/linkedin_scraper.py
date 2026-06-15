import re
import hashlib
import urllib.parse
from datetime import datetime, timezone, timedelta
from typing import Optional

from app.core.job_scraper import JobScraper, JobListing


_CARD_SELECTOR = "ul.jobs-search__results-list li"


class LinkedInScraper(JobScraper):
    PLATFORM_NAME = "linkedin"

    async def search(self, keywords: str, location: str = "",
                     remote_only: bool = False, date_posted: str = "",
                     max_results: int = 50) -> list[JobListing]:
        await self._init_browser()

        url = (
            f"https://www.linkedin.com/jobs/search/"
            f"?keywords={urllib.parse.quote(keywords)}"
            f"&location={urllib.parse.quote(location)}"
        )

        if remote_only:
            url += "&f_WT=2"

        date_map = {"24h": "r86400", "3d": "r259200", "7d": "r604800", "30d": "r2592000"}
        if date_posted in date_map:
            url += f"&f_TPR={date_map[date_posted]}"

        await self._page.goto(url, timeout=30000, wait_until="domcontentloaded")
        await self._page.wait_for_timeout(4000)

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
            if not await self._scroll_and_check(added_on_page):
                break

        search_url = url
        for listing in listings:
            if not listing.description and listing.apply_url:
                listing.description = await self._fetch_description(
                    listing.apply_url, search_url
                )

        return listings

    async def _extract_job_from_card(self, card) -> Optional[JobListing]:
        link_elem = await card.query_selector('a[href*="/jobs/view/"]')
        if not link_elem:
            return None

        href = await link_elem.get_attribute("href") or ""
        title = (await link_elem.inner_text()).strip()
        if not title:
            return None

        apply_url = (
            f"https://www.linkedin.com{href.split('?')[0]}"
            if href.startswith("/")
            else href.split("?")[0]
        )

        id_match = re.search(r"/jobs/view/(\d+)", href)
        platform_job_id = id_match.group(1) if id_match else hashlib.md5(
            apply_url.encode("utf-8")
        ).hexdigest()[:16]

        company_elem = await card.query_selector(
            ".artdeco-entity-lockup__subtitle, "
            ".base-search-card__subtitle, "
            ".job-card-container__company-name"
        )
        company = (await company_elem.inner_text()).strip() if company_elem else ""

        location_elem = await card.query_selector(
            ".job-search-card__location, "
            ".artdeco-entity-lockup__caption, "
            ".job-card-container__metadata-wrapper"
        )
        location = (await location_elem.inner_text()).strip() if location_elem else ""

        posted_elem = await card.query_selector(
            ".job-search-card__listdate, "
            ".job-search-card__listdate--new, "
            ".job-card-container__listed-state"
        )
        posted_raw = (await posted_elem.inner_text()).strip() if posted_elem else ""
        posted_date = self._parse_relative_date(posted_raw)

        return JobListing(
            platform=self.PLATFORM_NAME,
            platform_job_id=platform_job_id,
            title=title,
            company=company,
            location=location,
            description="",
            salary="",
            posted_date=posted_date,
            apply_url=apply_url,
        )

    async def _fetch_description(self, job_url: str, fallback_url: str) -> str:
        try:
            await self._page.goto(job_url, timeout=20000, wait_until="domcontentloaded")
            await self._page.wait_for_timeout(1500)
            desc_elem = await self._page.query_selector(
                ".jobs-description-content__text, "
                ".jobs-box__html-content"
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

    async def _scroll_and_check(self, added_on_page: int) -> bool:
        if added_on_page == 0:
            return False
        prev_count = len(await self._page.query_selector_all(_CARD_SELECTOR))
        await self._page.evaluate("window.scrollTo(0, document.body.scrollHeight)")
        await self._page.wait_for_timeout(3000)
        try:
            await self._page.wait_for_function(
                f"document.querySelectorAll('{_CARD_SELECTOR}').length > {prev_count}",
                timeout=8000,
            )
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
