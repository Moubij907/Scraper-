import asyncio
import re
from urllib.parse import quote

from config import (
    SOCIAL_LOOKUP_DELAY_SEC,
    SOCIAL_LOOKUP_MAX_RETRIES,
    SOCIAL_SEARCH_ENGINE_URL,
)
from scraper.email_finder import extract_emails_from_text

_SOCIAL_TARGETS = [
    ("Facebook", "facebook.com"),
    ("Instagram", "instagram.com"),
]


async def _search_social_url(query: str, domain: str, page) -> str | None:
    """Look up a business's social page via a scrape-tolerant search engine. Best-effort."""
    try:
        await page.goto(f"{SOCIAL_SEARCH_ENGINE_URL}{quote(query)}", wait_until="domcontentloaded", timeout=10000)
        await page.wait_for_timeout(1000)
        content = await page.content()
        links = re.findall(r'href="(https?://[^"]*' + re.escape(domain) + r'[^"]*)"', content, re.IGNORECASE)
        return links[0] if links else None
    except Exception:
        return None


async def _scrape_email_from_social_page(url: str, page) -> str | None:
    try:
        resp = await page.goto(url, wait_until="domcontentloaded", timeout=10000)
        if not resp or not resp.ok:
            return None
        await page.wait_for_timeout(1500)
        emails = extract_emails_from_text(await page.content())
        return emails[0] if emails else None
    except Exception:
        return None


async def find_email_via_social(name: str, address: str, page) -> tuple[str | None, str]:
    """Fallback for no-website leads: look up the business's Facebook/Instagram page and
    scrape its About/bio for a listed email. Best-effort — Facebook/Instagram frequently
    show login walls to headless browsers, so blanks are expected more often than not."""
    query_base = f"{name} {address}".strip()

    for label, domain in _SOCIAL_TARGETS:
        url = None
        for _ in range(SOCIAL_LOOKUP_MAX_RETRIES):
            url = await _search_social_url(f"{query_base} {domain}", domain, page)
            if url:
                break
            await asyncio.sleep(SOCIAL_LOOKUP_DELAY_SEC)

        if url:
            email = await _scrape_email_from_social_page(url, page)
            if email:
                return email, label

        await asyncio.sleep(SOCIAL_LOOKUP_DELAY_SEC)

    return None, ""
