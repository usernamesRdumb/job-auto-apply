import re
import hashlib
import urllib.parse
from datetime import datetime, timezone, timedelta
from typing import Optional

from app.core.job_scraper import JobScraper, JobListing


_CARD_SELECTOR = (
    'article[id^="job-card-"], '
    'div[data-testid="job-card"], '
    'div[class*="job_result"], '
    'article.job_result, '
    'li[class*="job-listing"]'
)


class ZipRecruiterScraper(JobScraper):
    PLATFORM_NAME = "ziprecruiter"

    async def search(self, keywords: str, location: str = "",
                     remote_only: bool = False, date_posted: str = "",
                     max_results: int = 50) -> list[JobListing]:
        await self._init_browser()

        url = (
            f"https://www.ziprecruiter.com/jobs-search"
            f"?search={urllib.parse.quote(keywords)}"
            f"&location={urllib.parse.quote(location)}"
        )

        if remote_only:
            url += "&remote=1"

        date_map = {"24h": "1", "3d": "3", "7d": "7", "30d": "30"}
        if date_posted in date_map:
            url += f"&days={date_map[date_posted]}"

        await self._page.goto(url, timeout=30000, wait_until="domcontentloaded")
        await self._page.wait_for_timeout(4000)

        try:
            await self._page.wait_for_selector(_CARD_SELECTOR, timeout=15000)
        except Exception:
            return []

        listings: list[JobListing] = []
        seen_ids: set[str] = set()

        cards = await self._page.query_selector_all(_CARD_SELECTOR)
        for card in cards:
            if len(listings) >= max_results:
                break
            try:
                listing = await self._extract_job_from_card(card)
                if listing and listing.platform_job_id not in seen_ids:
                    seen_ids.add(listing.platform_job_id)
                    listings.append(listing)
            except Exception:
                continue

        if len(listings) < max_results:
            while len(listings) < max_results:
                if not await self._go_next_page():
                    break
                cards = await self._page.query_selector_all(_CARD_SELECTOR)
                added = 0
                for card in cards:
                    if len(listings) >= max_results:
                        break
                    try:
                        listing = await self._extract_job_from_card(card)
                        if listing and listing.platform_job_id not in seen_ids:
                            seen_ids.add(listing.platform_job_id)
                            listings.append(listing)
                            added += 1
                    except Exception:
                        continue
                if added == 0:
                    break

        return listings

    async def _extract_job_from_card(self, card) -> Optional[JobListing]:
        card_id = await card.get_attribute("id") or ""
        platform_job_id = card_id.replace("job-card-", "", 1) if card_id.startswith("job-card-") else ""

        # Title — try several selectors ZipRecruiter has used over time
        title_elem = await card.query_selector(
            "h2[aria-label], h2.font-bold, "
            "[data-testid='job-card-title'], "
            "a.job_link h2, h2 a, h2"
        )
        if not title_elem:
            return None
        title = (await title_elem.get_attribute("aria-label") or "").strip()
        if not title:
            title = (await title_elem.inner_text()).strip()
        if not title:
            return None

        company_elem = await card.query_selector(
            '[data-testid="job-card-company"], '
            'a[data-testid="job-card-company"], '
            '.job_company_name, p[class*="company"]'
        )
        company = (await company_elem.inner_text()).strip() if company_elem else ""

        location_elem = await card.query_selector(
            '[data-testid="job-card-location"], '
            '.job_location, p[class*="location"]'
        )
        location = (await location_elem.inner_text()).strip() if location_elem else ""

        salary = ""
        salary_elems = await card.query_selector_all(
            "p.text-body-md, [data-testid='job-card-salary'], "
            "[class*='salary'], p[class*='compensation']"
        )
        for elem in salary_elems:
            text = (await elem.inner_text()).strip()
            if "$" in text:
                salary = text
                break

        # Try to get an apply URL from the card link; fall back to job id
        link_elem = await card.query_selector("a[href*='/jobs/'], a.job_link, a[href*='/job/']")
        if link_elem:
            href = await link_elem.get_attribute("href") or ""
            apply_url = (
                f"https://www.ziprecruiter.com{href}"
                if href.startswith("/")
                else href
            )
            if not platform_job_id:
                import hashlib
                platform_job_id = hashlib.md5(apply_url.encode()).hexdigest()[:16]
        else:
            apply_url = f"https://www.ziprecruiter.com/job/{platform_job_id}" if platform_job_id else ""

        if not apply_url and not platform_job_id:
            return None

        description_parts = [title, company, location]
        if salary:
            description_parts.append(salary)

        return JobListing(
            platform=self.PLATFORM_NAME,
            platform_job_id=platform_job_id,
            title=title,
            company=company,
            location=location,
            description=" | ".join(p for p in description_parts if p),
            salary=salary,
            posted_date="",
            apply_url=apply_url,
        )

    async def _go_next_page(self) -> bool:
        try:
            next_btn = await self._page.query_selector(
                "a[rel='next'], "
                "[aria-label='Next page'], "
                "button[aria-label='Next page']"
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
